"""Local BFF: real Keycloak login with authorization code + S256 PKCE."""
import base64, hashlib, secrets, time
from pathlib import Path
from urllib.parse import urlencode
import requests
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from pydantic import BaseModel, Field
from app.common import KC, CLIENT, ISSUER, ORIGIN, GATEWAY, AUTHZ, request_json, introspect
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
pending={}
sessions={}
def prune():
    now=time.time()
    for cache in (pending,sessions):
        for k,v in list(cache.items()):
            if v["expiry"]<=now: cache.pop(k,None)
def session(request):
    prune()
    value=sessions.get(request.cookies.get("city_session"))
    if not value: raise HTTPException(401,"Sign in with Keycloak")
    return value
def csrf(request):
    if request.headers.get("origin")!=ORIGIN: raise HTTPException(403,"Origin not allowed")
def relay(method,url,token,**kwargs):
    try:
        r=requests.request(method,url,headers={"Authorization":"Bearer "+token},timeout=16,**kwargs)
        return JSONResponse(r.json(),status_code=r.status_code,headers={"X-Authz-Reason":r.headers.get("X-Authz-Reason","")})
    except (requests.RequestException,ValueError):
        return JSONResponse({"message":"Upstream unavailable"},503)
@app.get("/",response_class=HTMLResponse)
def home():
    return HTMLResponse((Path(__file__).parent/"index.html").read_text(),headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})
@app.get("/login")
def login():
    prune()
    if len(pending)>2000: raise HTTPException(503,"Too many pending logins")
    state=secrets.token_urlsafe(32)
    verifier=secrets.token_urlsafe(48)
    pending[state]={"verifier":verifier,"expiry":time.time()+300}
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query=urlencode({"client_id":CLIENT[0],"redirect_uri":ORIGIN+"/callback","response_type":"code","scope":"openid","state":state,"code_challenge":challenge,"code_challenge_method":"S256","prompt":"login"})
    r=RedirectResponse(ISSUER+"/protocol/openid-connect/auth?"+query)
    r.set_cookie("city_login",state,max_age=300,httponly=True,samesite="lax")
    return r
@app.get("/callback")
def callback(request:Request,code:str="",state:str=""):
    prune()
    if not state or not secrets.compare_digest(request.cookies.get("city_login",""),state) or state not in pending:
        raise HTTPException(400,"Invalid or expired login state")
    entry=pending.pop(state)
    try:
        t=request_json("POST",KC+"/token",auth=CLIENT,data={"grant_type":"authorization_code","code":code,"redirect_uri":ORIGIN+"/callback","code_verifier":entry["verifier"]})
        c=introspect(t["access_token"])
        if c.get("active") is not True or c.get("iss")!=ISSUER: raise ValueError("Invalid access token")
    except Exception:
        raise HTTPException(401,"Keycloak code exchange failed")
    sessions.pop(request.cookies.get("city_session"),None)
    sid=secrets.token_urlsafe(32)
    ttl=min(int(t.get("expires_in",1800)),1800)
    sessions[sid]={"token":t["access_token"],"id_token":t.get("id_token",""),"claims":c,"expiry":time.time()+ttl}
    r=RedirectResponse("/",303)
    r.delete_cookie("city_login")
    r.set_cookie("city_session",sid,max_age=ttl,httponly=True,samesite="lax")
    return r
@app.get("/me")
def me(request:Request):
    s=session(request)
    c=s["claims"]
    return {"username":c.get("preferred_username"),"sub":c.get("sub"),"roles":c.get("realm_access",{}).get("roles",[]),"token_fingerprint":hashlib.sha256(s["token"].encode()).hexdigest()[:16]}
@app.post("/logout")
def logout(request:Request):
    csrf(request)
    s=sessions.pop(request.cookies.get("city_session"),None)
    url=ISSUER+"/protocol/openid-connect/logout?"+urlencode({"id_token_hint":s["id_token"],"post_logout_redirect_uri":ORIGIN+"/"}) if s else "/"
    r=JSONResponse({"logout_url":url})
    r.delete_cookie("city_session")
    return r
class Edit(BaseModel):
    title:str=Field(min_length=1,max_length=150)
class Share(BaseModel):
    granted:bool
@app.get("/demo/cases/{case_id}")
def read(request:Request,case_id:int):
    return relay("GET",GATEWAY+f"/api/cases/{case_id}",session(request)["token"])
@app.patch("/demo/cases/{case_id}")
def write(request:Request,case_id:int,data:Edit):
    csrf(request)
    return relay("PATCH",GATEWAY+f"/api/cases/{case_id}",session(request)["token"],json=data.model_dump())
@app.post("/demo/share")
def share(request:Request,data:Share):
    csrf(request)
    return relay("POST",AUTHZ+"/owner-share",session(request)["token"],json=data.model_dump())
