# Run: serve this folder (python -m http.server 8765), then python check_responsive.py. Mocked API; checks 7 widths x every screen.
import os, re, subprocess, sys, tempfile
_js = re.findall(r"<script>(.*?)</script>", open("app.html", encoding="utf-8").read(), re.S)[-1]
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as _f:
    _f.write(_js)
_r = subprocess.run(["node", "--check", _f.name], capture_output=True, text=True)
if _r.returncode:
    print("JavaScript syntax error in app.html:\n" + _r.stderr[:500]); sys.exit(1)
import json
from playwright.sync_api import sync_playwright
P=[{"id":i,"name":"Extra long product name number %d for wrapping"%i,"sku":"SKU-LONG-%04d"%i,"unit":"unit","selling_price":"1234.50","avg_cost":"800.0000","quantity":str(q),"min_level":"5","archived":False} for i,q in enumerate([0,3,250,12],1)]
def handler(route):
    u=route.request.url
    if u.endswith("/api/me/"): body={"email":"a@x.com","organisations":[{"id":1,"name":"A very long organisation name Ltd","role":"owner"}]}
    elif u.endswith("/join-requests/"): body=[{"id":1,"email":"averyveryverylongemailaddressfortesting.someone@example-company-domain.com","created_at":"2026-12-05T10:00:00Z"}]
    elif u.endswith("/customers/") and route.request.method=="GET": body=[{"id":1,"name":"Customer with a really long name Ltd","phone":"+1 555 0100","email":"","balance":"1250.00"},{"id":2,"name":"Paid up","phone":"","email":"","balance":"0.00"}]
    elif u.endswith("/suppliers/") and route.request.method=="GET": body=[{"id":1,"name":"Supplier with a really long trading name Ltd","phone":"+1 555 0199","email":"","balance":"980.00"}]
    elif u.endswith("/settings/"): body={"name":"A very long business name for testing wrapping Ltd","business_type":"Retail","email":"owner@example.com","phone":"+1 555 0100","country":"Kenya","address":"12 Long Street, Some District, Some City","currency":"KES","timezone":"Africa/Nairobi","tax_rate":"16.00"}
    elif u.endswith("/audit/"): body=[{"id":1,"action":"member.permissions","actor":"averyveryverylongemailaddressfortesting.someone@example-company-domain.com","detail":{"before":{"extra_perms":[]},"after":{"extra_perms":["sales.refund","sales.discount","reports.export"]}},"created_at":"2026-12-05T10:00:00Z"},{"id":2,"action":"export.sales","actor":"o@x.com","detail":{},"created_at":"2026-12-05T09:00:00Z"}]
    elif u.endswith("/permissions/"): body={"groups":[{"label":"Sales","perms":[{"key":"sales.view","label":"View sales and receipts"},{"key":"sales.refund","label":"Refund sales"}]}],"roles":{"cashier":["sales.view"]}}
    elif u.endswith("/members/"): body=[{"id":1,"email":"owner@example.com","role":"owner","status":"active","you":True},{"id":2,"email":"averyveryverylongemailaddressfortesting.someone@example-company-domain.com","role":"cashier","status":"active","you":False}]
    elif u.endswith("/expenses/") and route.request.method=="GET": body=[{"id":1,"category":"General","description":"Shop rent for December with a very long description","amount":"1500.00","method":"credit","created_at":"2026-12-05T10:00:00Z"}]
    elif u.endswith("/transactions/"): body=[{"id":1,"kind":"expense","reference":"E-ABCD1234","memo":"Rent","amount":"1500.00","created_at":"2026-12-05T10:00:00Z"}]
    elif u.endswith("/expenses/"): body={"id":2}
    elif "/reports/trial_balance/" in u: body={"rows":[{"account":"1000","name":"Cash","debit":"1500000.00","credit":"0"},{"account":"3000","name":"Owner's capital","debit":"0","credit":"1500000.00"}],"debit":"1500000.00","credit":"1500000.00"}
    elif u.endswith("/journals/accounts/"): body=[{"account":"1000","name":"Cash"},{"account":"3000","name":"Owner's capital"}]
    elif u.endswith("/journals/"): body=[{"id":1,"kind":"manual","reference":"J-ABCD1234","memo":"Owner added capital to the business account for the new shop","created_at":"2026-12-05T10:00:00Z","lines":[{"account":"1000","name":"Cash","debit":"500.00","credit":"0"},{"account":"3000","name":"Owner's capital","debit":"0","credit":"500.00"}]}]
    elif "/reports/statements/" in u: body={"from":"2026-12-01","to":"2026-12-07","profit_and_loss":{"revenue":"1234567.00","cogs":"600000.00","gross_profit":"634567.00","expenses":"100000.00","net_profit":"534567.00"},"balance_sheet":{"assets":"2000000.00","liabilities":"500000.00","equity":"1500000.00"},"cash_flow":{"opening":"1000.00","by_kind":{"sale":"5000.00","expense":"-1500.00","customer_payment":"700.00"},"net_change":"4200.00","closing":"5200.00"}}
    elif "/reports/monthly/" in u: body=[{"month":"2026-%02d"%m,"revenue":str(m*1000+500)} for m in range(1,13)][-int(u.split("months=")[1]):]
    elif "/reports/inventory/" in u: body=[{"month":"2026-%02d"%m,"units":str(500+m*40)} for m in range(1,13)][-int(u.split("months=")[1]):]
    elif "/reports/" in u: body={"revenue":"1234.00","gross_profit":"500.00","expenses":"0","net_profit":"500.00"}
    elif u.endswith("/sales/") and route.request.method=="GET": body=[{"id":1,"number":"S261205-ABCDEF","total":"1234567.00","payment_method":"card","status":"completed","created_at":"2026-12-05T10:00:00Z"}]
    elif u.endswith("/refund/"): body={"number":"S1","status":"refunded"}
    elif u.endswith("/sales/"): body={"number":"S1-ABC","subtotal":"10.00","discount":"0.00","tax":"1.00","total":"11.00"}
    elif "/products/" in u: body=P
    else: body={}
    route.fulfill(status=200,content_type="application/json",body=json.dumps(body))
