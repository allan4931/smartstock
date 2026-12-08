> Paths in this file predate the monorepo move: apps are now in `backend/apps/`, the prototype screens in `frontend/legacy/`, and `requirements.txt` is `backend/requirements/base.txt`.

# SmartStock backend (in progress)

## Verified
- `python -m unittest tests.test_ledger`: 21 passing tests (`python -m unittest tests.test_ledger tests.test_sales_calc tests.test_rules`) for sale totals, tax, discount and rounding, the double-entry logic (balanced entries, COGS-based profit, reversals, credit purchases) and weighted-average costing. These need no Django.

## Written but NEVER RUN (Django/PostgreSQL were not available)
Settings, URLs, manage.py, organisations (roles, registration, login, join requests, audit log), tenant-scoped API base, products and atomic stock movements, `tests/test_isolation.py`.
Only syntax-checked. Expect bugs on first run.

## First run
    pip install -r requirements.txt
    export DJANGO_SECRET_KEY=... DJANGO_DEBUG=1 DB_PASSWORD=...
    python manage.py makemigrations organisations inventory && python manage.py migrate
    pytest

- `tests/check_responsive.py` (Playwright, mocked API): no overflow at 320 to 1920 px on sign-in, dashboard, sell, products and stock, and the checkout flow shows a receipt. It does not test the real backend.

## Also written, never run
Sales (`sales/`), journal entry storage (`accounting/models.py`, `services.py`), the POS screen. Sales are cash or card only; no split payments, credit sales, refunds or receipts printing yet. Discounts need the `sales.discount` permission.

## Also written, never run (latest)
Full refunds as mirror journal entries plus restock (`refund_sale`), `/reports/` profit and loss from journal lines with a date filter, sales history screen, dashboard date filter. Refunds need the `sales.refund` permission (admin, owner, manager). Partial refunds are not supported.

## Also written, never run (latest)
Expenses (`expenses/`) posting balanced entries (cash, bank, or unpaid to payables), read-only transactions list from journal entries, balance sheet (assets = liabilities + equity, checked in unit tests) returned by `/reports/` as `balance_sheet`, Money screen (Sales, Expenses, All activity). The add-expense form was checked in a browser against a mocked API. The balance sheet has no screen yet.

## Also written, never run (latest)
Team management (`organisations/team.py`): members list, role change, suspend/remove, pending join requests; role rules in `organisations/rules.py` (unit-tested: only the owner manages admins, nobody can change the owner or their own access). Team screen (visible to owner, admin, manager). Approve, role change and suspend were checked in a browser against a mocked API. The Stock tab was removed from navigation (Products has Receive/Remove); invitations by email are not built.

## Also written, never run (latest)
Customers (`customers/`): customer list/add, credit sales (owner, admin, manager only via `sales.credit`) that increase the customer's balance and post to accounts receivable, customer payments (Dr cash/bank, Cr receivables, cannot exceed the balance), refunds of credit sales reduce the balance. The ledger test shows revenue is recognised at the sale and a part payment leaves the right receivable. Screens: Money > Customers and a credit option with customer picker at Sell; the credit sale and payment requests were checked in a browser against a mocked API. Not built: suppliers and payables payments, customer purchase history, statements.

## Also written, never run (latest)
Suppliers and payables (`suppliers/`), purchases and stock write-offs now post to the ledger (receiving stock requires a payment method: cash, bank or credit with a supplier), `ledger.purchase_entry_method / write_off_entry / supplier_payment_entry` (unit-tested). Screens: Money > Suppliers, receive-stock form with payment and supplier; registration screen redesigned (split layout, orange theme, Google shown disabled until credentials exist). Fixed a bug where Receive fired twice because two elements shared the `data-r` attribute.

## Not built yet
Google OAuth, email verification and password reset, invitations, ledger persistence (models) and sale/POS endpoints that call `accounting.ledger`, categories/suppliers/customers, transactions, reports and exports, analytics, AI assistant, notifications, branches, offline sync, React frontend and its connection to this API.

