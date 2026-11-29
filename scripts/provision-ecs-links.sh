#!/usr/bin/env bash
# Run as root on ECS with the two PUBLIC key files as arguments.
set -euo pipefail
[[ $(id -u) == 0 && $# == 2 ]] || { echo 'Usage (root): provision-ecs-links.sh model.pub viewer.pub' >&2; exit 1; }
model_public=$1
view_public=$2
ssh-keygen -lf "$model_public"
ssh-keygen -lf "$view_public"
for account in qwen-tunnel qwen-view; do
  if ! id "$account" >/dev/null 2>&1; then
    useradd --system --create-home --home-dir "/var/lib/$account" --shell /usr/sbin/nologin "$account"
  fi
  [[ $(getent passwd "$account" | cut -d: -f6) == "/var/lib/$account" ]] || { echo 'Unexpected pre-existing account home.' >&2; exit 1; }
  install -d -m 0700 -o "$account" -g "$account" "/var/lib/$account/.ssh"
done
install -m 0600 -o qwen-tunnel -g qwen-tunnel "$model_public" /var/lib/qwen-tunnel/.ssh/authorized_keys
install -m 0600 -o qwen-view -g qwen-view "$view_public" /var/lib/qwen-view/.ssh/authorized_keys
config=/etc/ssh/sshd_config.d/60-personal-qwen-links.conf
previous=$(mktemp /tmp/qwen-sshd-config.XXXXXX)
had_previous=false
if [[ -f "$config" ]]; then cp "$config" "$previous"; had_previous=true; fi
cat > "$config" <<'EOF'
Match User qwen-tunnel
    AuthenticationMethods publickey
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    AllowTcpForwarding remote
    AllowStreamLocalForwarding no
    PermitListen 127.0.0.1:18080
    GatewayPorts no
    PermitTTY no
    X11Forwarding no
    AllowAgentForwarding no
    MaxSessions 0
Match User qwen-view
    AuthenticationMethods publickey
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    AllowTcpForwarding local
    AllowStreamLocalForwarding no
    PermitOpen 127.0.0.1:18010
    PermitListen none
    GatewayPorts no
    PermitTTY no
    X11Forwarding no
    AllowAgentForwarding no
    MaxSessions 0
Match all
EOF
if ! /usr/sbin/sshd -t; then
  if $had_previous; then cp "$previous" "$config"; else rm -- "$config"; fi
  rm -- "$previous"
  echo 'SSH configuration validation failed; previous configuration restored.' >&2
  exit 1
fi
rm -- "$previous"
systemctl reload ssh
for account in qwen-tunnel qwen-view; do
  /usr/sbin/sshd -T -C "user=$account,host=localhost,addr=127.0.0.1" | grep -E '^(allowtcpforwarding|permitlisten|permitopen|maxsessions|passwordauthentication|gatewayports) '
done
cat /etc/ssh/ssh_host_ed25519_key.pub
