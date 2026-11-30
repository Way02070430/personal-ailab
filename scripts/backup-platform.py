#!/usr/bin/env python3
"""Create and verify a private online SQLite snapshot, without stopping the service."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import uuid


@contextmanager
def read_db(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as database:
        yield database


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def inspect(directory):
    with read_db(directory / "app.sqlite3") as app, read_db(directory / "auth.sqlite3") as auth:
        for db in (app, auth):
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("SQLite integrity check failed")
            if db.execute("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("SQLite foreign key check failed")
        owners = {row[0] for row in app.execute("SELECT DISTINCT owner_id FROM conversations")}
        users = {row[0] for row in auth.execute("SELECT id FROM users")}
        if not owners.issubset(users):
            raise RuntimeError("Snapshot has conversations without a valid owner")
        images = {row[0] for row in app.execute("SELECT DISTINCT image FROM messages WHERE image IS NOT NULL")}
        for image in images:
            if not re.fullmatch(r"[a-f0-9]{32}\.png", image):
                raise RuntimeError("Unexpected image name")
            path = directory / "images" / image
            if not path.is_file() or path.is_symlink() or path.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
                raise RuntimeError("Snapshot attachment is missing or invalid")
        return {
            "users": len(users),
            "conversations": app.execute("SELECT COUNT(*) FROM conversations").fetchone()[0],
            "messages": app.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
            "images": len(images),
            "sessions": auth.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
        }


def verify(snapshot):
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    allowed = {"app.sqlite3", "auth.sqlite3", "cloud-config.json", "cloud-credential.json"}
    with tempfile.TemporaryDirectory(prefix="restore-check-", dir=snapshot.parent) as temporary:
        restored = Path(temporary)
        for name, expected in manifest["sha256"].items():
            if name not in allowed and not re.fullmatch(r"images/[a-f0-9]{32}\.png", name):
                raise RuntimeError("Invalid path in snapshot manifest")
            source = snapshot / name
            if source.is_symlink() or not source.is_file() or digest(source) != expected:
                raise RuntimeError("Snapshot file verification failed")
            target = restored / name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        counts = inspect(restored)
        if counts != manifest["counts"]:
            raise RuntimeError("Restored counts differ from snapshot")
        return {
            "restored_in_isolated_directory": True,
            "file_hashes_verified": True,
            "sqlite_integrity_verified": True,
            "owners_and_images_verified": True,
            "counts": counts,
        }


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("PERSONAL_QWEN_DATA_DIR", "/var/lib/personal-qwen")),
    )
    parser.add_argument("--verify", type=Path, help="Verify an existing snapshot without changing live data")
    return parser.parse_args(argv)


def copy_databases(data: Path, snapshot: Path) -> None:
    for name in ("app.sqlite3", "auth.sqlite3"):
        with read_db(data / name) as source, closing(sqlite3.connect(snapshot / name)) as target:
            source.backup(target)
            target.execute("PRAGMA journal_mode=DELETE")
    # Restoring a snapshot requires users to sign in again; never resurrect old sessions.
    with closing(sqlite3.connect(snapshot / "auth.sqlite3")) as auth:
        with auth:
            auth.execute("DELETE FROM sessions")


def copy_attachments_and_configs(data: Path, snapshot: Path) -> None:
    with read_db(snapshot / "app.sqlite3") as app:
        images = {row[0] for row in app.execute("SELECT DISTINCT image FROM messages WHERE image IS NOT NULL")}
    (snapshot / "images").mkdir(mode=0o700)
    for image in images:
        if not re.fullmatch(r"[a-f0-9]{32}\.png", image):
            raise RuntimeError("Unexpected image name")
        source = data / "images" / image
        if source.is_symlink():
            raise RuntimeError("Attachment must not be a symlink")
        # A concurrent deletion makes the backup fail instead of claiming an incomplete backup is valid.
        shutil.copyfile(source, snapshot / "images" / image)
    for name in ("cloud-config.json", "cloud-credential.json"):
        source = data / name
        if source.is_symlink():
            raise RuntimeError("Configuration must not be a symlink")
        if source.is_file():
            shutil.copyfile(source, snapshot / name)


def write_manifest(snapshot: Path) -> None:
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "counts": inspect(snapshot),
        "sha256": {},
        "sessions_removed_from_copy": True,
    }
    for path in sorted(snapshot.rglob("*")):
        if path.is_file():
            path.chmod(0o600)
            manifest["sha256"][path.relative_to(snapshot).as_posix()] = digest(path)
    (snapshot / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def create_snapshot(data: Path) -> Path:
    backup_root = data / "backups"
    backup_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if backup_root.is_symlink():
        raise RuntimeError("Backup directory must not be a symlink")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    snapshot = backup_root / ("snapshot-" + stamp)
    snapshot.mkdir(mode=0o700)
    copy_databases(data, snapshot)
    copy_attachments_and_configs(data, snapshot)
    write_manifest(snapshot)
    return snapshot


def main(argv=None) -> None:
    args = parse_args(argv)
    os.umask(0o077)
    if args.verify:
        print(json.dumps(verify(args.verify.resolve()), ensure_ascii=False, indent=2))
        return
    snapshot = create_snapshot(args.data_dir.resolve())
    result = {
        "snapshot": str(snapshot),
        "verification": verify(snapshot),
        "scope": "same-host recovery check; not an off-host disaster recovery backup",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