## Checks that now run offline (latest)
- `python tools/static_check.py` (also in CI): undefined names, broken in-repo imports, wrong `module.attribute` references, model-field typos in ORM calls, bad string FK targets, INSTALLED_APPS and URL wiring. Tested by injecting 5 deliberate bugs; it caught all 5. It does not run Django, so it cannot find runtime or database errors.
- Bugs found by reading the code and fixed: duplicate SKU and unknown product caused server errors; any word other than "approve" rejected a join request; approving a request for someone who already had a membership crashed; two simultaneous identical sale submissions could crash one of them.
- Frontend starter passes `tsc --noEmit` using stand-in declarations for React and Vite (the real type packages could not be installed here). `npm run build` itself has not been run.

## Export, notifications and test coverage (latest)
- CSV export (`apps/common/exports.py`, `csvexport.py`): products, sales, expenses, customers, suppliers and activity; needs `reports.export` (owner, admin, accountant); each export is written to the audit log; text cells starting with `= + - @` are neutralised against spreadsheet formula injection (4 unit tests, 28 in total). Backend never run.
- Notification bell: computed from real stock, customer-debt and supplier-balance data already loaded in the app; per-device preferences saved in the browser. Not a server-side notification system (no history, no pending-request or overdue alerts yet).
- **Test coverage correction:** two of my recent "checked at all sizes" statements were based on an out-of-date copy of the responsive script that only covered the dashboard, products and sign-in screens. The full script is now `frontend/legacy/check_responsive.py` (7 widths x every screen), plus `check_flows.py` (13 user-flow checks). Running them found and fixed a real bug: the dashboard overflowed to 344px at 320px wide. Both pass against a mocked API.

## Settings and stock counts (latest)
- `GET/PATCH /api/orgs/<id>/settings/` (owner and admin): business name, type, email, phone, country, address, currency, time zone, tax rate. Validation is in `apps/organisations/settings_rules.py` (5 unit tests; time zones checked with stdlib `zoneinfo`, `tzdata` added to requirements). Changes are written to the audit log. The tax rate set here is what the Sell screen and sale totals use.
- Stock count: `POST .../products/<id>/movements/` with `kind=adjustment`, `counted`, `reason`. The shortfall posts as a write-off, a surplus as a reduction of cost of goods sold (unit-tested: books stay balanced). Unknown movement kinds are now rejected.
- Screens: Settings (owner/admin only), Count button on products. Six bottom tabs fit at 320 px (checked with a control that proves the check can fail). The organisation dropdown is hidden when there is only one organisation.
- Tests: 34 backend unit tests; `check_responsive.py` and `check_flows.py` (16 flow checks) pass against a mocked API. The new endpoints have never run against Django.

