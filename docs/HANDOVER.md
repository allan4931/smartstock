# SmartStock: handover and first run

**Read this first.** Production is deployed at `https://www.mysmartstock.online` with its API at `https://api.mysmartstock.online`. The production page and public API configuration endpoint respond, but this does not verify authenticated business workflows. Run checks with the test settings or a separate sandbox database; never point automated tests at production data.

## 1. Run it locally (about 15 minutes)

Needs: Python 3.12, and PostgreSQL (local, or a Supabase project).

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements/dev.txt
cp .env.example .env
```

Edit `backend/.env` for local use (keep one `KEY=value` per line, no comments after a value):

```
DJANGO_SETTINGS_MODULE=config.settings.sandbox
DJANGO_SECRET_KEY=any-long-random-string
DJANGO_DEBUG=1
ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/smartstock
DB_SSLMODE=disable
FRONTEND_URL=http://localhost:8000/app
```

(Supabase instead of a local database: use its **Session pooler** connection string and leave `DB_SSLMODE=require`.)

```bash
createdb smartstock                       # local Postgres only
set -a; . ./.env; set +a                  # load the settings into your shell
python manage.py check
python manage.py makemigrations organisations inventory accounting sales expenses customers suppliers
python manage.py migrate
python manage.py runserver
```

Open **http://localhost:8000/app/** (development only; the app must be served from the same address as the API).
Emails (password reset, verification, invitations) are printed in the terminal running `runserver`.

## 2. Check that it works (tick each)

1. Register a business, sign out, sign in. 2. Add a product, receive stock (pay by cash). 3. Sell it at the Sell screen and print the receipt.
4. Refund the sale (Money > Sales). 5. Add an expense. 6. Money > Reports shows profit, balance sheet and cash flow; download the PDF.
7. Money > Journals: post an owner-capital entry (cash debit, owner's capital credit). 8. Team: invite a second email as cashier; open the emailed link
(from the terminal) in a private window, register with that email, and check the cashier sees no Reports or Team. 9. Dashboard "Ask about your business" says
"not set up" until you add an API key. 10. Turn off your network in the browser, make a cash sale, turn it back on: it uploads once.

## 3. Run the automatic checks

```bash
python tools/static_check.py                                   # no database needed
python -m unittest tests.test_ledger tests.test_sales_calc tests.test_rules tests.test_series tests.test_csvexport tests.test_settings tests.test_assistant tests.test_tokens tests.test_permissions tests.test_pdf tests.test_google
pytest                                                         # needs the database; includes the organisation-isolation test
```

Browser checks (needs `pip install playwright && playwright install chromium`):
`cd frontend/legacy && python -m http.server 8765 &` then `python check_flows.py` and `python check_responsive.py`.

## 4. Optional switches (all off until configured; nothing else is affected)

| Feature | What to set |
|---|---|
| Google sign-in | `GOOGLE_CLIENT_ID` (Google Cloud Console > Credentials > OAuth client ID, type Web; add your web origins under *Authorized JavaScript origins*; no secret needed) |
| AI assistant | `ANTHROPIC_API_KEY` |
| Real email | `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (and unset `EMAIL_BACKEND`) |

## 5. Going live

Follow `docs/deployment.md` (Supabase, DNS, VPS, GitHub secrets, Vercel). Use a separate Supabase project for sandbox and production, and turn the Supabase Data API off.

## 6. What exists and what does not

Screens live in `frontend/legacy/app.html` (a single-file app), with the landing page in `frontend/legacy/landing-v2.html`. Vite builds and deploys these pages; the React + TypeScript + Tailwind starter is still only a placeholder and **porting the screens into React is not done**. Production builds require `VITE_API_URL` to be set to the HTTPS API origin.
Detailed per-feature status and test counts: `docs/backend-status.md`.

Not built: branches and stock transfers; partial refunds and invoices; closing financial periods and bank reconciliation; subscriptions and payments;
custom named roles; a setup wizard after registration; tax rules per country (one rate per business); product images and camera barcode scanning;
opening the app cold with no connection (needs a service worker). Landing-page reviews are illustrative disclosures, not verified customer endorsements.
