#!/usr/bin/env bash
# Deploys one environment. Run as the smartstock user: deploy.sh production|sandbox [source-branch]
# The logic is wrapped in a function and called at the end so that updating this file mid-run is safe.
set -euo pipefail

main() {
  local env_name="${1:-}" branch default_branch
  case "$env_name" in
    production) default_branch=main ;;
    sandbox) default_branch=develop ;;
    *) echo "usage: deploy.sh production|sandbox" >&2; return 2 ;;
  esac
  branch="${2:-$default_branch}"
  case "$env_name:$branch" in
    production:main|sandbox:main|sandbox:develop) ;;
    *) echo "unsupported deployment source branch for $env_name: $branch" >&2; return 2 ;;
  esac
  local root="/var/www/smartstock/$env_name" app="/var/www/smartstock/$env_name/app"
  [ -f "$root/.env" ] || { echo "Missing $root/.env" >&2; return 1; }

  git -C "$app" fetch --prune origin "$branch"
  git -C "$app" checkout "$branch"
  git -C "$app" reset --hard "origin/$branch"

  "$root/venv/bin/pip" install --quiet --upgrade pip
  "$root/venv/bin/pip" install --quiet -r "$app/backend/requirements/production.txt"

  set -a
  # shellcheck disable=SC1091
  . "$root/.env"
  set +a
  cd "$app/backend"
  "$root/venv/bin/python" manage.py migrate --noinput
  "$root/venv/bin/python" manage.py collectstatic --noinput
  "$root/venv/bin/python" manage.py check --deploy
  sudo -n systemctl restart "smartstock-$env_name"
  echo "Deployed $env_name from $branch."
}

main "$@"
exit $?
