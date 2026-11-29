#!/usr/bin/env bash
# Verify Engine + Compose without requiring access to Docker Hub.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get install -y --no-install-recommends busybox-static
check_dir=$(mktemp -d /tmp/personal-qwen-docker-check.XXXXXX)
cleanup() {
  docker compose -p personal-qwen-host-check -f "$check_dir/compose.yaml" down --remove-orphans >/dev/null 2>&1 || true
  # Only generated files beneath this verified mktemp directory are removed.
  case "$check_dir" in /tmp/personal-qwen-docker-check.*) rm -r -- "$check_dir" ;; esac
}
trap cleanup EXIT
cp /bin/busybox "$check_dir/busybox"
cat > "$check_dir/Dockerfile" <<'EOF'
FROM scratch
COPY busybox /bin/busybox
USER 65534:65534
CMD ["/bin/busybox", "echo", "personal-qwen-container-ok"]
EOF
docker build --network=none --pull=false -t personal-qwen-host-check:local "$check_dir"
cat > "$check_dir/compose.yaml" <<'EOF'
services:
  verify:
    image: personal-qwen-host-check:local
    pull_policy: never
    read_only: true
    mem_limit: 64m
    cpus: 0.25
    cap_drop: [ALL]
    security_opt: [no-new-privileges:true]
EOF
docker compose -p personal-qwen-host-check -f "$check_dir/compose.yaml" config --quiet
docker compose -p personal-qwen-host-check -f "$check_dir/compose.yaml" run --rm verify
docker info --format 'Server={{.ServerVersion}} Logging={{.LoggingDriver}} Driver={{.Driver}}'
docker compose version
systemctl is-active docker
systemctl is-enabled docker
free -h
df -h /
ss -lnt
