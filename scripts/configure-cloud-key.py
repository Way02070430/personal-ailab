#!/usr/bin/env python3
"""Run in WSL terminal; never supply the API key as an argument."""
import argparse
import getpass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.providers import CloudRegistry
from backend.settings import Settings

parser = argparse.ArgumentParser(description="Configure a backend-only cloud credential")
parser.add_argument("--clear", action="store_true", help="Remove the saved credential")
args = parser.parse_args()
registry = CloudRegistry(Settings.load().data_dir)
if args.clear:
    registry.key_path.unlink(missing_ok=True)
    print("Saved cloud credential removed.")
else:
    config = registry.load()
    if not config.base_url or not config.model_id:
        raise SystemExit("Save the cloud endpoint and model in the platform first.")
    print(f"Endpoint: {config.base_url}\nModel: {config.model_id}")
    try:
        registry.set_key(getpass.getpass("API key (hidden): "))
    except ValueError as error:
        raise SystemExit(str(error))
    print("Credential saved for this endpoint. Return to the platform and test the connection.")
