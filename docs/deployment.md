# Deployment
## 1. Supabase
Create two projects (production, sandbox). Copy each project's **Session pooler** connection string into that environment's `DATABASE_URL`. Disable the Data API (see architecture.md).

## 2. DNS
`api.mysmartstock.online` and `sandbox-api.mysmartstock.online` as A/AAAA records to the VPS. Point both `mysmartstock.online` and `www.mysmartstock.online` at Vercel.

## 3. VPS (once)
1. As root: `REPO_URL=<clone url> bash infrastructure/scripts/bootstrap-server.sh` (for a private repo, first add a read-only deploy key for the `smartstock` user).
2. Edit `/var/www/smartstock/production/.env` and `/var/www/smartstock/sandbox/.env` from the examples.
3. Certificates: `certbot certonly --nginx -d api.mysmartstock.online` and the same for `sandbox-api.mysmartstock.online`.
4. Enable the sites: `ln -s /etc/nginx/sites-available/<domain>.conf /etc/nginx/sites-enabled/ && nginx -t && systemctl reload nginx`.
5. Generate migrations once on your machine (`backend/README.md`), commit them, then deploy.
6. As `smartstock`: deploy the sandbox with `bash /var/www/smartstock/sandbox/app/infrastructure/scripts/deploy.sh sandbox main` (or `develop`), then deploy production with `bash /var/www/smartstock/production/app/infrastructure/scripts/deploy.sh production main`; `systemctl start` is done by the script's restart.
Layout per environment: `/var/www/smartstock/<env>/{app,venv,static,.env}`.

## 4. GitHub
Create GitHub environments `production` and `sandbox` with secrets `VPS_HOST`, `VPS_USER`, `VPS_SSH_KEY`, `VPS_KNOWN_HOSTS` (output of `ssh-keyscan <host>`). Protect `main` and `develop` and require the CI check. Pushes to `main` deploy production and the same source revision to sandbox; pushes to `develop` deploy sandbox from `develop`. The sandbox workflow can also be run manually with either source branch.

## 5. Vercel
Import the repo, root directory `frontend`, production branch `main`. The build serves the landing page at `/` and the app for app routes; it requires `VITE_API_URL` to be set to an HTTPS API origin.

- Production: `VITE_API_URL=https://api.mysmartstock.online`
- Preview/sandbox: `VITE_API_URL=https://sandbox-api.mysmartstock.online`

Set these as Vercel environment variables for the matching environments. Do not rely on a local `.env` file being present in Vercel. The sandbox backend must set `CSRF_COOKIE_NAME=sandbox_csrftoken`. Use a stable custom sandbox frontend hostname under the same parent domain as its API; Vercel's default `vercel.app` preview host cannot use the shared-domain session and CSRF cookies.

Production backend settings use `FRONTEND_URL=https://www.mysmartstock.online`; add both `https://www.mysmartstock.online` and `https://mysmartstock.online` to `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS`, and keep `COOKIE_DOMAIN=.mysmartstock.online`. The example also retains the old `app` subdomain for compatibility. Configure equivalent sandbox values. These settings are validated when production settings load. See `backend/.env.example`.
