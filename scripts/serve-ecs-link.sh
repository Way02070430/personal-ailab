#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mode=${1:-model}
[[ "$mode" == model || "$mode" == view ]] || { echo 'Mode must be model or view.' >&2; exit 1; }
host=$(python3 -c 'import json; from pathlib import Path; print(json.loads((Path.home()/".config/personal-qwen/ecs.json").read_text())["host"])')
[[ "$host" =~ ^[a-zA-Z0-9.-]+$ ]] || { echo 'Invalid ECS hostname.' >&2; exit 1; }
key_dir="$HOME/.ssh/personal-qwen"
state_dir="$HOME/.local/state/personal-qwen"
mkdir -p "$state_dir"
chmod 0700 "$state_dir"
exec 9>"$state_dir/ecs-$mode.lock"
flock -n 9 || { echo "ECS $mode link already running."; exit 0; }
printf '%s\n' "$$" > "$state_dir/ecs-$mode.pid"
if [[ "$mode" == model ]]; then
  account=qwen-tunnel
  key="$key_dir/ecs-model_ed25519"
  forwarding=(-R 127.0.0.1:18080:127.0.0.1:8080)
else
  account=qwen-view
  key="$key_dir/ecs-view_ed25519"
  forwarding=(-L 127.0.0.1:8012:127.0.0.1:18010)
fi
[[ -f "$key" && -f "$key_dir/ecs_known_hosts" ]] || { echo 'Missing private key or verified host key.' >&2; exit 1; }
child=''
finish() {
  trap - EXIT TERM INT
  if [[ -n "$child" ]]; then kill "$child" 2>/dev/null || true; wait "$child" 2>/dev/null || true; fi
  rm -f -- "$state_dir/ecs-$mode.pid"
}
trap finish EXIT
trap 'exit 0' TERM INT
while true; do
  printf '%s Starting ECS %s link\n' "$(date -Is)" "$mode"
  ssh -NT -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes \
    -o KexAlgorithms=curve25519-sha256,ecdh-sha2-nistp256 \
    -o "ProxyCommand=python3 '$script_dir/ssh_tcp_clamp.py' %h %p" \
    -o "UserKnownHostsFile=$key_dir/ecs_known_hosts" -o ConnectTimeout=10 \
    -o ServerAliveInterval=20 -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes \
    -i "$key" "${forwarding[@]}" "$account@$host" &
  child=$!
  wait "$child" || true
  child=''
  echo 'Link disconnected; retrying in 10 seconds.'
  sleep 10 & child=$!; wait "$child" || true; child=''
done
