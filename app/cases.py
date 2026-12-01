from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
cases={371:{"title":"Digital service onboarding","owner":"Anna"},372:{"title":"Cloud migration","owner":"Thomas","project":"Cloud"},373:{"title":"Cloud security review","owner":"Maria","project":"Cloud"}}
class Edit(BaseModel):
    title:str=Field(min_length=1,max_length=150)
@app.get("/api/cases/{case_id}")
def read(case_id:int):
    if case_id not in cases: raise HTTPException(404)
    return {"id":case_id,**cases[case_id]}
@app.patch("/api/cases/{case_id}")
def edit(case_id:int,data:Edit):
    if case_id not in cases: raise HTTPException(404)
    cases[case_id]["title"]=data.title
    return {"id":case_id,**cases[case_id]}
