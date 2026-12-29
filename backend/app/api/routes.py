"""FastAPI routes: compile, tokenize-only, grammar, history."""
from __future__ import annotations
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from ..compiler import compile_source, tokenize, grammar_data
from ..core.database import SessionLocal, Compilation

router = APIRouter()

MAX_SOURCE_CHARS = 50_000


class CompileRequest(BaseModel):
    source: str = Field(..., max_length=MAX_SOURCE_CHARS)
    save_history: bool = True


class TokenizeRequest(BaseModel):
    source: str = Field(..., max_length=MAX_SOURCE_CHARS)


@router.post("/compile")
def compile_endpoint(req: CompileRequest):
    result = compile_source(req.source)
    if req.save_history:
        db = SessionLocal()
        try:
            m = result["metrics"]
            db.add(Compilation(source=req.source, success=result["success"],
                               tokens=m["tokens"], errors=m["errors"],
                               warnings=m["warnings"],
                               tac_instructions=m["tac_instructions"],
                               optimized_instructions=m["optimized_instructions"],
                               compile_time_ms=int(m["compile_time_ms"]),
                               result_json=json.dumps(result)))
            db.commit()
            result["history_id"] = db.query(Compilation).order_by(
                Compilation.id.desc()).first().id
        finally:
            db.close()
    return result


@router.post("/tokenize")
def tokenize_endpoint(req: TokenizeRequest):
    tokens, diags = tokenize(req.source)
    return {"tokens": [t.to_dict() for t in tokens],
            "diagnostics": [d.to_dict() for d in diags]}


@router.get("/grammar")
def grammar_endpoint():
    return grammar_data()


@router.get("/history")
def history(limit: int = 20):
    db = SessionLocal()
    try:
        rows = db.query(Compilation).order_by(Compilation.id.desc()).limit(limit).all()
        return [{"id": r.id, "created_at": r.created_at.isoformat(),
                 "source": r.source, "success": r.success,
                 "tokens": r.tokens, "errors": r.errors,
                 "warnings": r.warnings,
                 "tac_instructions": r.tac_instructions,
                 "optimized_instructions": r.optimized_instructions,
                 "compile_time_ms": r.compile_time_ms} for r in rows]
    finally:
        db.close()


@router.get("/history/{comp_id}")
def history_one(comp_id: int):
    db = SessionLocal()
    try:
        r = db.query(Compilation).filter(Compilation.id == comp_id).first()
        if not r:
            raise HTTPException(404, "Compilation not found")
        return json.loads(r.result_json)
    finally:
        db.close()


@router.delete("/history/{comp_id}")
def history_delete(comp_id: int):
    db = SessionLocal()
    try:
        r = db.query(Compilation).filter(Compilation.id == comp_id).first()
        if not r:
            raise HTTPException(404, "Compilation not found")
        db.delete(r); db.commit()
        return {"deleted": comp_id}
    finally:
        db.close()