## Password reset and rate limiting (latest)
- `POST /api/password-reset/` (always answers identically, so it cannot reveal which emails have accounts) and `POST /api/password-reset/confirm/` (Django's token generator: one-time, expires after one hour, signs out other sessions, new password checked against the password validators). The emailed link is `FRONTEND_URL/?reset=<uid>.<token>`; the web app has the Forgot password and Choose a new password screens. Needs email settings (`EMAIL_*`); production uses SMTP, sandbox defaults to printing emails to the service log.
- Sign-in, registration and both reset endpoints are rate limited (default 10 per minute per IP, `AUTH_RATE_LIMIT`). Limits are per gunicorn worker (in-memory cache), so the effective limit is roughly workers x rate; a shared cache would be stricter. `NUM_PROXIES=1` makes the limit use the real client address behind nginx.
- Bug caught: the sender address in `.env.example` contained `<` and `>`, which breaks `deploy.sh` when bash loads the file. Quoted, and CI now checks that the file loads in bash.
- Tests: static check clean (51 files), 34 unit tests, 20 flow checks and the responsive suite pass against a mocked API. The reset endpoints have never run against Django or a mail server.
- Still missing from sign-in: email verification, Google sign-in, invitations by email.

## Receipts and categories (latest)
- `GET /api/orgs/<id>/sales/<id>/` returns a sale with its line items, business details, customer and cashier name; `POST /sales/` now also returns the sale `id`. The web app shows a full receipt after a sale and from Money > Sales (Receipt button), with a Print button; a print stylesheet prints only the receipt (checked with print-media emulation). Line totals are unrounded quantity x price, so a fractional quantity could differ from the subtotal by a cent.
- Categories: `/categories/` (list, add, rename, archive; no delete), a Categories dialog on Products, a category on new products, and a Category column. Security fix: the product API previously accepted a category id belonging to another business; it now only accepts this organisation's categories (not testable without Django, covered by reading the code only).
- `/me` now includes each organisation's currency; the receipt shows it.
- Test tooling: `check_flows.py` (23 checks) and `check_responsive.py` now start by running `node --check` on the page's JavaScript, after a bad edit of mine left a syntax error that every browser test then failed on. All pass; static check clean on 51 files; 34 backend unit tests pass.

## Split payments (latest)
- `POST /sales/` accepts `payments: [{method, amount?}]` (cash, card, credit); one entry may omit its amount and takes the remainder. The rule (`resolve_payments` in `apps/sales/calc.py`) rejects unknown methods, non-positive or non-numeric amounts, two remainders, amounts that do not add up, and a first payment that already covers the total; same-method parts are merged. 6 new unit tests (40 in total), including a split sale whose journal entry leaves the right cash and receivable balances. The old `payment_method` field still works for single payments.
- Each payment is stored (`SalePayment`); the sale shows `split` when more than one method is used; the customer balance rises by the credit part only; a refund reverses only the credit part. Receipts list each part.
- Sell screen: Split payment checkbox (amount for the first method, remainder by a second method), customer picker appears whenever credit is involved. 5 new flow checks (28 in total) pass against a mocked API; the backend part has never run on Django.
- Not built: cash tendered and change, partial (item-level) refunds.

## Offline selling (latest, web app only)
- **What works:** the app caches the sign-in details and product list in IndexedDB. Cash and card sales made without a connection are saved on the device with a fixed `client_id`, the cached stock drops so the same item is not oversold offline, and a banner shows the state. When the connection returns (or every 30 seconds, or via Sync now) sales upload in order; the server answers a repeated `client_id` with the original sale instead of creating a second one, so a lost reply followed by a retry cannot duplicate a sale (the retry reuses the same id: browser-tested; the server-side half has never run on Django). A sale the server rejects (for example not enough stock) stays flagged under "need attention" until someone discards it; it is never retried automatically. A 401/403 keeps the queue and asks the user to sign in again.
- **Limits, deliberately:** credit sales need a connection (customer balances must not diverge); reports, accounting and every other screen need a connection; totals shown offline are estimates because the server applies current prices and tax on upload; sign-out clears the cached business data but keeps unsent sales (with a warning). The page itself must already be loaded: opening the app cold with no connection needs a service worker, which is not built (planned for the React port). Conflict handling is first-come-first-served stock validation on upload, not merging.
- Tests: 41 browser flow checks pass (offline save, credit refused offline, lost reply then retry with the same id, rejected sale flagged and not re-sent, discard, restart from cache offline, no overflow at 320 px with the banner) against a mocked API; responsive suite passes. A bug found by those tests: the offline banner did not appear until the next screen change; fixed.

## AI business assistant (latest)
- `POST /api/orgs/<id>/assistant/ {question}` (owner, admin, manager, accountant, stock controller). Read-only. The server gathers figures from the database and sends them with the question to the Anthropic Messages API; the reply is returned together with the exact figures used ("Figures used" in the dashboard card) so every number can be checked.
- **Permissions:** each section is only gathered if the member holds its permission (finance: `reports.view`; expenses: `expenses.view`; sales: `sales.view`; inventory: `products.view`; customer debts: `customers.view`; supplier balances: `suppliers.view`). The assistant has no tools and no write access. Names from the database are stripped of line breaks and length-capped, wrapped in `<business_data>`, and the system prompt tells the model they are untrusted data.
- **Failure behaviour:** with no `ANTHROPIC_API_KEY` the endpoint answers 503 "not set up yet"; any network or API failure gives a generic 503 message; the rest of SmartStock is unaffected. Rate limit 20 questions per minute per user (`ASSISTANT_RATE_LIMIT`). Questions are written to the audit log (the text is not stored). Model is `ANTHROPIC_MODEL` (default `claude-sonnet-5-5`).
- **Tested:** 7 unit tests of the context builder and API client using a fake network layer (request shape, key only in a header, not-configured makes no call, HTTP/timeout/empty/malformed replies map to safe codes, newline injection cannot forge a heading); 5 browser flow checks (answer and figures shown, answer rendered as text not HTML, not-configured message with the dashboard intact, no card for cashiers). 
- **Not tested:** a real call to the Anthropic API (no key or network here), the database queries in `assistant/data.py`, and answer quality. Periods are UTC calendar months, "this month" is partial, and there is no conversation memory (each question stands alone). It cannot answer anything outside the six data sections.

## Email verification and invitations (latest)
- **Tokens** (`apps/common/tokens.py`): signed with HMAC-SHA256 using `SECRET_KEY`, bound to a purpose (verify / invite), expiring, compared in constant time. Standard library only. 8 unit tests cover round trip, expiry, future timestamps, wrong purpose or secret, tampering and forged bodies, URL safety. Reset links still use Django's own token generator. (Django's `django.core.signing` would also have been a fine choice; I used stdlib so the logic could be tested without Django.)
- **Verification:** registration emails a link (`FRONTEND_URL/?verify=<token>`, valid 3 days, tied to the address it was sent to). `POST /api/verify-email/` marks the account verified; `POST /api/verify-email/resend/` (5 per hour). `/me` returns `email_verified`; unverified users see a banner with Resend. It is a reminder, not a block: nothing is locked until verified. Accepting an invitation also verifies the address (the link reached that inbox).
- **Invitations:** owner and admin invite by email and role (`/orgs/<id>/invitations/`, revoke at `.../<id>/revoke/`). Only the owner can invite an administrator; nobody can invite an owner. The link (`?invite=<token>`, 7 days) is single-use because the database row, not the token alone, decides: revoked, used or expired invitations are refused. `POST /api/invitations/accept/` requires a signed-in account whose email matches the invited address, refuses if the person is already a member (so an owner's role can never be overwritten), and records who accepted. If the person is signed out, the web app keeps the token for this browser session and accepts it right after sign-in or registration.
- **Tests:** 55 backend unit tests (static check clean on 59 files); 56 browser flow checks including banner and resend, accept when signed in, signed-out invite then automatic accept after login, verify link, creating and revoking invites, and the Team screen at 320 px with a very long email. Never run against Django or a real mail server; emails need the `EMAIL_*` settings.
- **Not built:** blocking unverified users from sensitive actions, changing a login email, Google sign-in.

## Financial statements (latest)
- `GET /api/orgs/<id>/reports/statements/?from=YYYY-MM-DD&to=YYYY-MM-DD` (needs `reports.view`; both days included, UTC; up to 10 years) returns profit and loss for the range, the balance sheet as at the end date, and a cash flow statement (opening cash and bank, movements grouped by kind, net change, closing). The Money > Reports tab shows all three with quick ranges (this month, last month, this year).
- **Cash flow** (`ledger.cash_flow`, direct method): cash = the cash and bank accounts; every movement is reported as operating because owner capital and loans are not recorded yet. 3 new unit tests (58 in total), including one that proves the closing cash always equals the trial-balance cash and bank balances, and that a refund cancels its sale.
- Browser: 4 new flow checks (60 in total) and the responsive suite (now including Reports) pass against a mocked API. The endpoint and its database queries have never run against Django.
- Still missing in accounting: manual journal entries, chart-of-accounts editing, financial periods and period locking, bank reconciliation, owner capital/loans, PDF export of statements.

## Permission editor and activity log (latest)
- **Rules** (`apps/organisations/rules.py`): one function, `has_permission(role, extra, perm)`, now decides every permission check (the model delegates to it). `PERMISSION_GROUPS` lists the 31 permissions an admin may grant to one person on top of their role. Team, settings, invitations, audit and ownership powers (`members.*`, `settings.*`, `audit.view`) are deliberately not grantable, so nobody can be handed admin-level power one tick at a time; wildcard and unknown strings are rejected. Admins cannot change another admin's permissions; only the owner can; nobody can change the owner's.
- **Endpoints:** `GET /orgs/<id>/permissions/` (catalog plus what each role already includes), `PATCH /orgs/<id>/members/<id>/` accepts `extra_perms` (stored; written to the audit log with before and after, which is the permission change history), `GET /orgs/<id>/audit/` (latest 100 events, owner and admin only), members list now returns `extra_perms`.
- **Screens:** Team > Permissions opens a grouped checklist (role-granted items ticked and locked, the rest tickable); an Activity log lists readable events ("Changed a member's permissions · added sales.refund, by amina"). Members who cannot edit (managers) see the list without edit controls.
- **Tests:** 68 backend unit tests (5 new for permissions); 73 browser flow checks pass, plus the responsive suite; permission dialog checked at 320 px. Never run on Django.
- **Still missing for roles:** a screen listing the role history per person, custom named roles, branch-level permissions.

## Permission-driven screens, discount, edit product, stock history (latest)
- **`/me` now returns each organisation's effective permissions** (`effective_perms`: role plus extra grants, one function shared with the server-side check). The web app uses `can("...")` so controls match what the person may actually do: Refund, discount, credit sales, CSV export, Reports and Journals tabs, the assistant card, categories, edit and stock history. Server checks are unchanged and remain the real enforcement; this only avoids showing buttons that would be refused. Team and settings screens still follow the role.
- **Discount:** Sell screen field (only with `sales.discount`) with live total; sent as `discount_pct`; the server still recalculates and enforces the permission.
- **Edit product:** name, SKU, barcode, unit, price, minimum level, category (quantity can only change through stock movements). Duplicate SKUs are refused by the server.
- **Stock history:** `GET /orgs/<id>/stock-movements/` (needs the new grantable `stock.view`; `?product=` filters; latest 200). A dialog shows product, type, signed quantity, balance before and after, who, when, reference and reason, for one product or for all.
- **Tests:** 69 backend unit tests; 84 browser flow checks (discount live total and request, refund gating, edit request, history content and URLs, cashier with and without an extra permission) and the responsive suite pass against a mocked API. History dialog checked on a phone. None of the new endpoints has run on Django.

## PDF export and Google sign-in (latest, final features)
- **PDF export:** `GET /orgs/<id>/export/pdf/<kind>/` where kind is `statements` (needs `?from=&to=`), `products`, `sales`, `expenses`, `customers`, `suppliers` or `transactions`. Needs `reports.export`, is written to the audit log, caps tables at 2000 rows. The PDF writer (`apps/common/pdf.py`) uses only the standard library and the built-in Helvetica fonts: A4, tables with wrapping, page breaks, "Page n of m". 6 unit tests (xref offsets valid, text escaping cannot break the file, long tables paginate with correct footers, odd values). The generated files were also validated with `qpdf --check` and read back with `pdftotext`, including a multi-page report and a statements PDF built from real ledger arithmetic. The endpoint itself has not run on Django.
- **Google sign-in:** `POST /api/auth/google/` verifies the Google ID token with Google's own library (`google-auth`: signature, expiry, audience), then `check_claims` also requires the right issuer and a Google-verified email. An existing account with the same email is signed in, never duplicated; if that account's own email was never verified, its password is cleared when linking (protection against someone pre-registering the address). A brand-new person is first asked for a business name (nothing is created until they give it), then gets an organisation as owner, like email registration. `GET /api/config/` publishes the (public) client id and the CSRF cookie name. 6 unit tests for the claim and linking rules; the web flow (button, new user, existing user, error, not configured) is covered by browser checks using a stand-in for Google's script. **Never tested against real Google.**
- **Bug fixed on the way:** the app always read a cookie named `csrftoken`, but sandbox uses `sandbox_csrftoken`, which would have made every signed-in action fail with 403 there. The app now reads the name from `/api/config/` (browser-tested).
- Final counts: 81 backend unit tests; static check clean on 63 files; 95 browser flow checks and the responsive suite pass against a mocked API.
