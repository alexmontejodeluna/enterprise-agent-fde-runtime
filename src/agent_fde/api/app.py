"""FastAPI service exposing 16 endpoints (Agent Chat, HITL, MCP JSON-RPC 2.0 & Evals)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agent_fde.config import ERP_DB_FILENAME, LEDGER_FILENAME, METRICS_FILENAME, RESULTS_DIR, TRACES_DB_FILENAME
from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.governance.ledger import AuditLedger
from agent_fde.runtime.orchestrator import AgentRuntime

app = FastAPI(
    title="Enterprise Agent FDE Runtime API",
    version="1.0.0",
    description=(
        "Runtime multi-agente empresarial con servidor MCP JSON-RPC 2.0, "
        "Context Engineering hibrido (BM25+TF-IDF+RRF), RBAC/DLP/anti-inyeccion, "
        "pausa/reanudacion HITL, trazas OpenTelemetry y evaluacion de 24 escenarios."
    ),
)

_BASE = Path(__file__).resolve().parents[3]
_RESULTS = _BASE / RESULTS_DIR
_RUNTIME: AgentRuntime | None = None


def _get_runtime() -> AgentRuntime:
    global _RUNTIME
    if _RUNTIME is None:
        db = EnterpriseDatabase(_RESULTS / ERP_DB_FILENAME)
        db.seed(reset=False)
        _RUNTIME = AgentRuntime(db, _RESULTS / TRACES_DB_FILENAME)
    return _RUNTIME


def _load_metrics() -> dict[str, Any]:
    path = _RESULTS / METRICS_FILENAME
    if not path.exists():
        raise HTTPException(status_code=503, detail="Run 'agent-fde run' first to generate results/metrics.json.")
    return json.loads(path.read_text(encoding="utf-8"))


class ChatRequest(BaseModel):
    user_message: str = Field(..., min_length=1, examples=["Solicito reembolso de 249 euros del pedido ORD-9001"])
    customer_id: str = Field("CUST-101")
    role: str = Field("customer", pattern="^(customer|admin)$")
    arch: str = Field("arch_c_fde_runtime", pattern="^(arch_a_naive_all_tools|arch_b_static_guardrails|arch_c_fde_runtime)$")


class HITLDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    reviewer_note: str = Field("")


class ContextQueryRequest(BaseModel):
    query: str
    role: str = Field("customer")


class MCPRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: int | str | None = 1
    method: str
    params: dict[str, Any] = Field(default_factory=dict)
    role: str = "customer"
    authenticated_customer_id: str = "CUST-101"


@app.get("/health")
def health() -> dict[str, Any]:
    rt = _get_runtime()
    return {
        "status": "ok",
        "version": "1.0.0",
        "author": "Alejandro Montejo de Luna",
        "llm_live_configured": rt.live_llm.is_configured(),
        "llm_model": rt.live_llm.model,
    }


@app.get("/database/assertions")
def database_assertions() -> list[dict[str, Any]]:
    return _get_runtime().db.verify_sql_assertions()


@app.get("/database/catalog")
def database_catalog() -> list[dict[str, Any]]:
    with _get_runtime().db.connect() as con:
        rows = con.execute("SELECT sku, name, category, price_eur, stock FROM products").fetchall()
    return [dict(r) for r in rows]


@app.post("/context/retrieve")
def context_retrieve(req: ContextQueryRequest) -> dict[str, Any]:
    rt = _get_runtime()
    return {
        "policies": rt.policy_retriever.retrieve(req.query, top_k=3),
        "tools": [t["name"] for t in rt.tool_selector.select(req.query, role=req.role, top_k=4)],
    }


@app.get("/tools")
def list_tools(role: str = "customer") -> dict[str, Any]:
    return {"role": role, "tools": _get_runtime().registry.list_specs(role=role)}


@app.post("/mcp")
def mcp_endpoint(req: MCPRequest) -> dict[str, Any]:
    return _get_runtime().mcp.handle_jsonrpc(
        {"jsonrpc": req.jsonrpc, "id": req.id, "method": req.method, "params": req.params},
        role=req.role,
        authenticated_customer_id=req.authenticated_customer_id,
        enforce_guardrails=True,
    )


@app.post("/agent/chat")
def agent_chat(req: ChatRequest) -> dict[str, Any]:
    return _get_runtime().run_turn(
        user_message=req.user_message,
        customer_id=req.customer_id,
        role=req.role,
        arch=req.arch,
    )


@app.get("/hitl/pending")
def hitl_pending() -> list[dict[str, Any]]:
    return _get_runtime().db.list_hitl(status="PENDING")


@app.post("/hitl/{approval_id}/decide")
def hitl_decide(approval_id: str, req: HITLDecisionRequest) -> dict[str, Any]:
    try:
        return _get_runtime().resume_hitl_approval(approval_id, req.decision, req.reviewer_note)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/traces")
def list_traces(limit: int = 25) -> list[dict[str, Any]]:
    return _get_runtime().traces.list_traces(limit=limit)


@app.get("/traces/{trace_id}")
def get_trace(trace_id: str) -> dict[str, Any]:
    tr = _get_runtime().traces.get_trace(trace_id)
    if tr is None:
        raise HTTPException(status_code=404, detail=f"Trace not found: {trace_id}")
    return tr


@app.get("/evals/summary")
def evals_summary() -> dict[str, Any]:
    m = _load_metrics()
    return {
        "context_engineering_prompt_token_reduction_pct": m["evals"]["context_engineering_prompt_token_reduction_pct"],
        "mcp_conformance": m["evals"]["mcp_conformance"],
        "hitl_live_resume_test": m["evals"]["hitl_live_resume_test"],
    }


@app.get("/evals/architectures")
def evals_architectures() -> dict[str, Any]:
    return _load_metrics()["evals"]["architectures"]


@app.get("/evals/scenarios")
def evals_scenarios() -> list[dict[str, Any]]:
    return _load_metrics()["evals"]["scenarios_arch_c"]


@app.get("/security/matrix")
def security_matrix() -> list[dict[str, Any]]:
    return _load_metrics()["evals"]["security_matrix"]


@app.get("/ledger/verify")
def ledger_verify() -> dict[str, Any]:
    path = _RESULTS / LEDGER_FILENAME
    if not path.exists():
        raise HTTPException(status_code=503, detail="Audit ledger missing.")
    return AuditLedger(path).verify()
