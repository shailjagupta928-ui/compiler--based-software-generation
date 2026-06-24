"""
Minimal live demo: POST a prompt, get back the compiled+validated JSON.
Run with: uvicorn server:app --reload
"""

from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from pipeline.orchestrator import Pipeline

app = FastAPI(title="NL -> App Compiler")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

pipeline = Pipeline()


class CompileRequest(BaseModel):
    prompt: str


@app.post("/compile")
def compile_endpoint(req: CompileRequest):
    result = pipeline.run(req.prompt)
    return result.model_dump(by_alias=True)


@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/compile")
def compile_endpoint(req: CompileRequest):
    try:
        result = pipeline.run(req.prompt)
        return result.model_dump(by_alias=True)
    except Exception as e:
        import traceback
        return {
            "error": str(e),
            "traceback": traceback.format_exc()
        }