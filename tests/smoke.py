"""Real HTTP integration tests, including browser-style OIDC login (no password grant)."""
import os,time
from html.parser import HTMLParser
from urllib.parse import urljoin
import requests
P="http://localhost:8090"
G="http://localhost:8000"
C="http://localhost:8091"
class LoginForm(HTMLParser):
    action=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="form" and a.get("id")=="kc-form-login": self.action=a.get("action")
def login(user):
    s=requests.Session()
    r=s.get(P+"/login",timeout=30)
    r.raise_for_status()
    form=LoginForm();form.feed(r.text)
    assert form.action,"Keycloak login form missing"
    r=s.post(urljoin(r.url,form.action),data={"username":user,"password":"Demo123!","credentialId":""},timeout=30)
    r.raise_for_status()
    info=s.get(P+"/me",timeout=15);info.raise_for_status()
    assert info.json()["username"]==user,info.text
    return s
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
a,t,m,g=(login(n) for n in ("anna","thomas","maria","guest"))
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
