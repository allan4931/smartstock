# Run: serve this folder (python -m http.server 8765), then python check_flows.py. Mocked API; checks main user flows.
import re, subprocess, sys, tempfile
_js = re.findall(r"<script>(.*?)</script>", open("app.html", encoding="utf-8").read(), re.S)[-1]
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as _f:
    _f.write(_js)
_r = subprocess.run(["node", "--check", _f.name], capture_output=True, text=True)
if _r.returncode:
    print("JavaScript syntax error in app.html:\n" + _r.stderr[:500]); sys.exit(1)
import json, sys
from playwright.sync_api import sync_playwright
P = [{"id": 1, "name": "Widget", "sku": "W", "barcode": "", "unit": "unit", "selling_price": "10.00", "avg_cost": "6.00", "quantity": "0", "min_level": "1", "archived": False},
     {"id": 2, "name": "Gadget", "sku": "G", "barcode": "", "unit": "unit", "selling_price": "10.00", "avg_cost": "6.00", "quantity": "2", "min_level": "5", "archived": False}]
calls, fails, gets = [], [], []
PERMS = {"cashier": ["sales.view", "sales.create", "products.view"], "cashier+refund": ["sales.view", "sales.create", "products.view", "sales.refund"],
         "manager": ["sales.view", "sales.create", "sales.discount", "sales.credit", "sales.refund", "products.view", "products.edit", "stock.view", "stock.create", "categories.create", "reports.view"]}
net = {"mode": "ok", "verified": True}
CFG = {"google_client_id": "", "csrf_cookie_name": "csrftoken"}
seen = {"csrf": None}  # ok | down (no network) | lose (server gets the sale, reply is lost) | reject (server answers 400)
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + (" " + str(extra) if not ok else "")); ok or fails.append(name)
def mk(role):
    def h(r):
        u, m = r.request.url, r.request.method
        if net["mode"] == "down": return r.abort("internetdisconnected")
        if m == "GET": gets.append(u.split("/api/")[1])
        else: seen["csrf"] = r.request.headers.get("x-csrftoken")
        if "/export/pdf/" in u: return r.fulfill(status=200, content_type="application/pdf", body=b"%PDF-1.4\n%%EOF\n")
        if u.endswith("/api/config/"): return r.fulfill(status=200, content_type="application/json", body=json.dumps(CFG))
        if m != "GET": calls.append((m, u.split("/api/")[1], r.request.post_data))
        if net["mode"] == "lose" and m == "POST" and u.endswith("/sales/"): return r.abort("internetdisconnected")
        if net["mode"] == "reject" and m == "POST" and u.endswith("/sales/"): return r.fulfill(status=400, content_type="application/json", body=json.dumps({"detail": "Not enough stock for Gadget."}))
        if "/export/sales/" in u: return r.fulfill(status=200, content_type="text/csv", body="\ufeffReceipt,Total\r\nS1,10.00\r\n")
        if u.endswith("/api/me/"): b = {"email": "a", "email_verified": net["verified"], "organisations": [{"id": 1, "name": "O", "role": role.split("+")[0], "tax_rate": "0", "perms": PERMS.get(role, [])}]}
        elif u.endswith("/customers/") and m == "GET": b = [{"id": 9, "name": "Ann", "phone": "", "email": "", "balance": "75.00"}]
        elif u.endswith("/suppliers/") and m == "GET": b = [{"id": 4, "name": "Acme", "phone": "", "email": "", "balance": "0.00"}]
        elif u.endswith("/assistant/") and m == "POST":
            if "unset" in (r.request.post_data or ""): return r.fulfill(status=503, content_type="application/json", body=json.dumps({"detail": "The assistant is not set up yet. Everything else in SmartStock works as normal."}))
            return r.fulfill(status=200, content_type="application/json", body=json.dumps({"answer": "Profit is 5.00.\n<b>not bold</b>", "data_used": "As of 2026-12-06.\n## Profit and loss\n- net profit 5.00"}))
        elif u.endswith("/invitations/") and m == "GET": b = [{"id": 3, "email": "pending@x.com", "role": "cashier", "created_at": "2026-12-05T10:00:00Z"}]
        elif u.endswith("/invitations/") and m == "POST": b = {"id": 4}
        elif u.endswith("/invitations/accept/"): b = {"organisation_id": 1, "organisation": "O"}
        elif u.endswith("/verify-email/resend/"): b = {"detail": "Verification email sent."}
        elif u.endswith("/journals/accounts/"): b = [{"account": "1000", "name": "Cash"}, {"account": "3000", "name": "Owner's capital"}]
        elif u.endswith("/journals/") and m == "GET": b = [{"id": 1, "kind": "sale", "reference": "S1", "memo": "", "created_at": "2026-12-05T10:00:00Z", "lines": [{"account": "1000", "name": "Cash", "debit": "10.00", "credit": "0"}, {"account": "4000", "name": "Sales revenue", "debit": "0", "credit": "10.00"}]}]
        elif "/reports/trial_balance/" in u: b = {"rows": [{"account": "1000", "name": "Cash", "debit": "10.00", "credit": "0"}, {"account": "4000", "name": "Sales revenue", "debit": "0", "credit": "10.00"}], "debit": "10.00", "credit": "10.00"}
        elif "/reports/statements/" in u: b = {"from": u.split("from=")[1].split("&")[0], "to": u.split("to=")[1], "profit_and_loss": {"revenue": "100.00", "cogs": "60.00", "gross_profit": "40.00", "expenses": "15.00", "net_profit": "25.00"}, "balance_sheet": {"assets": "165.00", "liabilities": "10.00", "equity": "155.00"}, "cash_flow": {"opening": "50.00", "by_kind": {"sale": "100.00", "expense": "-15.00"}, "net_change": "85.00", "closing": "135.00"}}
        elif u.endswith("/settings/") and m == "GET": b = {"name": "O", "business_type": "", "email": "", "phone": "", "country": "", "address": "", "currency": "USD", "timezone": "UTC", "tax_rate": "0.00"}
        elif u.endswith("/join-requests/") and m == "GET": b = [{"id": 7, "email": "new@x.com", "created_at": "2026-12-05T10:00:00Z"}]
        elif u.endswith("/audit/"):
            if role != "owner": return r.fulfill(status=403, content_type="application/json", body='{"detail": "You do not have permission."}')
            b = [{"id": 1, "action": "member.permissions", "actor": "o@x.com", "detail": {"before": {"extra_perms": []}, "after": {"extra_perms": ["sales.refund"]}}, "created_at": "2026-12-05T10:00:00Z"}, {"id": 2, "action": "export.sales", "actor": "o@x.com", "detail": {}, "created_at": "2026-12-05T09:00:00Z"}]
        elif u.endswith("/permissions/"): b = {"groups": [{"label": "Sales", "perms": [{"key": "sales.view", "label": "View sales and receipts"}, {"key": "sales.refund", "label": "Refund sales"}]}], "roles": {"cashier": ["sales.view"]}}
        elif u.endswith("/members/") and m == "GET": b = [{"id": 1, "email": "o@x.com", "role": "owner", "status": "active", "extra_perms": [], "you": True}, {"id": 2, "email": "c@x.com", "role": "cashier", "status": "active", "extra_perms": [], "you": False}]
        elif u.endswith("/sales/5/") and m == "GET": b = {"id": 5, "number": "S1", "created_at": "2026-12-05T10:00:00Z", "status": "completed", "payment_method": "credit", "subtotal": "10.00", "discount": "0.00", "tax": "0.00", "total": "10.00", "customer": "Ann", "served_by": "cashier1", "business": {"name": "Downtown Store", "address": "12 Long Street", "phone": "", "currency": "USD"}, "items": [{"name": "Gadget", "quantity": "1", "unit_price": "10.00", "line_total": "10.00"}]}
        elif u.endswith("/categories/") and m == "GET": b = [{"id": 3, "name": "Drinks", "archived": False}]
        elif u.endswith("/sales/") and m == "GET": b = [{"id": 8, "number": "S8", "total": "10.00", "payment_method": "cash", "status": "completed", "created_at": "2026-12-05T10:00:00Z"}]
        elif "/stock-movements/" in u and m == "GET": b = [{"id": 1, "created_at": "2026-12-05T10:00:00Z", "product": "Gadget", "product_id": 2, "kind": "receipt", "quantity": "10.000", "previous_balance": "2.000", "new_balance": "12.000", "reference": "PO-1", "reason": "", "user": "amina"}]
        elif u.endswith("/sales/") and m == "POST": b = {"id": 5, "number": "S1", "subtotal": "10.00", "discount": "0.00", "tax": "0.00", "total": "10.00"}
        elif "/products/" in u and m == "GET": b = P
        elif m == "GET": b = []
        else: b = {}
        r.fulfill(status=200, content_type="application/json", body=json.dumps(b))
    return h
