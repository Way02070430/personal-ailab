"""Recovery checks: WAL snapshots, session revocation and damaged backup detection."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/backup-platform.py"
spec = importlib.util.spec_from_file_location("platform_backup", SCRIPT)
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


@pytest.fixture
def snapshot(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    # Keep WAL writers open to exercise online backup while committed pages remain in WAL.
    app = sqlite3.connect(data / "app.sqlite3")
    auth = sqlite3.connect(data / "auth.sqlite3")
    app.executescript("PRAGMA journal_mode=WAL; CREATE TABLE conversations(id TEXT, owner_id TEXT);"
                      "CREATE TABLE messages(id TEXT, image TEXT); INSERT INTO conversations VALUES('c','u');"
                      "INSERT INTO messages VALUES('m',NULL);")
    auth.executescript("PRAGMA journal_mode=WAL; CREATE TABLE users(id TEXT); CREATE TABLE sessions(token TEXT);"
                       "INSERT INTO users VALUES('u'); INSERT INTO sessions VALUES('live-session');")
    try:
        result = subprocess.run([sys.executable, str(SCRIPT), "--data-dir", str(data)], capture_output=True, text=True, check=True)
        result = json.loads(result.stdout)
        yield data, Path(result["snapshot"]), app, auth, result
    finally:
        app.close()
        auth.close()


def test_online_wal_snapshot_preserves_live_sessions(snapshot):
    data, saved, app, auth, result = snapshot
    assert auth.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
    assert result["verification"]["counts"]["sessions"] == 0
    assert result["verification"]["counts"]["messages"] == 1
    assert result["verification"]["restored_in_isolated_directory"]
    manifest = json.loads((saved / "manifest.json").read_text())
    assert not any(name.endswith(("-wal", "-shm")) for name in manifest["sha256"])
    assert app.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1


def test_backup_tampering_is_detected(snapshot):
    _, saved, _, _, _ = snapshot
    with (saved / "app.sqlite3").open("ab") as target:
        target.write(b"damaged")
    with pytest.raises(RuntimeError, match="verification failed"):
        backup.verify(saved)


def test_backup_rejects_manifest_path_escape(snapshot):
    _, saved, _, _, _ = snapshot
    manifest = json.loads((saved / "manifest.json").read_text())
    manifest["sha256"]["../outside"] = "unused"
    (saved / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(RuntimeError, match="Invalid path"):
        backup.verify(saved)
