"""Real browser OIDC login and HTTP integration tests (no password grant)."""
import os,time
import requests
from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout
P="http://localhost:8090"
G="http://localhost:8000"
C="http://localhost:8091"
def login(browser,user):
    # Chromium treats HTTP localhost as a secure context, unlike requests'
    # HTTP cookie jar. Never downgrade or manually replay Keycloak cookies.
    context=browser.new_context()
    try:
        page=context.new_page()
        page.goto(P+"/login",wait_until="domcontentloaded",timeout=30000)
        page.locator("#username").fill(user)
        page.locator("#password").fill("Demo123!")
        try:
            page.locator("#kc-login").click(timeout=15000)
            page.wait_for_url(P+"/",wait_until="domcontentloaded",timeout=30000)
        except BrowserTimeout as e:
            from urllib.parse import urlsplit
            loc=urlsplit(page.url)
            raise AssertionError(
                f"Browser login failed for {user}: {loc.scheme}://{loc.netloc}{loc.path}; "
                f"page title={page.title()!r}; "
                f"cookie names={[c['name'] for c in context.cookies()]}"
            ) from e
        info=page.evaluate("async () => { const r = await fetch('/me'); return {status:r.status, body:await r.json()}; }")
        assert info["status"]==200 and info["body"]["username"]==user, (user,info["status"])
        # Carry only the BFF session cookie into the portal API test session.
        # Keycloak cookies and access tokens never leave the browser/BFF.
        cookies=[c for c in context.cookies(P) if c["name"]=="city_session"]
        assert len(cookies)==1,"Portal session cookie missing"
        s=requests.Session()
        s.cookies.set("city_session",cookies[0]["value"],domain="localhost.local",path="/")
        r=s.get(P+"/me",timeout=15)
        assert r.status_code==200 and r.json()["username"]==user,(user,r.status_code)
        print("PASS 200 real Keycloak Chromium login:",user,flush=True)
        return s
    finally:
        context.close()
def expect(r,code,label):
    assert r.status_code==code,(label,r.status_code,r.text)
    print("PASS",code,label,flush=True)
def read(s,i): return s.get(P+f"/demo/cases/{i}",timeout=20)
def edit(s,i): return s.patch(P+f"/demo/cases/{i}",headers={"Origin":P},json={"title":"Test edit"},timeout=20)
def share(s,enabled): return s.post(P+"/demo/share",headers={"Origin":P},json={"granted":enabled},timeout=20)
def provision(enabled):
    return requests.post(C+"/connector/"+("add" if enabled else "remove"),headers={"Authorization":"Bearer "+os.environ["SAILPOINT_CONNECTOR_TOKEN"]},json={"account_id":"00000000-0000-4000-8000-000000000001","entitlement_id":"cloud-project-read"},timeout=20)
for _ in range(120):
    try:
        if requests.get(P,timeout=4).status_code==200 and requests.get(G+"/api/cases/371",timeout=4).status_code==401: break
    except requests.RequestException: pass
    time.sleep(2)
else: raise RuntimeError("Stack unavailable")
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(headless=True)
    try:
        a,t,m,g=(login(browser,n) for n in ("anna","thomas","maria","guest"))
    finally:
        browser.close()
fingerprint=a.get(P+"/me").json()["token_fingerprint"]
expect(share(t,False),200,"Reset direct share")
expect(provision(False),200,"Reset project membership")
try:
    expect(requests.get(G+"/api/cases/371",timeout=15),401,"Missing token")
    expect(requests.get(G+"/api/cases/371",headers={"Authorization":"Bearer invalid"},timeout=15),401,"Invalid token")
    expect(read(g,371),403,"Guest role denied")
    expect(read(a,371),200,"Owner read")
    expect(edit(a,371),200,"Owner write")
    expect(read(a,372),403,"Same role, no relation")
    expect(read(t,372),200,"Thomas owns 372")
    expect(read(m,373),200,"Maria owns 373")
    expect(share(a,True),403,"Non-owner cannot share")
    expect(share(t,True),200,"Owner grants read")
    expect(read(a,372),200,"Direct viewer")
    expect(edit(a,372),403,"Viewer cannot edit")
    expect(read(a,373),403,"Sibling isolation")
    expect(share(t,False),200,"Owner revokes")
    expect(read(a,372),403,"Revocation")
    expect(provision(True),200,"Authenticated connector grant (not a SailPoint approval)")
    expect(read(a,372),200,"Inherited project access")
    expect(read(a,373),200,"Inherited sibling access")
    expect(edit(a,373),403,"Project member cannot edit")
    expect(provision(False),200,"Authenticated connector revoke")
    expect(read(a,373),403,"Revoked inheritance")
    expect(requests.get(C+"/connector/accounts",timeout=10),401,"Connector requires secret")
    expect(t.post(P+"/demo/share",json={"granted":True},timeout=10),403,"CSRF origin rejected")
    assert a.get(P+"/me").json()["token_fingerprint"]==fingerprint,"Anna token changed"
finally:
    share(t,False);provision(False)
print("Live checks passed; same Keycloak token retained. No SailPoint tenant was exercised.")
