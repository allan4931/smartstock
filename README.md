# SmartStock
Inventory, sales, transactions and accounting for small businesses. Monorepo.

| Folder | Contents | Deployed to |
|---|---|---|
| `frontend/` | React, TypeScript, Tailwind, Vite | Vercel |
| `backend/` | Django, Django REST Framework | VPS (gunicorn + nginx) |
| `infrastructure/` | nginx, systemd, deployment scripts | VPS |
| `docs/` | Architecture, deployment, backend feature status | |
| `.github/workflows/` | CI and deployment | GitHub Actions |

| Branch | Environment | API |
|---|---|---|
| `main` | production | https://api.mysmartstock.online |
| `develop` | sandbox | https://sandbox-api.mysmartstock.online |

**New here? Read `docs/HANDOVER.md` first.**

All application data is stored in PostgreSQL on Supabase (one project per environment). Start with `docs/deployment.md`.
Honest status: see `docs/backend-status.md`. The backend has never been run against a real database, and the frontend starter has not been built with npm yet.
