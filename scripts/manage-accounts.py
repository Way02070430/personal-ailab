#!/usr/bin/env python3
"""Create the first administrator locally; passwords are never command arguments."""
import argparse
import getpass
import os
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.auth import AuthStore
from backend.settings import Settings


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default="admin")
    parser.add_argument(
        "--generate",
        action="store_true",
        help="Save a temporary password to an owner-only file; require changing it at login",
    )
    args = parser.parse_args(argv)
    directory = Settings.load().data_dir
    auth = AuthStore(directory / "auth.sqlite3")
    if auth.first_admin():
        raise SystemExit("An administrator already exists; no account or password changed.")
    if args.generate:
        path = directory / "admin-initial-password.txt"
        password = secrets.token_urlsafe(24)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(descriptor, "w") as output:
                output.write(password + "\n")
            auth.create_user(args.username, password, role="admin", must_change=True)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        print(f"Administrator created: {args.username}. Temporary password saved privately to: {path}")
        print("Read it in your own terminal; the first login requires choosing a new password.")
        return
    password = getpass.getpass("Administrator password (12-128 characters, hidden): ")
    if password != getpass.getpass("Repeat password (hidden): "):
        raise SystemExit("Passwords do not match.")
    auth.create_user(args.username, password, role="admin", must_change=False)
    print(f"Administrator created: {args.username}. Restart the platform to assign legacy conversations.")


if __name__ == "__main__":
    main()
