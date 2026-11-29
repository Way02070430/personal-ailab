#!/usr/bin/env bash
# Ubuntu 24.04 ECS host preparation. Run as root; opens no application ports.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
docker_apt_url=${DOCKER_APT_URL:-https://download.docker.com/linux/ubuntu}
case "$docker_apt_url" in
  https://download.docker.com/linux/ubuntu|https://mirrors.aliyun.com/docker-ce/linux/ubuntu) ;;
  *) echo 'Use the Docker repository or the Aliyun Docker CE mirror.' >&2; exit 1 ;;
esac

[[ $(id -u) == 0 ]] || { echo 'Run as root.' >&2; exit 1; }
. /etc/os-release
[[ "$ID" == ubuntu && "$VERSION_ID" == 24.04 ]] || {
  echo 'This script supports Ubuntu 24.04 only.' >&2; exit 1;
}
for package in docker.io docker-compose docker-compose-v2 podman-docker containerd runc; do
  if dpkg-query -W -f='${Status}' "$package" 2>/dev/null | grep -qx 'install ok installed'; then
    echo "Conflicting package installed: $package. Review it before proceeding." >&2
    exit 1
  fi
done

apt-get update
apt-get install -y --no-install-recommends ca-certificates curl python3
install -m 0755 -d /etc/apt/keyrings
curl --retry 2 --connect-timeout 10 --max-time 60 -fsSL "$docker_apt_url/gpg" -o /etc/apt/keyrings/docker.asc
chmod 0644 /etc/apt/keyrings/docker.asc
cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: $docker_apt_url
Suites: noble
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update
apt-get install -y --no-install-recommends docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Bound container log growth on the 40 GiB disk, preserving existing settings.
install -m 0755 -d /etc/docker
python3 - <<'PY'
import json
from pathlib import Path

path = Path('/etc/docker/daemon.json')
original = path.read_text() if path.exists() else None
config = json.loads(original) if original else {}
if 'log-driver' not in config and 'log-opts' not in config:
    config.update({'log-driver': 'local', 'log-opts': {'max-size': '10m', 'max-file': '3'}})
    if original:
        backup = path.with_suffix('.json.before-personal-qwen')
        if not backup.exists():
            backup.write_text(original)
    path.write_text(json.dumps(config, indent=2) + '\n')
PY
dockerd --validate --config-file=/etc/docker/daemon.json
systemctl enable --now docker
systemctl restart docker
docker version
docker compose version
docker buildx version
systemctl is-active docker
systemctl is-enabled docker
