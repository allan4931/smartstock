#!/usr/bin/env bash
# One-time server setup (Ubuntu/Debian). Run as root:  REPO_URL=git@github.com:you/smartstock.git ./bootstrap-server.sh
set -euo pipefail

main() {
  : "${REPO_URL:?Set REPO_URL to the git clone URL}"
  [ "$(id -u)" -eq 0 ] || { echo "Run as root" >&2; return 1; }
  local root=/var/www/smartstock app_user=smartstock

  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y nginx git python3-venv certbot
  id "$app_user" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$app_user"
  mkdir -p "$root"

  local pair env_name branch
  for pair in production:main sandbox:develop; do
    env_name="${pair%%:*}"; branch="${pair##*:}"
    mkdir -p "$root/$env_name/static"
    [ -d "$root/$env_name/app/.git" ] || git clone --branch "$branch" "$REPO_URL" "$root/$env_name/app"
    [ -d "$root/$env_name/venv" ] || python3 -m venv "$root/$env_name/venv"
    if [ ! -f "$root/$env_name/.env" ]; then
      cp "$root/$env_name/app/backend/.env.example" "$root/$env_name/.env"
    fi
    chmod 600 "$root/$env_name/.env"
    chown -R "$app_user":"$app_user" "$root/$env_name"
    install -m 644 "$root/$env_name/app/infrastructure/systemd/smartstock-$env_name.service" /etc/systemd/system/
  done
  chmod 755 "$root" "$root/production" "$root/sandbox" "$root/production/static" "$root/sandbox/static"

  install -m 644 "$root/production/app/infrastructure/nginx/api.mysmartstock.online.conf" /etc/nginx/sites-available/
  install -m 644 "$root/production/app/infrastructure/nginx/sandbox-api.mysmartstock.online.conf" /etc/nginx/sites-available/

  local tmp
  tmp="$(mktemp)"
  {
    echo "$app_user ALL=(root) NOPASSWD: /usr/bin/systemctl restart smartstock-production, /usr/bin/systemctl restart smartstock-sandbox"
    echo "$app_user ALL=(root) NOPASSWD: /bin/systemctl restart smartstock-production, /bin/systemctl restart smartstock-sandbox"
  } > "$tmp"
  visudo -cf "$tmp"
  install -m 440 "$tmp" /etc/sudoers.d/smartstock
  rm -f "$tmp"

  systemctl daemon-reload
  systemctl enable smartstock-production smartstock-sandbox
  cat <<MSG
Server prepared. Remaining manual steps (see docs/deployment.md):
  1. Edit $root/production/.env and $root/sandbox/.env
  2. Obtain TLS certificates with certbot, then enable the nginx sites
  3. Run deploy.sh for each environment
MSG
}

main "$@"
exit $?
