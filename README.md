# SmartStock
Inventory, sales, transactions and accounting for small businesses. Monorepo.

| Folder | Contents | Deployed to |
|---|---|---|
| `frontend/` | React, TypeScript, Tailwind, Vite | Vercel |
| `backend/` | Django, Django REST Framework | VPS (gunicorn + nginx) |
| `infrastructure/` | nginx, systemd, deployment scripts | VPS |
| `docs/` | Architecture, deployment, backend feature status | |
| `.github/workflows/` | CI and deployment | GitHub Actions |

| Source branch | Environment | API |
|---|---|---|
| `main` | production and sandbox | https://api.mysmartstock.online / https://sandbox-api.mysmartstock.online |
| `develop` (optional) | sandbox | https://sandbox-api.mysmartstock.online |

**New here? Read `docs/HANDOVER.md` first.**

All application data is stored in PostgreSQL on Supabase (one project per environment). Start with `docs/deployment.md`.
The production frontend and API are deployed on the custom domains above. Builds and CI are verified; sign-in and business workflows should still be tested with an authorized account before relying on live business data. See `docs/backend-status.md` for feature details.
