#!/usr/bin/env python3
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import time
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "configs/qwen3.5-9b.json").read_text())


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(artifact):
    directory = ROOT / CONFIG["model_directory"]
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / artifact["filename"]
    if destination.exists():
        if destination.stat().st_size != artifact["size"] or checksum(destination) != artifact["sha256"]:
            raise RuntimeError(f"Existing file failed verification: {destination}")
        print(f"VERIFIED {destination.name}", flush=True)
        return

    partial = destination.with_suffix(destination.suffix + ".part")
    url = (
        f"https://huggingface.co/{CONFIG['repository']}/resolve/"
        f"{CONFIG['revision']}/{quote(artifact['filename'])}?download=true"
    )
    command = [
        "curl", "--location", "--fail", "--silent", "--show-error",
        "--retry", "4", "--retry-all-errors", "--retry-delay", "3",
        "--connect-timeout", "20", "--speed-limit", "1024", "--speed-time", "90",
        "--continue-at", "-", "--output", str(partial), url,
    ]
    started = time.monotonic()
    print(f"DOWNLOADING {destination.name} ({artifact['size'] / 1e9:.2f} GB)", flush=True)
    process = subprocess.Popen(command)
    try:
        while process.poll() is None:
            time.sleep(15)
            downloaded = partial.stat().st_size if partial.exists() else 0
            elapsed = time.monotonic() - started
            print(
                f"PROGRESS {destination.name}: {downloaded / 1e9:.2f}/{artifact['size'] / 1e9:.2f} GB "
                f"({downloaded / artifact['size']:.1%}), elapsed {elapsed:.0f}s",
                flush=True,
            )
        if process.returncode:
            raise RuntimeError(f"Download failed for {destination.name}: curl exit {process.returncode}")
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait()

    if partial.stat().st_size != artifact["size"]:
        raise RuntimeError(f"Unexpected file size: {partial}")
    print(f"VERIFYING SHA256 {destination.name}", flush=True)
    if checksum(partial) != artifact["sha256"]:
        raise RuntimeError(f"SHA256 mismatch: {partial}")
    partial.replace(destination)
    print(f"READY {destination}", flush=True)


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(download, CONFIG["files"]))
