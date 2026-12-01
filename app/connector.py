"""Expose only the governance connector endpoints, never internal decisions."""
import requests
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from app.common import AUTHZ
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
@app.api_route("/connector/{path:path}",methods=["GET","POST"])
async def connector(path:str,request:Request):
    valid=(path in ("health","accounts","entitlements") or (path.startswith("accounts/") and path.count("/")==1)) if request.method=="GET" else path in ("add","remove")
    if not valid: raise HTTPException(404)
    headers={"Authorization":request.headers.get("authorization",""),"Content-Type":"application/json"}
    try:
        r=requests.request(request.method,AUTHZ+"/connector/"+path,headers=headers,data=await request.body(),timeout=12,allow_redirects=False)
        return JSONResponse(r.json(),status_code=r.status_code)
    except (requests.RequestException,ValueError):
        return JSONResponse({"message":"Connector upstream unavailable"},503)
