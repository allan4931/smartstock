# Backend (Django + DRF)
Apps live in `apps/`, configuration in `config/settings/` (`base`, `production`, `sandbox`, `test`). App data is stored in PostgreSQL (Supabase); tests use isolated in-memory SQLite.

    python -m venv .venv && . .venv/bin/activate
    pip install -r requirements/dev.txt
    cp .env.example .env   # edit, then: set -a; . ./.env; set +a
    python manage.py makemigrations organisations inventory accounting sales expenses customers suppliers
    python manage.py migrate
    python tools/static_check.py   # offline checks, no database needed
    python -m unittest tests.test_ledger tests.test_sales_calc tests.test_rules tests.test_series tests.test_csvexport tests.test_settings tests.test_assistant tests.test_tokens tests.test_permissions tests.test_pdf tests.test_google
    python -m pytest                # database-backed API tests, isolated SQLite
Status of each feature: `../docs/backend-status.md`.
