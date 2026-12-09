# Architecture
- **Frontend:** Vite builds the existing landing and single-file app pages for Vercel. The app talks to the API using the build-time `VITE_API_URL` HTTPS origin and session cookies (`credentials: "include"`), so the web app and API domains must share a parent domain (for example `app.mysmartstock.online` and `api.mysmartstock.online`). The React starter is not yet the application UI.
- **Backend:** Django + DRF behind nginx and gunicorn (unix socket). Apps in `backend/apps/`, settings in `backend/config/settings/`.
- **Database:** Supabase PostgreSQL is the only datastore. Django owns the schema and migrations. Use the **Session pooler** connection string (IPv4 friendly, port 5432). Set `DB_POOLED=1` only if you use the transaction pooler on port 6543.
- **Multi-tenancy:** every record has an organisation; access is checked on the server from the user's membership (`apps/common/tenancy.py`).
- **Accounting:** double-entry ledger (`apps/accounting/ledger.py`); sales, purchases, expenses, refunds and payments all post balanced journal entries.
- **Environments:** production (`main`) and sandbox (`develop`) are fully separate: own checkout, virtualenv, `.env`, systemd service, socket, cookie names and Supabase project.

## Security notes
- Supabase can expose tables in the `public` schema through its own REST API. Django is the only intended client, so turn the Data API off for the project (or enable row level security on every table). Never put Supabase anon or service keys in the frontend.
- `.env` files are mode 600 and never committed. Production `DEBUG` is hard-coded off.
