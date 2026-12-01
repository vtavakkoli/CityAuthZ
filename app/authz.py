"""Policy decision adapter: Keycloak for identity, OpenFGA for relationships."""
import hashlib, hmac, json, os, re, threading, time
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from app.common import FGA, KC, CLIENT, ISSUER, USERS, request_json, introspect

state = {}
lock = threading.Lock()
def key(user, relation, obj):
    return {"user":user,"relation":relation,"object":obj}
def u(name):
    return "user:"+USERS[name]
seed = [key(u("anna"),"owner","case:371"),key(u("thomas"),"owner","case:372"),key(u("maria"),"owner","case:373"),key("project:cloud","parent","case:372"),key("project:cloud","parent","case:373")]
grants = {"share":key(u("anna"),"viewer","case:372"),"project":key(u("anna"),"member","project:cloud")}
def fga(endpoint, body):
    return request_json("POST", FGA+"/stores/"+state["store"]+"/"+endpoint, json=body)
def check(k):
    result=fga("check",{"authorization_model_id":state["model"],"tuple_key":k,"consistency":"HIGHER_CONSISTENCY"})
    if type(result.get("allowed")) is not bool:
        raise ValueError("Invalid FGA result")
    return result["allowed"]
def initialize():
    model=json.loads((Path(__file__).parents[1]/"model/city.json").read_text())
    name="cityauthz-"+hashlib.sha256(json.dumps(model,sort_keys=True).encode()).hexdigest()[:12]
    for _ in range(120):
        try:
            request_json("GET",KC+"/certs")
            stores=request_json("GET",FGA+"/stores").get("stores",[])
            break
        except Exception:
            time.sleep(2)
    else:
        raise RuntimeError("Identity or authorization service not ready")
    existing=[s["id"] for s in stores if s["name"]==name]
    if len(existing)>1:
        raise RuntimeError("Duplicate demo stores")
    state["store"]=existing[0] if existing else request_json("POST",FGA+"/stores",json={"name":name})["id"]
    models=request_json("GET",FGA+"/stores/"+state["store"]+"/authorization-models").get("authorization_models",[])
    state["model"]=models[0]["id"] if models else fga("authorization-models",model)["authorization_model_id"]
    for k in seed:
        if not check(k):
            fga("write",{"authorization_model_id":state["model"],"writes":{"tuple_keys":[k]}})
@asynccontextmanager
async def lifespan(app):
    initialize()
    yield
app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
class Decision(BaseModel):
    method:str
    path:str
class Share(BaseModel):
    granted:bool
class Entitlement(BaseModel):
    account_id:str
    entitlement_id:str
def response(code, reason, **extra):
    return JSONResponse({"allowed":code==200,"reason":reason,**extra},status_code=code)
def authenticate(authorization):
    if not authorization or not re.fullmatch(r"Bearer [^\s,]+",authorization,re.I):
        raise HTTPException(401,"missing_or_invalid_bearer")
    try:
        c=introspect(authorization.split(" ",1)[1])
    except Exception:
        raise HTTPException(503,"identity_provider_unavailable")
    if c.get("active") is not True:
        raise HTTPException(401,"inactive_token")
    aud=c.get("aud",[])
    if isinstance(aud,str): aud=[aud]
    if (c.get("iss")!=ISSUER or c.get("azp",c.get("client_id"))!=CLIENT[0]
        or not isinstance(aud,list) or "case-api" not in aud
        or c.get("typ")!="Bearer" or not isinstance(c.get("sub"),str) or not c["sub"]):
        raise HTTPException(401,"wrong_token_context")
    if "case_worker" not in c.get("realm_access",{}).get("roles",[]):
        raise HTTPException(403,"keycloak_role_missing")
    return c
@app.get("/health")
def health():
    return {"ready":True}
@app.post("/decision")
def decision(data:Decision, authorization:str|None=Header(default=None)):
    try:
        c=authenticate(authorization)
    except HTTPException as e:
        return response(e.status_code,e.detail)
    match=re.fullmatch(r"/api/cases/(371|372|373)",data.path)
    if not match: return response(404,"unknown_resource")
    relation={"GET":"can_read","PATCH":"can_write"}.get(data.method)
    if not relation: return response(405,"unsupported_method")
    obj="case:"+match[1]
    try:
        allowed=check(key("user:"+c["sub"],relation,obj))
    except Exception:
        return response(503,"openfga_unavailable")
    return response(200 if allowed else 403,"openfga_allow" if allowed else "openfga_deny",relation=relation,object=obj)
def provision(name, granted):
    with lock:
        k=grants[name]
        try:
            if check(k)!=granted:
                fga("write",{"authorization_model_id":state["model"],"writes" if granted else "deletes":{"tuple_keys":[k]}})
            if check(k)!=granted:
                raise ValueError("Write not verified")
        except Exception:
            raise HTTPException(503,"provisioning_failed")
        print(json.dumps({"event":"relationship_grant" if granted else "relationship_revoke","source":"owner" if name=="share" else "governance_connector","tuple":k}),flush=True)
        return {"granted":granted,"tuple":k}
@app.post("/owner-share")
def owner_share(data:Share, authorization:str|None=Header(default=None)):
    c=authenticate(authorization)
    try:
        owner=check(key("user:"+c["sub"],"owner","case:372"))
    except Exception:
        raise HTTPException(503,"openfga_unavailable")
    if not owner: raise HTTPException(403,"case_owner_required")
    return provision("share",data.granted)
def connector_auth(authorization):
    secret=os.getenv("SAILPOINT_CONNECTOR_TOKEN","")
    if len(secret)<32: raise HTTPException(503,"connector_not_configured")
    if not authorization or not hmac.compare_digest(authorization.encode(),("Bearer "+secret).encode()):
        raise HTTPException(401,"connector_authentication_required")
def account():
    try: active=check(grants["project"])
    except Exception: raise HTTPException(503,"openfga_unavailable")
    return {"id":USERS["anna"],"username":"anna","email":"anna@example.invalid","entitlements":["cloud-project-read"] if active else []}
@app.get("/connector/health")
def connector_health(authorization:str|None=Header(default=None)):
    connector_auth(authorization)
    return {"status":"ok","account":account()["id"]}
@app.get("/connector/accounts")
def accounts(authorization:str|None=Header(default=None)):
    connector_auth(authorization)
    return {"accounts":[account()]}
@app.get("/connector/accounts/{account_id}")
def get_account(account_id:str, authorization:str|None=Header(default=None)):
    connector_auth(authorization)
    if account_id!=USERS["anna"]: raise HTTPException(404,"unknown_account")
    return account()
@app.get("/connector/entitlements")
def entitlements(authorization:str|None=Header(default=None)):
    connector_auth(authorization)
    return {"entitlements":[{"id":"cloud-project-read","name":"Cloud project read access","description":"Read cases 372 and 373 via project membership"}]}
@app.post("/connector/{operation}")
def change(operation:str,data:Entitlement,authorization:str|None=Header(default=None)):
    connector_auth(authorization)
    if operation not in ("add","remove") or data.account_id!=USERS["anna"] or data.entitlement_id!="cloud-project-read":
        raise HTTPException(404,"unknown_operation_or_entitlement")
    return provision("project",operation=="add")