bad=[];errs=[]
def small_targets(page, selectors):
    return page.evaluate("""s=>[...document.querySelectorAll(s)].filter(e=>e.offsetParent&&!e.disabled&&e.getBoundingClientRect().height<36&&!(e.type==='checkbox'&&(e.closest('label')||e.parentElement).getBoundingClientRect().height>=40)).map(e=>({tag:e.tagName.toLowerCase(),id:e.id,cls:typeof e.className==='string'?e.className:'',label:(e.getAttribute('aria-label')||e.innerText||e.name||e.type||'').trim().replace(/\\s+/g,' ').slice(0,35),height:Math.round(e.getBoundingClientRect().height)}))""", selectors)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"))
    for w,h in [(320,568),(375,667),(414,896),(768,1024),(1024,768),(1440,900),(1920,1080)]:
        for authed in (True,False):
            pg=b.new_page(viewport={"width":w,"height":h}); pg.on("pageerror",lambda e:errs.append(str(e)))
            if authed: pg.route("**/api/**",handler)
            else: pg.route("**/api/me/",lambda r:r.fulfill(status=401,content_type="application/json",body="{}"))
            pg.goto("http://localhost:8765/app.html"); pg.wait_for_timeout(300)
            views=["dash","pos","money","money:expenses","money:customers","money:suppliers","money:reports","money:journals","money:transactions","products","team","settings"] if authed else ["auth"]
            if not authed:
                for mode in (True,False):
                    pg.evaluate("S.login=%s;authView()"%("true" if mode else "false")); pg.wait_for_timeout(100)
                    sw=pg.evaluate("document.documentElement.scrollWidth"); small=small_targets(pg,"button,input,select")
                    if sw>w or small: bad.append((w,"auth",mode,sw,small if w<=414 else len(small)))
                    if w in (375,1440) and not mode: pg.screenshot(path="/tmp/a%d.png"%w)
                for rm in ('forgot','reset'):
                    pg.evaluate("S.reset='a.b';recoverView(%r)"%rm); pg.wait_for_timeout(100)
                    sw=pg.evaluate("document.documentElement.scrollWidth"); small=small_targets(pg,"button,input,select")
                    if sw>w or small: bad.append((w,'recover',rm,sw,small if w<=414 else len(small)))
            for v in views:
                if authed: pg.evaluate("S.cart={2:1,3:2};S.tab=%r;S.view=%r;shell()"%((v.split(":")[1] if ":" in v else "sales"),v.split(":")[0])); pg.wait_for_timeout(100)
                sw=pg.evaluate("document.documentElement.scrollWidth")
                if authed and w<=1023 and pg.evaluate("(t=>t&&t.scrollWidth>t.clientWidth+1)(document.querySelector('.tabs'))"): bad.append((w,'tab label clipped',v))
                small=small_targets(pg,"button,input,select,a")
                if sw>w or small: bad.append((w,authed,v,sw,small if w<=414 else len(small)))
            if authed:
                pg.evaluate("if(document.querySelector('#settingsDialog').open)document.querySelector('#settingsDialog').close()")
                pg.evaluate("S.cart={2:1,3:2};S.view='pos';shell()"); pg.wait_for_timeout(100)
                if w in (375,1440): pg.screenshot(path="/tmp/p%d.png"%w)
                pg.click("#cs"); pg.wait_for_timeout(400)
                ok=pg.evaluate("document.querySelector('#dg').open&&document.querySelector('#dg').textContent.includes('S1-ABC')&&Object.keys(S.cart).length==0")
                sw=pg.evaluate("document.documentElement.scrollWidth")
                if not ok or sw>w: bad.append((w,"receipt",ok,sw))
            pg.close()
    b.close()
print("overflow/small-target issues:",bad); print("js errors:",errs)
if bad or errs:
    sys.exit(1)
