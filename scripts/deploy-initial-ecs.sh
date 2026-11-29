#!/usr/bin/env bash
# Root on ECS. Inputs are the two verified archives uploaded by Workbench.
set -euo pipefail
[[ $(id -u) == 0 && $# == 2 ]] || { echo 'Usage: deploy-initial-ecs.sh SOURCE_SHA256 DATA_SHA256' >&2; exit 1; }
[[ $1 =~ ^[a-f0-9]{64}$ && $2 =~ ^[a-f0-9]{64}$ ]] || exit 1
printf '%s  %s\n' "$1" /opt/personal-qwen/setup/source.tar.gz | sha256sum --check
printf '%s  %s\n' "$2" /opt/personal-qwen/setup/private/initial-data.tar.gz | sha256sum --check
python3 - <<'PY'
from pathlib import Path, PurePosixPath
import os
import re
import tarfile

code = Path('/opt/personal-qwen/app')
code.mkdir(parents=True, exist_ok=True)
allowed = {'Dockerfile', '.dockerignore', 'backend', 'configs', 'frontend', 'scripts', 'deploy'}
with tarfile.open('/opt/personal-qwen/setup/source.tar.gz') as archive:
    for member in archive.getmembers():
        name = PurePosixPath(member.name)
        wheel = len(name.parts) == 4 and name.parts[:3] == ('.cache', 'ecs-transfer', 'wheelhouse') and member.name.endswith('.whl')
        if name.is_absolute() or '..' in name.parts or not name.parts or not (name.parts[0] in allowed or wheel) or not member.isfile():
            raise SystemExit('Unexpected source archive entry')
    archive.extractall(code, filter='data')
data = Path('/var/lib/personal-qwen')
if (data / 'app.sqlite3').exists() or (data / 'auth.sqlite3').exists():
    raise SystemExit('Cloud database already exists; refusing to replace live data. Build/restart separately.')
data.mkdir(parents=True, exist_ok=True)
os.chmod(data, 0o700)
with tarfile.open('/opt/personal-qwen/setup/private/initial-data.tar.gz') as archive:
    for member in archive.getmembers():
        if not member.isfile() or not (member.name in {'app.sqlite3', 'auth.sqlite3', 'cloud-config.json', 'cloud-credential.json'} or re.fullmatch(r'images/[a-f0-9]{32}\.png', member.name)):
            raise SystemExit('Unexpected private archive entry')
    archive.extractall(data, filter='data')
for path in [data, *data.rglob('*')]:
    os.chown(path, 10001, 10001)
    os.chmod(path, 0o700 if path.is_dir() else 0o600)
print('Verified source and private snapshot imported. No credentials displayed.')
PY
docker compose -f /opt/personal-qwen/app/deploy/compose.yaml config --quiet
docker compose -f /opt/personal-qwen/app/deploy/compose.yaml build platform
docker compose -f /opt/personal-qwen/app/deploy/compose.yaml up -d --wait --wait-timeout 90
curl -fsS --max-time 5 http://127.0.0.1:18010/api/health
echo
docker compose -f /opt/personal-qwen/app/deploy/compose.yaml ps