def page(b, role="owner", w=375, qs=""):
    pg = b.new_page(viewport={"width": w, "height": 700}, accept_downloads=True); pg.route("**/api/**", mk(role))
    pg.goto("http://localhost:8765/app.html" + qs); pg.wait_for_timeout(500); return pg
def go(pg, view, tab=None):
    pg.evaluate("navigateView(%r,%s)" % (view, json.dumps(tab) if tab else "null")); pg.wait_for_timeout(250)
with sync_playwright() as p:
    b = p.chromium.launch()
    landing = b.new_page(viewport={"width": 1440, "height": 900})
    landing.goto("http://localhost:8765/landing-v2.html")
    messages = ["Run your business smarter, with clear numbers and the tools you need to make confident decisions.", "Every sale recorded. Every item counted, with a reliable history of what happened and when.", "Know exactly what is on your shelves, where it is, and when it needs replenishing.", "See your real profit, not just your sales, with costs and expenses included.", "Low stock? Get an early heads-up from SmartStock, so you can restock before you run out.", "No internet? Keep selling. Your sales are saved and sync automatically when you reconnect.", "Stock, sales, customers and accounts together in one clear, connected workspace.", "Give every team member exactly the access they need, while keeping sensitive actions protected.", "Ask your business a question and get a clear answer grounded in your own numbers.", "Manage your stock, track every transaction, understand your finances and grow with confidence."]
    check("landing page shows the longer messages with orange lightning and a slow ticker", landing.locator(".hero-marquee-copy").first.locator("span").all_text_contents() == messages and landing.locator(".hero-marquee-copy").first.locator("svg").count() == len(messages) and landing.locator(".hero-marquee-track").evaluate("(e)=>getComputedStyle(e).animationDuration") == "180s")
    landing.set_viewport_size({"width": 320, "height": 700})
    check("landing-page ticker stays inside a 320px viewport", landing.locator(".hero-marquee-viewport").evaluate("(e)=>e.getBoundingClientRect().left>=0&&e.getBoundingClientRect().right<=innerWidth"))
    landing.emulate_media(reduced_motion="reduce")
    check("landing-page ticker respects reduced-motion preferences", landing.locator(".hero-marquee-track").evaluate("(e)=>getComputedStyle(e).animationName") == "none" and landing.locator(".hero-marquee-copy[aria-hidden=true]").evaluate("(e)=>getComputedStyle(e).display") == "none")
    landing.close()
    url_page = page(b)
    resolved_urls = url_page.evaluate("(()=>{var old=API_BASE_URL;API_BASE_URL='https://api.example.test';var urls=[apiUrl('config/'),apiUrl('me/'),apiUrl('/api/config/')];API_BASE_URL=old;return urls})()")
    check("API helper resolves relative and API-prefixed paths against the configured origin", resolved_urls == ["https://api.example.test/api/config/", "https://api.example.test/api/me/", "https://api.example.test/api/config/"], resolved_urls)
    url_page.close()
    null_page = b.new_page(viewport={"width": 375, "height": 700})
    def null_api(r):
        if r.request.url.endswith(("/api/config/", "/api/me/")):
            return r.fulfill(status=200, content_type="application/json", body="null")
        return r.fulfill(status=200, content_type="application/json", body="{}")
    null_page.route("**/api/**", null_api)
    null_page.goto("http://localhost:8765/app.html")
    null_page.locator(".boot-skeleton").wait_for(state="detached", timeout=2000)
    check("null startup responses clear the skeleton and show a useful API error", "invalid response" in null_page.locator("#app").inner_text().lower() and null_page.locator(".boot-skeleton").count() == 0)
    null_page.close()
    desk = page(b, w=1440)
    check("bottom-left account menu shows account and business", desk.locator(".account-toggle").get_attribute("aria-label") == "Account menu for a" and desk.locator(".account-copy").inner_text().endswith("O · Owner"))
    desk.click("#account-toggle")
    check("account menu provides Settings, Help, Upgrade plan and Sign out", desk.locator("#account-menu").is_visible() and all(label in desk.locator("#account-menu").inner_text() for label in ("Settings", "Help", "Upgrade plan", "Sign out")))
    desk.click("[data-account-settings]")
    desk.locator("#st_name").wait_for()
    check("Settings opens as a routed window with internal sections", desk.locator("#settingsDialog").is_visible() and desk.locator(".settings-tab").all_text_contents() == ["Business profile", "Appearance", "Notifications"] and desk.evaluate("location.pathname") == "/settings/profile")
    desk.click("[data-settings-tab='appearance']"); desk.click("[data-settings-theme='dark']")
    check("appearance preference applies the selected theme", desk.locator("html").get_attribute("data-theme") == "dark")
    check("dark theme keeps the sidebar dark", desk.locator(".shell > aside").evaluate("(e)=>getComputedStyle(e).backgroundColor") == "rgb(23, 23, 23)" and desk.locator(".shell > aside").evaluate("(e)=>getComputedStyle(e).color") == "rgb(212, 212, 216)")
    desk.click("[data-settings-theme='light']")
    check("light theme updates sidebar, navigation and account menu colors", desk.locator(".shell > aside").evaluate("(e)=>getComputedStyle(e).backgroundColor") == "rgb(241, 245, 249)" and desk.locator(".shell > aside").evaluate("(e)=>getComputedStyle(e).color") == "rgb(51, 65, 85)" and desk.locator(".side-nav .nv[aria-current=page]").evaluate("(e)=>getComputedStyle(e).backgroundColor") == "rgb(226, 232, 240)" and desk.locator(".org-switch").evaluate("(e)=>getComputedStyle(e).backgroundColor") == "rgb(255, 255, 255)" and desk.locator(".account-menu").evaluate("(e)=>getComputedStyle(e).backgroundColor") == "rgb(255, 255, 255)")
    desk.click("[data-settings-theme='dark']")
    desk.click("[data-settings-tab='notifications']"); desk.uncheck("[data-settings-pref='debts']")
    check("notification preference is saved locally", desk.evaluate("JSON.parse(localStorage.getItem('ss-notif')).debts === false"))
    desk.click("[data-settings-close]")
    check("closing Settings returns to the underlying route", desk.evaluate("location.pathname") == "/dashboard")
    desk.click("[data-sidebar-toggle]")
    check("sidebar collapses to icon-only mode and can expand", desk.locator(".shell").evaluate("(e)=>e.classList.contains('is-collapsed')") and desk.locator("[data-sidebar-toggle]").get_attribute("aria-label") == "Expand sidebar" and desk.locator(".shell").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.startsWith('76px')"))
    desk.click("[data-sidebar-toggle]")
    go(desk, "settings")
    desk.locator("#st_name").wait_for()
    check("Settings contains business profile fields", all(desk.locator("#st_" + field).count() == 1 for field in ("name", "business_type", "email", "phone", "country", "currency", "timezone", "tax_rate", "address")))
    desk.close()
    routes = page(b, w=1440)
    check("dashboard has a canonical path route", routes.evaluate("location.pathname") == "/dashboard" and routes.evaluate("location.hash") == "")
    routes.click('.nv[data-v="products"]')
    check("sidebar navigation updates the route", routes.evaluate("location.pathname") == "/products" and routes.locator("#pg h1").inner_text() == "Products")
    routes.go_back(); routes.wait_for_timeout(250)
    check("browser Back restores the previous screen", routes.evaluate("location.pathname") == "/dashboard" and routes.locator("#pg h1").inner_text() == "Dashboard")
    routes.go_forward(); routes.wait_for_timeout(250)
    check("browser Forward restores the next screen", routes.evaluate("location.pathname") == "/products" and routes.locator("#pg h1").inner_text() == "Products")
    routes.click("#account-toggle"); routes.click("[data-account-upgrade]")
    check("Upgrade plan opens a standalone pricing page", routes.evaluate("location.pathname") == "/plans" and routes.locator(".plans-main h1").inner_text() == "Plans that grow with you" and routes.locator(".shell").count() == 0 and routes.locator(".plan-card button").first.is_disabled())
    check("plan page puts the proposed-pricing note below the cards and uses orange checks", routes.locator(".plan-note").inner_text() == "Choose the SmartStock plan that fits your business. These are proposed launch prices; billing and plan changes are not connected yet." and routes.evaluate("getComputedStyle(document.querySelector('.plan-card li'),'::before').borderLeftColor==='rgb(249, 115, 22)'"))
    routes.click("#plan-annual")
    check("annual plan pricing shows the yearly total", "$50 billed yearly" in routes.locator(".plan-card").first.inner_text())
    routes.click("#plans-back"); routes.wait_for_timeout(250)
    check("top-left back icon restores the previous app page", routes.evaluate("location.pathname") == "/products" and routes.locator("#pg h1").inner_text() == "Products")
    routes.click("#account-toggle"); routes.click("[data-account-upgrade]")
    routes.go_back(); routes.wait_for_timeout(250)
    check("Back from plans restores the previous app page", routes.evaluate("location.pathname") == "/products" and routes.locator("#pg h1").inner_text() == "Products")
    routes.click("#account-toggle"); routes.click("[data-account-help]")
    check("Help opens as a bottom-right routed assistant", routes.evaluate("location.pathname") == "/help" and routes.locator("#helpWidget .help-panel").is_visible())
    routes.fill("#help-input", "Which products need restocking?")
    routes.click("#help-send"); routes.get_by_text("Profit is 5.00.", exact=False).wait_for()
    check("Help uses the existing assistant and renders answers as text", routes.locator("#help-messages").inner_text().find("Figures used") > -1 and routes.locator("#help-messages b").count() == 0)
    routes.fill("#help-input", "unset")
    routes.click("#help-send")
    routes.get_by_text("The assistant is not set up yet.", exact=False).wait_for()
    check("Help surfaces assistant service-unavailable errors", "The assistant is not set up yet." in routes.locator("#help-messages").inner_text())
    routes.go_back(); routes.wait_for_timeout(250)
    check("browser Back closes Help and restores the underlying route", routes.evaluate("location.pathname") == "/products" and routes.locator("#helpWidget").is_hidden())
    routes.close()
    restricted = page(b, role="cashier", w=1440)
    restricted.click("#account-toggle"); restricted.click("[data-account-help]")
    check("Help explains when assistant permission is unavailable", restricted.locator("#help-input").count() == 0 and "not enabled for your account" in restricted.locator("#helpWidget").inner_text())
    restricted.close()
    mobile = page(b, w=320)
    mobile.click("#mobile-more-toggle")
    check("mobile More menu exposes Help and Upgrade plan", not mobile.locator("#mobile-more-menu").is_hidden() and all(label in mobile.locator("#mobile-more-menu").inner_text() for label in ("Help", "Upgrade plan")))
    mobile.click("[data-mobile-help]")
    bounds = mobile.locator("#helpWidget .help-panel").bounding_box()
    check("mobile Help panel fits a 320px viewport", bounds is not None and bounds["x"] >= 0 and bounds["x"] + bounds["width"] <= 320)
    mobile.click("#help-close")
    mobile.click("#mobile-more-toggle"); mobile.click("[data-mobile-upgrade]")
    check("mobile Upgrade plan route has no horizontal overflow", mobile.evaluate("location.pathname") == "/plans" and mobile.evaluate("document.documentElement.scrollWidth <= 320"))
    mobile.close()
    deep = page(b, w=1440)
    deep.evaluate("history.replaceState(history.state,'','/money/customers');applyAppRoute();shell()")
    check("Money sub-tabs are directly addressable", deep.evaluate("location.pathname") == "/money/customers" and deep.locator('[data-tb="customers"]').get_attribute("aria-pressed") == "true")
    deep.close()
    pg = page(b); go(pg, "products")
    pg.click("[data-rcv='1']"); pg.fill("#m1", "10"); pg.fill("#m2", "4"); pg.select_option("#m4", "credit"); pg.click("#df button.p"); pg.wait_for_timeout(300)
    check("receive stock on credit sends supplier", any("movements" in c[1] and '"payment":"credit"' in c[2] and '"supplier":4' in c[2] for c in calls), calls[-1:])
    go(pg, "money", "expenses"); pg.click("#ne"); pg.fill("#x1", "Rent"); pg.fill("#x3", "99.5"); pg.click("#df button.p"); pg.wait_for_timeout(300)
    check("add expense", any(c[1].endswith("/expenses/") and '"amount":"99.5"' in c[2] for c in calls))
    go(pg, "money", "customers"); pg.click("[data-py='9']"); pg.fill("#y1", "20"); pg.click("#df button.p"); pg.wait_for_timeout(300)
    check("customer payment", any("customers/9/payment/" in c[1] for c in calls))
    go(pg, "products"); pg.click("[data-ct='2']"); pg.fill("#k1", "7"); pg.click("#df button.p"); pg.wait_for_timeout(300)
    check("stock count sends adjustment", any("products/2/movements/" in c[1] and '"kind":"adjustment"' in c[2] and '"counted":"7"' in c[2] for c in calls))
    go(pg, "products"); pg.click("#mc2"); pg.fill("#cn", "Snacks"); pg.click("#cf button.p"); pg.wait_for_timeout(300)
    check("add category", any(c[1].endswith("/categories/") and '"name":"Snacks"' in c[2] for c in calls))
    pg.evaluate("document.querySelector('#dg').close()"); pg.click("#np"); pg.fill("#f1", "Cola"); pg.fill("#f2", "C1"); pg.fill("#f3", "2"); pg.select_option("#f5", "3"); pg.click("#df button.p"); pg.wait_for_timeout(300)
    check("new product carries its category", any(c[1].endswith("/products/") and '"category":3' in c[2] for c in calls))
    go(pg, "settings"); pg.fill("#st_tax_rate", "12.5"); pg.click("#sfm button.p"); pg.wait_for_timeout(400)
    check("settings save sends tax rate and confirms", any(c[0] == "PATCH" and c[1].endswith("/settings/") and '"tax_rate":"12.5"' in c[2] for c in calls) and "Saved" in pg.inner_text("#sok"))
    go(pg, "pos"); pg.click("[data-add='2']"); pg.select_option("#pm", "credit"); pg.click("#cs"); pg.wait_for_timeout(300)
    check("credit sale sends customer", any(c[1].endswith("/sales/") and '"customer":9' in c[2] and '"payments":[{"method":"credit"}]' in c[2] for c in calls))
    check("receipt shows business, items and totals, and cart is cleared", pg.evaluate("document.querySelector('#dg').open&&Object.keys(S.cart).length==0") and all(t in pg.inner_text("#dg") for t in ("Downtown Store", "Gadget", "Customer: Ann", "USD 10.00", "Print")), pg.inner_text("#dg")[:120])
    pg.emulate_media(media="print")
    check("print view shows only the receipt", pg.evaluate("getComputedStyle(document.querySelector('#dg .rcpt')).visibility")=="visible" and pg.evaluate("getComputedStyle(document.querySelector('.shell')).visibility")=="hidden" and pg.evaluate("getComputedStyle(document.querySelector('#dg .noprint')).display")=="none")
    pg.emulate_media(media="screen")
    pg.evaluate("document.querySelector('#dg').close()"); go(pg, "pos"); pg.click("[data-add='2']"); pg.check("#sp")
    pg.click("#cs"); pg.wait_for_timeout(200)
    check("split payment asks for the first amount", "Enter the amount" in pg.inner_text("#pe"))
    pg.fill("#pa", "4"); pg.select_option("#pm2", "card"); n = len(calls); pg.click("#cs"); pg.wait_for_timeout(300)
    last = [c for c in calls[n:] if c[1].endswith("/sales/")]
    check("cash + card split sends both parts, no customer", bool(last) and '"payments":[{"method":"cash","amount":"4"},{"method":"card"}]' in last[0][2] and '"customer"' not in last[0][2], last)
    pg.evaluate("document.querySelector('#dg').close()"); go(pg, "pos"); pg.click("[data-add='2']"); pg.check("#sp")
    check("customer picker appears when the remainder is on credit", pg.evaluate("getComputedStyle(document.querySelector('#cw')).display") == "none")
    pg.select_option("#pm2", "credit"); check("picker now visible", pg.evaluate("getComputedStyle(document.querySelector('#cw')).display") == "block")
    pg.fill("#pa", "4"); n = len(calls); pg.click("#cs"); pg.wait_for_timeout(300)
    last = [c for c in calls[n:] if c[1].endswith("/sales/")]
    check("cash + credit split sends the customer", bool(last) and '"customer":9' in last[0][2] and '{"method":"credit"}' in last[0][2], last)
    pg.evaluate("document.querySelector('#dg').close()"); go(pg, "team")
    pg.select_option("#rr7", "manager"); pg.click("[data-ap='7']"); pg.wait_for_timeout(250)
    check("approve join request with role", any("join-requests/7/approve/" in c[1] and "manager" in c[2] for c in calls))
    pg.select_option("[data-ro='2']", "stock_controller"); pg.wait_for_timeout(250); pg.click("[data-st='2']"); pg.wait_for_timeout(250)
    check("change role and suspend", any(c[0] == "PATCH" and "stock_controller" in c[2] for c in calls) and any(c[0] == "PATCH" and "suspended" in c[2] for c in calls))
    check("activity log is readable, with who and what changed", all(t in pg.inner_text("#al") for t in ("Changed a member's permissions", "added sales.refund", "by o", "Exported sales as CSV")), pg.inner_text("#al")[:150])
    pg.click("[data-pm='2']"); pg.wait_for_timeout(300)
    check("role permissions are ticked and locked", pg.is_checked("[data-pk='sales.view']") and pg.is_disabled("[data-pk='sales.view']") and not pg.is_checked("[data-pk='sales.refund']") and not pg.is_disabled("[data-pk='sales.refund']"))
    pg.check("[data-pk='sales.refund']"); pg.click("#ps"); pg.wait_for_timeout(300)
    check("saving sends only the extra permissions", any(c[0] == "PATCH" and c[1].endswith("/members/2/") and c[2] == '{"extra_perms":["sales.refund"]}' for c in calls), [c for c in calls if c[0] == "PATCH"][-1:])
    check("team shows the pending invitation", "pending@x.com" in pg.inner_text("#iv"))
    pg.fill("#ive", "new@x.com"); pg.select_option("#ivr", "manager"); pg.click("#ivf button.p"); pg.wait_for_timeout(300)
    check("invite sends email and role", any(c[1].endswith("/invitations/") and '"email":"new@x.com"' in c[2] and '"role":"manager"' in c[2] for c in calls))
    pg.click("[data-rv='3']"); pg.wait_for_timeout(300)
    check("revoke an invitation", any("invitations/3/revoke/" in c[1] for c in calls))
    go(pg, "dash")
    pg.click("#bl"); texts = pg.evaluate("[...document.querySelectorAll('[data-go]')].map(e=>e.textContent)")
    check("bell lists real alerts", len(texts) == 3, texts)
    pg.click("[data-pf='stock']"); check("muting stock alerts removes them", pg.evaluate("document.querySelectorAll('[data-go]').length") == 1)
    pg.click("#nx"); go(pg, "money", "sales")
    with pg.expect_download() as d: pg.click("[data-ex='sales']")
    check("owner can download CSV", d.value.suggested_filename == "smartstock-sales.csv")
    pg.close()
    # password reset (signed-out)
    anon = b.new_page(viewport={"width": 375, "height": 700}); rc = []
    def ah(r):
        u = r.request.url
        if r.request.method != "GET": rc.append((u.split("/api/")[1], r.request.post_data))
        if u.endswith("/api/me/"): return r.fulfill(status=401, content_type="application/json", body="{}")
        if u.endswith("/api/login/"): return r.fulfill(status=401, content_type="application/json", body=json.dumps({"detail": "Invalid email or password."}))
        if u.endswith("/password-reset/confirm/"):
            bad = '"password":"short"' in (r.request.post_data or "")
            return r.fulfill(status=400 if bad else 200, content_type="application/json", body=json.dumps({"detail": "This password is too short." if bad else "Password updated."}))
        r.fulfill(status=200, content_type="application/json", body=json.dumps({"detail": "If that email has an account, a reset link has been sent."}))
    anon.route("**/api/**", ah); anon.goto("http://localhost:8765/app.html"); anon.wait_for_timeout(400)
    anon.evaluate("(()=>{var realApi=api;api=async function(path,o){if(path==='/api/login/')await new Promise(function(resolve){setTimeout(resolve,600)});return realApi(path,o)}})()")
    anon.fill("#em", "me@x.com"); anon.fill("#pw", "incorrect")
    anon.click("#ab"); anon.locator("#ab .dots").wait_for()
    check("sign-in shows animated horizontal dots while pending", anon.locator("#ab").is_disabled() and anon.locator("#ab .dots i").count() == 3 and anon.locator("#ab").get_attribute("aria-busy") == "true")
    anon.get_by_text("Invalid email or password.", exact=False).wait_for()
    check("failed sign-in restores the button and explains the error", anon.locator("#ab").inner_text() == "Sign in" and not anon.locator("#ab").is_disabled() and "Invalid email or password." in anon.inner_text("#ae"))
    reg = b.new_page(viewport={"width": 1440, "height": 900}); reg.route("**/api/**", ah); reg.goto("http://localhost:8765/app.html"); reg.wait_for_timeout(400)
    check("auth screen has a back arrow to the landing page", reg.locator(".auth-back").get_attribute("href") == "/" and "Back to landing page" in reg.locator(".auth-back").get_attribute("aria-label"))
    check("Google sign-in sits below the account switch as a matching white button", reg.evaluate("(()=>{var button=document.querySelector('#gsi button'),submit=document.querySelector('#ab'),g=button.getBoundingClientRect(),b=submit.getBoundingClientRect(),toggle=document.querySelector('.auth-switch'),social=document.querySelector('#gsi');return !!button&&document.querySelector('.auth-entry')&&!document.querySelector('.auth-entry .ap')&&toggle.nextElementSibling===document.querySelector('.or')&&document.querySelector('.or').nextElementSibling===social&&Math.abs(g.width-b.width)<1&&Math.abs(g.height-b.height)<1&&g.top>toggle.getBoundingClientRect().bottom&&getComputedStyle(button).backgroundColor==='rgb(255, 255, 255)'})()"))
    reg.click("#sw"); reg.locator("#pw2").wait_for(timeout=1000)
    check("create-account switch remains available below the sign-in form", reg.locator(".aw #sw").inner_text() == "Sign in" and reg.locator("#pw2").count() == 1)
    check("registration asks for a password and a retyped password", reg.locator("#pw").count() == 1 and reg.locator("#pw2").count() == 1 and reg.locator("label[for='pw2']").inner_text() == "Retype password")
    reg.fill("#bn", "A Shop"); reg.fill("#em", "signup@x.com"); reg.fill("#pw", "A-long-Passw0rd!"); reg.fill("#pw2", "different")
    reg.click("#ab")
    check("registration mismatch is explained without sending account details", "Passwords do not match." in reg.inner_text("#ae") and not any(c[0] == "register/" for c in rc))
    reg.click("[data-password-toggle='pw']")
    check("password visibility control reveals the password", reg.locator("#pw").get_attribute("type") == "text" and reg.locator("[data-password-toggle='pw']").get_attribute("aria-label") == "Hide password")
    reg.click("[data-password-toggle='pw']")
    check("password visibility control hides the password again", reg.locator("#pw").get_attribute("type") == "password" and reg.locator("[data-password-toggle='pw']").get_attribute("aria-label") == "Show password")
    reg.fill("#pw2", "A-long-Passw0rd!"); reg.click("#ab")
    reg.get_by_text("Invalid email or password.", exact=False).wait_for()
    check("matching passwords submit the intended account details", any(c[0] == "register/" and '"business_name":"A Shop"' in c[1] and '"password":"A-long-Passw0rd!"' in c[1] for c in rc))
    reg.set_viewport_size({"width": 375, "height": 700}); reg.click("#sw"); reg.locator("#fg").wait_for(timeout=1000)
    check("mobile auth stacks the Google button below the account switch without horizontal overflow", reg.evaluate("document.documentElement.scrollWidth<=innerWidth&&document.querySelector('#gsi').getBoundingClientRect().top>=document.querySelector('.auth-switch').getBoundingClientRect().bottom"))
    reg.set_viewport_size({"width": 1440, "height": 900}); reg.emulate_media(reduced_motion="reduce"); reg.click("#sw"); reg.locator("#pw2").wait_for(timeout=1000)
    check("reduced-motion preference keeps registration available", reg.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches&&document.querySelector('#gsi')&&document.querySelector('.aw #sw').innerText==='Sign in'"))
    reg.close()
    anon.click("#fg"); anon.fill("#rem", "me@x.com"); anon.click("#rb"); anon.wait_for_timeout(300)
    check("forgot password sends email and shows generic message", any(c[0] == "password-reset/" and "me@x.com" in c[1] for c in rc) and "reset link has been sent" in anon.inner_text("#rk"))
    anon.goto("http://localhost:8765/app.html?reset=Mg.abc-123"); anon.wait_for_timeout(400)
    anon.fill("#np", "abc"); anon.fill("#np2", "different"); anon.click("#rb"); anon.wait_for_timeout(200)
    check("reset rejects mismatched passwords without calling the server", "do not match" in anon.inner_text("#re") and not any("confirm" in c[0] for c in rc))
    anon.fill("#np", "short"); anon.fill("#np2", "short"); anon.click("#rb"); anon.wait_for_timeout(300)
    check("reset shows the server's password error", "too short" in anon.inner_text("#re"))
    anon.fill("#np", "A-long-Passw0rd!"); anon.fill("#np2", "A-long-Passw0rd!"); anon.click("#rb"); anon.wait_for_timeout(400)
    check("reset splits uid and token, then returns to sign-in with a notice", any("confirm" in c[0] and '"uid":"Mg"' in c[1] and '"token":"abc-123"' in c[1] for c in rc) and "Password updated" in anon.inner_text(".aw") and anon.locator("#fg").count() == 1)
    anon.close()
    # ---- financial statements ----
    rp = page(b); go(rp, "money", "reports"); rp.wait_for_timeout(300)
    txt = rp.inner_text("#rs")
    check("reports show profit and loss, balance sheet and cash flow", all(t in txt for t in ("Net profit", "25.00", "Assets", "165.00", "Cash from sales", "Closing cash and bank", "135.00")), txt[:200])
    n0 = len([c for c in calls]); first = rp.input_value("#rf")
    rp.click("[data-pr='l']"); rp.wait_for_timeout(300)
    check("quick range changes the dates shown", rp.input_value("#rf") != first and rp.input_value("#rf").endswith("-01"))
    rp.fill("#rt", "2026-12-31"); rp.dispatch_event("#rt", "change"); rp.wait_for_timeout(300)
    check("changing the date reloads the statements", "2026-12-31" in rp.inner_text("#rs"))
    check("no export button on the reports tab", rp.locator("[data-ex]").count() == 0); rp.close()
    # ---- PDF export ----
    dp = page(b); go(dp, "money", "sales"); dp.wait_for_timeout(300)
    with dp.expect_download() as dl: dp.click("[data-pdf='sales']")
    check("owner can download a sales PDF", dl.value.suggested_filename == "smartstock-sales.pdf" and gets[-1].endswith("export/pdf/sales/"), gets[-1:])
    go(dp, "money", "reports"); dp.wait_for_timeout(300)
    with dp.expect_download() as dl: dp.click("[data-pdf='statements']")
    check("statements PDF carries the chosen date range", dl.value.suggested_filename == "smartstock-statements.pdf" and "export/pdf/statements/?from=" in gets[-1] and "&to=" in gets[-1], gets[-1:])
    go(dp, "products"); check("products page offers CSV and PDF", dp.locator("[data-ex='products']").count() == 1 and dp.locator("[data-pdf='products']").count() == 1); dp.close()
    nc = page(b, "cashier"); go(nc, "money", "sales"); check("cashier sees no PDF button", nc.locator("[data-pdf]").count() == 0); nc.close()
    # ---- CSRF cookie name comes from the server configuration ----
    CFG["csrf_cookie_name"] = "sandbox_csrftoken"
    cc = b.new_page(viewport={"width": 375, "height": 700}); cc.route("**/api/**", mk("owner")); cc.context.add_cookies([{"name": "sandbox_csrftoken", "value": "abc123", "url": "http://localhost:8765"}])
    cc.goto("http://localhost:8765/app.html"); cc.wait_for_timeout(500)
    cc.evaluate("api('/api/orgs/1/expenses/',{method:'POST',body:{}})"); cc.wait_for_timeout(200)
    check("requests send the CSRF token from the configured cookie name", seen["csrf"] == "abc123", seen); cc.close(); CFG["csrf_cookie_name"] = "csrftoken"
    # ---- Google sign-in ----
    FAKE = "window.google={accounts:{id:{initialize:function(o){window.__gcb=o.callback},renderButton:function(el){el.innerHTML='<button id=\"gbtn\">Continue with Google</button>'}}}}"
    gs = {"in": False}; gcalls = []
    def gh(r):
        u = r.request.url
        if u.endswith("/api/config/"): return r.fulfill(status=200, content_type="application/json", body=json.dumps(CFG))
        if r.request.method != "GET": gcalls.append((u.split("/api/")[1], r.request.post_data))
        if u.endswith("/api/me/"):
            if not gs["in"]: return r.fulfill(status=401, content_type="application/json", body="{}")
            return r.fulfill(status=200, content_type="application/json", body=json.dumps({"email": "g@x.com", "email_verified": True, "organisations": [{"id": 1, "name": "O", "role": "owner", "tax_rate": "0", "perms": []}]}))
        if u.endswith("/api/auth/google/"):
            body = r.request.post_data or ""
            if "cred-bad" in body: return r.fulfill(status=400, content_type="application/json", body=json.dumps({"detail": "Google sign-in failed. Please try again."}))
            if "cred-new" in body and "business_name" not in body: return r.fulfill(status=200, content_type="application/json", body=json.dumps({"needs_business": True, "email": "new@x.com", "name": "New"}))
            gs["in"] = True; return r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True}))
        r.fulfill(status=200, content_type="application/json", body=json.dumps([] if any(k in u for k in ("/products/", "/customers/", "/suppliers/", "/categories/")) else {}))
    def gpage():
        gs["in"] = False; gp = b.new_page(viewport={"width": 375, "height": 700}); gp.add_init_script(FAKE); gp.route("**/api/**", gh)
        gp.goto("http://localhost:8765/app.html"); gp.wait_for_timeout(500); return gp
    CFG["google_client_id"] = "test.apps.googleusercontent.com"
    gp = gpage(); check("Google button is shown when a client id is configured", gp.locator("#gsi #gbtn").count() == 1)
    gp.evaluate("window.__gcb({credential:'cred-new-1'})"); gp.wait_for_timeout(300)
    check("a new Google user is asked for a business name first, nothing created yet", gp.locator("#gb").count() == 1 and "new@x.com" in gp.inner_text(".aw") and len(gcalls) == 1)
    gp.fill("#gb", "Fatima Shop"); gp.click("#gk"); gp.wait_for_timeout(500)
    check("business name is sent with the same credential, then the app opens", len(gcalls) == 2 and '"business_name":"Fatima Shop"' in gcalls[1][1] and '"credential":"cred-new-1"' in gcalls[1][1] and gp.locator(".shell").count() == 1, gcalls); gp.close()
    gcalls.clear(); gp = gpage(); gp.evaluate("window.__gcb({credential:'cred-existing'})"); gp.wait_for_timeout(500)
    check("an existing user signs straight in with one request", len(gcalls) == 1 and gp.locator(".shell").count() == 1, gcalls); gp.close()
    gp = gpage(); gp.evaluate("window.__gcb({credential:'cred-bad'})"); gp.wait_for_timeout(400)
    check("a failed Google sign-in shows a clear message", "Google sign-in failed" in gp.inner_text(".aw")); gp.close()
    CFG["google_client_id"] = ""; gp = gpage()
    check("without a client id the Google button is disabled and says so", gp.locator("#gsi button[disabled]").count() == 1 and "not set up" in gp.inner_text("#gsi")); gp.close()
    # ---- permission-driven screens, discount, edit product, stock history ----
    pp = page(b); go(pp, "pos"); pp.click("[data-add='2']")
    check("owner sees the discount field", pp.locator("#dp").count() == 1)
    pp.fill("#dp", "10"); check("discount updates the total live", "9.00" in pp.inner_text("#tt") and "1.00" in pp.inner_text("#td"), pp.inner_text("#tt"))
    n = len(calls); pp.click("#cs"); pp.wait_for_timeout(300)
    last = [c for c in calls[n:] if c[1].endswith("/sales/")]
    check("sale is sent with the discount", bool(last) and '"discount_pct":10' in last[0][2], last)
    pp.evaluate("document.querySelector('#dg').close()"); go(pp, "money", "sales"); pp.wait_for_timeout(300)
    check("owner can refund", pp.locator("[data-f]").count() == 1)
    go(pp, "products"); pp.click("[data-ep='2']"); pp.fill("#e1", "Gadget Pro"); pp.fill("#e5", "12.5"); pp.click("#df button.p"); pp.wait_for_timeout(300)
    check("edit product sends the changed fields", any(c[0] == "PATCH" and c[1].endswith("/products/2/") and '"name":"Gadget Pro"' in c[2] and '"selling_price":"12.5"' in c[2] for c in calls))
    pp.click("[data-hs='2']"); pp.wait_for_timeout(300)
    check("product history shows type, change and balances", all(t in pp.inner_text("#hl") for t in ("Gadget", "Stock received", "+10", "balance 2 → 12", "amina")) and gets[-1].endswith("stock-movements/?product=2"), gets[-1:])
    pp.click("#hx"); pp.click("#hsa"); pp.wait_for_timeout(300)
    check("all-stock history loads without a product filter", gets[-1].endswith("stock-movements/"), gets[-1:])
    pp.close()
    cp2 = page(b, "cashier"); go(cp2, "products"); cp2.wait_for_timeout(200)
    check("cashier has no edit, history or stock-history controls", cp2.locator("[data-ep],[data-hs],#hsa").count() == 0)
    go(cp2, "pos"); cp2.click("[data-add='2']")
    check("cashier has no discount field and no credit option", cp2.locator("#dp").count() == 0 and cp2.locator("#pm option[value='credit']").count() == 0)
    go(cp2, "money", "sales"); cp2.wait_for_timeout(300); check("cashier cannot refund", cp2.locator("[data-f]").count() == 0); cp2.close()
    cr = page(b, "cashier+refund"); go(cr, "money", "sales"); cr.wait_for_timeout(300)
    check("an extra refund permission shows the Refund button", cr.locator("[data-f]").count() == 1); cr.close()
    # ---- journals ----
    jp = page(b); go(jp, "money", "journals"); jp.wait_for_timeout(300)
    check("journals tab shows trial balance and recent entries", "Totals" in jp.inner_text("#tbl") and "Sales revenue" in jp.inner_text("#je"))
    jp.click("#nj"); jp.wait_for_timeout(300)
    check("post button starts disabled", jp.is_disabled("#js"))
    jp.fill("#jm", "Owner added capital"); rows = jp.locator(".jl")
    rows.nth(0).locator("select").select_option("1000"); rows.nth(0).locator("input").nth(0).fill("500")
    rows.nth(1).locator("select").select_option("3000"); rows.nth(1).locator("input").nth(1).fill("400")
    check("unbalanced entry shows the difference and stays disabled", "Difference 100.00" in jp.inner_text("#jt") and jp.is_disabled("#js"))
    rows.nth(1).locator("input").nth(1).fill("500")
    check("balanced entry enables posting", "Balanced" in jp.inner_text("#jt") and not jp.is_disabled("#js"))
    jp.click("#ja"); check("add line adds a row", jp.locator(".jl").count() == 3)
    jp.locator(".jl").nth(2).locator("button").click(); check("remove line works down to two rows", jp.locator(".jl").count() == 2)
    jp.locator(".jl").nth(1).locator("button").click(); check("cannot go below two lines", jp.locator(".jl").count() == 2)
    jp.click("#js"); jp.wait_for_timeout(300)
    check("journal is posted with memo and both lines", any(c[1].endswith("/journals/") and c[0] == "POST" and '"memo":"Owner added capital"' in c[2] and '"account":"3000"' in c[2] and '"credit":"500"' in c[2] for c in calls))
    jp.close()
    mg = page(b, "manager"); go(mg, "team"); mg.wait_for_timeout(300); check("manager sees members but no activity log and no edit controls", mg.locator("#al").inner_text().strip() == "" and "c@x.com" in mg.inner_text("#mm") and mg.locator("[data-pm],[data-ro],[data-st],[data-rm]").count() == 0); mg.close()
    cj = page(b, "manager"); go(cj, "money", "journals"); check("manager has no Journals tab", cj.locator("[data-tb='journals']").count() == 0); cj.close()
    # ---- email verification and invitations ----
    net["verified"] = False; vp = page(b); net["verified"] = True
    check("unverified user sees the verify banner without marketing copy", "verify your email" in vp.inner_text("#vb").lower() and vp.locator(".verify-ticker").count() == 0)
    vp.click("#vr"); vp.wait_for_timeout(300)
    check("resend sends a request and confirms", any("verify-email/resend/" in c[1] for c in calls) and "Verification email sent" in vp.inner_text("#vb"))
    vp.close()
    sp = page(b, qs="?invite=tok-abc"); check("signed-in user accepts the invite from the link", any("invitations/accept/" in c[1] and '"token":"tok-abc"' in c[2] for c in calls) and "You joined O." in sp.inner_text("#vb"))
    check("link parameters are removed from the address bar and storage", sp.evaluate("location.search") == "" and sp.evaluate("sessionStorage.getItem('ss-invite')") is None); sp.close()
    st = {"in": False}; ac = []
    def sh(r):
        u = r.request.url
        if r.request.method != "GET": ac.append((u.split("/api/")[1], r.request.post_data))
        if u.endswith("/api/me/"):
            if not st["in"]: return r.fulfill(status=401, content_type="application/json", body="{}")
            return r.fulfill(status=200, content_type="application/json", body=json.dumps({"email": "a", "email_verified": True, "organisations": [{"id": 1, "name": "O", "role": "cashier", "tax_rate": "0"}]}))
        if u.endswith("/api/login/"): st["in"] = True
        r.fulfill(status=200, content_type="application/json", body=json.dumps([] if "/products/" in u or "/customers/" in u or "/suppliers/" in u or "/categories/" in u else {"organisation_id": 1, "organisation": "O", "detail": "Email verified."}))
    ip = b.new_page(viewport={"width": 375, "height": 700}); ip.route("**/api/**", sh); ip.goto("http://localhost:8765/app.html?invite=tok-xyz"); ip.wait_for_timeout(500)
    check("signed-out invite shows a prompt and keeps the token for after sign-in", "invited" in ip.inner_text(".aw") and ip.evaluate("sessionStorage.getItem('ss-invite')") == "tok-xyz")
    ip.fill("#em", "a@x.com"); ip.fill("#pw", "A-long-Passw0rd!"); ip.click("#ab"); ip.wait_for_timeout(600)
    check("after signing in the invite is accepted automatically", any(c[0] == "invitations/accept/" and '"token":"tok-xyz"' in c[1] for c in ac) and "You joined O." in ip.inner_text("#vb") and ip.evaluate("sessionStorage.getItem('ss-invite')") is None, ac); ip.close()
    vk = b.new_page(viewport={"width": 375, "height": 700}); vk.route("**/api/**", sh); st["in"] = False; vk.goto("http://localhost:8765/app.html?verify=tok-v1"); vk.wait_for_timeout(500)
    check("verify link posts the token and tells the user", any(c[0] == "verify-email/" and '"token":"tok-v1"' in c[1] for c in ac) and "Email verified" in vk.inner_text(".aw") and vk.evaluate("location.search") == ""); vk.close()
    # ---- assistant ----
    ap = page(b); go(ap, "dash")
    ap.click("[data-q='0']"); ap.wait_for_timeout(400)
    check("assistant shows the answer and the figures used", "Profit is 5.00." in ap.inner_text("#qa .ans") and "net profit 5.00" in ap.text_content("#qa .fu") and ap.locator("#qa details").count() == 1)
    check("assistant text is shown as text, never as HTML", ap.locator("#qa .ans b").count() == 0 and "<b>not bold</b>" in ap.inner_text("#qa .ans"))
    check("question went to the assistant endpoint", any(c[1].endswith("/assistant/") and "profit" in c[2] for c in calls))
    ap.fill("#qi", "unset please"); ap.click("#qb"); ap.wait_for_timeout(300)
    check("not-configured message is shown and the dashboard still works", "not set up yet" in ap.inner_text("#qa") and ap.locator(".kc").count() >= 5)
    ap.close()
    cp = page(b, "cashier"); go(cp, "dash"); check("cashier has no assistant card", cp.locator("#qf").count() == 0); cp.close()
    # ---- offline selling ----
    net["mode"] = "ok"; calls.clear()
    op = page(b); go(op, "pos")
    check("products are cached for offline use", len(op.evaluate("kvGet('products:1')") or []) == 2)
    net["mode"] = "down"; op.click("[data-add='2']"); op.select_option("#pm", "credit"); op.click("#cs"); op.wait_for_timeout(300)
    check("credit sale is refused offline", "Credit sales need a connection" in op.inner_text("#pe"))
    op.select_option("#pm", "cash"); op.click("#cs"); op.wait_for_timeout(400)
    q = op.evaluate("kvGet('queue:1')")
    check("offline sale is saved on the device", len(q) == 1 and "Saved on this device" in op.inner_text("#dg"), q)
    check("cached stock drops and the banner says offline", op.evaluate("kvGet('products:1')")[1]["quantity"] == "1" and "offline" in op.inner_text("#ob").lower())
    cid = q[0]["id"]; op.evaluate("document.querySelector('#dg').close()")
    op.set_viewport_size({"width": 320, "height": 700}); check("offline banner does not overflow at 320", not op.evaluate("document.documentElement.scrollWidth>320")); op.set_viewport_size({"width": 375, "height": 700})
    net["mode"] = "lose"; op.evaluate("window.dispatchEvent(new Event('online'))"); op.wait_for_timeout(500)
    first = [c for c in calls if c[1].endswith("/sales/")]
    check("upload attempted, reply lost, sale stays queued", len(first) == 1 and ('"client_id":"%s"' % cid) in first[0][2] and len(op.evaluate("kvGet('queue:1')")) == 1, first)
    net["mode"] = "ok"; op.evaluate("window.dispatchEvent(new Event('online'))"); op.wait_for_timeout(500)
    second = [c for c in calls if c[1].endswith("/sales/")]
    check("retry reuses the same client_id and clears the queue", len(second) == 2 and ('"client_id":"%s"' % cid) in second[1][2] and op.evaluate("kvGet('queue:1')") == [], second)
    check("banner clears after sync", op.inner_text("#ob").strip() == "")
    op.evaluate("S.view='pos';shell()"); op.click("[data-add='2']"); net["mode"] = "down"; op.click("#cs"); op.wait_for_timeout(400); op.evaluate("document.querySelector('#dg').close()")
    net["mode"] = "reject"; op.evaluate("window.dispatchEvent(new Event('online'))"); op.wait_for_timeout(500)
    q = op.evaluate("kvGet('queue:1')")
    check("rejected sale stays flagged for review", len(q) == 1 and "Not enough stock" in q[0].get("error", "") and "need attention" in op.inner_text("#ob"), q)
    n = len([c for c in calls if c[1].endswith("/sales/")]); op.evaluate("window.dispatchEvent(new Event('online'))"); op.wait_for_timeout(400)
    check("flagged sale is not re-sent", len([c for c in calls if c[1].endswith("/sales/")]) == n)
    op.click("#sy"); op.click("[data-dq]"); op.wait_for_timeout(300)
    check("discarding a flagged sale removes it", op.evaluate("kvGet('queue:1')") == [])
    net["mode"] = "down"; op.goto("http://localhost:8765/app.html"); op.wait_for_timeout(700)
    check("app starts from cached data while offline", "offline" in op.inner_text("#ob").lower() and op.locator(".nv").count() >= 3)
    op.evaluate("S.view='pos';shell()"); op.wait_for_timeout(200)
    check("cached products are sellable offline", "Gadget" in op.inner_text("#pg"))
    op.close(); net["mode"] = "ok"
    pg = page(b, "cashier"); go(pg, "money", "sales")
    check("cashier sees no export button", pg.locator("[data-ex]").count() == 0)
    check("cashier sees no Settings tab", pg.locator(".tabs .nv", has_text="Settings").count() == 0)
    check("cashier sees no Team tab", pg.locator("aside .nv", has_text="Team").count() == 0 and pg.locator(".tabs .nv", has_text="Team").count() == 0)
    pg.close()
    pg = page(b, "owner", 320); check("no horizontal overflow at 320 with bell", not pg.evaluate("document.documentElement.scrollWidth>320")); pg.close()
    b.close()
print("\n%d failed" % len(fails) if fails else "\nall flows passed"); sys.exit(1 if fails else 0)
