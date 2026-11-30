#!/usr/bin/env python3
"""Whitelist source packaging; optional private SQLite online snapshot for initial deployment."""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.settings import Settings


def build_source_archive() -> dict:
    source_archive = ROOT / ".cache/ecs-transfer/source.tar.gz"
    source_archive.parent.mkdir(parents=True, exist_ok=True)
    files = [
        ROOT / name
        for name in (
            "Dockerfile",
            ".dockerignore",
            "backend/requirements-runtime.lock.txt",
            "configs/qwen3.5-9b.json",
            "scripts/manage-accounts.py",
            "scripts/configure-cloud-key.py",
        )
    ]
    files += sorted((ROOT / "backend").glob("*.py"))
    files += sorted(path for path in (ROOT / "frontend/dist").rglob("*") if path.is_file())
    files += sorted(path for path in (ROOT / "deploy").iterdir() if path.is_file() and path.suffix in {".yaml", ".private", ".https"})
    files += sorted((ROOT / ".cache/ecs-transfer/wheelhouse").glob("*.whl"))
    assert (ROOT / "frontend/dist/index.html").is_file(), "Build the frontend first."
    assert len(list((ROOT / ".cache/ecs-transfer/wheelhouse").glob("*.whl"))) >= 18, "Download the locked runtime wheels first."
    with tarfile.open(source_archive, "w:gz") as archive:
        for path in files:
            if path.is_symlink():
                raise SystemExit("Source bundle does not accept symlinks.")
            archive.add(path, arcname=str(path.relative_to(ROOT)), recursive=False)
    return {"source_archive": str(source_archive), "files": len(files), "bytes": source_archive.stat().st_size}


def build_private_data_archive() -> dict:
    data = Settings.load().data_dir
    private = Path.home() / ".cache/personal-qwen/ecs-transfer"
    private.mkdir(parents=True, exist_ok=True)
    os.chmod(private, 0o700)
    with tempfile.TemporaryDirectory(prefix="snapshot-", dir=private) as scratch_dir:
        scratch = Path(scratch_dir)
        # Accounts cannot be deleted by the app. App-first, auth-second captures all referenced owners.
        for name in ("app.sqlite3", "auth.sqlite3"):
            with sqlite3.connect(data / name) as source:
                target = sqlite3.connect(scratch / name)
                try:
                    source.backup(target)
                finally:
                    target.close()
        with sqlite3.connect(scratch / "auth.sqlite3") as db:
            db.execute("DELETE FROM sessions")
        with sqlite3.connect(scratch / "app.sqlite3") as db:
            images = [row[0] for row in db.execute("SELECT DISTINCT image FROM messages WHERE image IS NOT NULL")]
            counts = {
                "conversations": db.execute("SELECT COUNT(*) FROM conversations").fetchone()[0],
                "messages": db.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
            }
        archive_path = private / "initial-data.tar.gz"
        descriptor = os.open(archive_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as output, tarfile.open(fileobj=output, mode="w:gz") as archive:
            for name in ("app.sqlite3", "auth.sqlite3"):
                archive.add(scratch / name, arcname=name, recursive=False)
            for name in ("cloud-config.json", "cloud-credential.json"):
                if (data / name).is_file():
                    archive.add(data / name, arcname=name, recursive=False)
            for name in images:
                if not re.fullmatch(r"[a-f0-9]{32}\.png", name):
                    raise SystemExit("Unexpected image filename; refusing archive.")
                archive.add(data / "images" / name, arcname="images/" + name, recursive=False)
        return {"private_data_archive": str(archive_path), "bytes": archive_path.stat().st_size, "counts": counts, "images": len(images), "sessions_copied": False}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", action="store_true", help="Also create a private data archive outside the project")
    args = parser.parse_args(argv)
    print(json.dumps(build_source_archive()))
    if args.data:
        print(json.dumps(build_private_data_archive()))


if __name__ == "__main__":
    main()
