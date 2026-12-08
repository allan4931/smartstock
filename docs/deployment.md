# Deployment
## 1. Supabase
Create two projects (production, sandbox). Copy each project's **Session pooler** connection string into that environment's `DATABASE_URL`. Disable the Data API (see architecture.md).

## 2. DNS
`api.mysmartstock.online` and `sandbox-api.mysmartstock.online` as A/AAAA records to the VPS. Point the web app domain (for example `app.mysmartstock.online`) at Vercel.

## 3. VPS (once)
1. As root: `REPO_URL=<clone url> bash infrastructure/scripts/bootstrap-server.sh` (for a private repo, first add a read-only deploy key for the `smartstock` user).
2. Edit `/var/www/smartstock/production/.env` and `/var/www/smartstock/sandbox/.env` from the examples.
3. Certificates: `certbot certonly --nginx -d api.mysmartstock.online` and the same for `sandbox-api.mysmartstock.online`.
4. Enable the sites: `ln -s /etc/nginx/sites-available/<domain>.conf /etc/nginx/sites-enabled/ && nginx -t && systemctl reload nginx`.
5. Generate migrations once on your machine (`backend/README.md`), commit them, then deploy.
6. As `smartstock`: `bash /var/www/smartstock/sandbox/app/infrastructure/scripts/deploy.sh sandbox`, then `production`; `systemctl start` is done by the script's restart.
Layout per environment: `/var/www/smartstock/<env>/{app,venv,static,.env}`.

## 4. GitHub
Create environments `production` and `sandbox` with secrets `VPS_HOST`, `VPS_USER`, `VPS_SSH_KEY`, `VPS_KNOWN_HOSTS` (output of `ssh-keyscan <host>`). Protect `main` and `develop` and require the CI check. Pushes to `develop` deploy sandbox; pushes to `main` deploy production.

## 5. Vercel
Import the repo, root directory `frontend`, production branch `main`. Set `VITE_API_URL` (and `VITE_CSRF_COOKIE_NAME=sandbox_csrftoken` for the sandbox/preview environment).
