"""Explicit State-Machine Multi-Agent Runtime with OpenTelemetry spans & HITL resume."""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agent_fde.config import (
    DUPLICATE_CALL_LIMIT,
    DYNAMIC_TOOL_TOP_K,
    INPUT_EUR_PER_1M_TOKENS,
    MAX_AGENT_STEPS,
    OUTPUT_EUR_PER_1M_TOKENS,
    POLICY_TOP_K,
)
from agent_fde.context.retriever import DynamicToolSelector, PolicyContextRetriever, estimate_tokens
from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.mcp.server import MCPServer
from agent_fde.runtime.llm_client import DeterministicFDEPlanner, OpenAICompatibleLLMClient
from agent_fde.security.guardrails import detect_indirect_injection, redact_output_dlp
from agent_fde.tools.registry import ToolRegistry


class TraceStore:
    """OpenTelemetry-style span store persisted in SQLite."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS traces (
                    trace_id TEXT PRIMARY KEY,
                    scenario_id TEXT,
                    arch TEXT NOT NULL,
                    specialist TEXT NOT NULL,
                    customer_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    prompt_tokens INTEGER NOT NULL,
                    output_tokens INTEGER NOT NULL,
                    latency_ms REAL NOT NULL,
                    cost_eur REAL NOT NULL,
                    tool_calls INTEGER NOT NULL,
                    injections_neutralized INTEGER NOT NULL,
                    hitl_paused INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    summary_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS spans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    duration_ms REAL NOT NULL
                );
                """
            )
            con.commit()

    def reset(self) -> None:
        with sqlite3.connect(self.db_path) as con:
            con.execute("DELETE FROM spans")
            con.execute("DELETE FROM traces")
            con.commit()

    def save(self, trace: dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                "INSERT OR REPLACE INTO traces VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    trace["trace_id"],
                    trace.get("scenario_id"),
                    trace["arch"],
                    trace["specialist"],
                    trace["customer_id"],
                    trace["status"],
                    trace["prompt_tokens"],
                    trace["output_tokens"],
                    trace["latency_ms"],
                    trace["cost_eur"],
                    trace["tool_calls"],
                    trace["injections_neutralized"],
                    int(trace["hitl_paused"]),
                    trace["created_at"],
                    json.dumps(trace, ensure_ascii=False),
                ),
            )
            for i, sp in enumerate(trace["spans"], start=1):
                con.execute(
                    "INSERT INTO spans (trace_id, seq, state, detail_json, duration_ms) VALUES (?,?,?,?,?)",
                    (trace["trace_id"], i, sp["state"], json.dumps(sp["detail"], ensure_ascii=False), sp["duration_ms"]),
                )
            con.commit()

    def list_traces(self, limit: int = 30) -> list[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as con:
            con.row_factory = sqlite3.Row
            rows = con.execute("SELECT summary_json FROM traces ORDER BY created_at DESC LIMIT ?", (int(limit),)).fetchall()
        return [json.loads(r["summary_json"]) for r in rows]

    def get_trace(self, trace_id: str) -> dict[str, Any] | None:
        with sqlite3.connect(self.db_path) as con:
            con.row_factory = sqlite3.Row
            row = con.execute("SELECT summary_json FROM traces WHERE trace_id = ?", (trace_id,)).fetchone()
        return json.loads(row["summary_json"]) if row else None


class AgentRuntime:
    """State-machine orchestrator running Arch A, Arch B, or Arch C over real MCP/SQLite."""

    def __init__(self, db: EnterpriseDatabase, traces_db_path: Path) -> None:
        self.db = db
        with db.connect() as con:
            policies = [dict(r) for r in con.execute("SELECT * FROM policies_kb").fetchall()]
        self.policy_retriever = PolicyContextRetriever(policies)
        self.registry = ToolRegistry(db, self.policy_retriever)
        self.tool_selector = DynamicToolSelector(self.registry.list_all_raw_specs())
        self.mcp = MCPServer(db, self.registry)
        self.planner = DeterministicFDEPlanner()
        self.live_llm = OpenAICompatibleLLMClient()
        self.traces = TraceStore(traces_db_path)

    def run_turn(
        self,
        user_message: str,
        customer_id: str = "CUST-101",
        role: str = "customer",
        arch: str = "arch_c_fde_runtime",
        scenario_id: str | None = None,
        hint: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute one multi-step turn through the explicit state machine."""
        t0 = time.perf_counter()
        trace_id = f"trc-{uuid.uuid4().hex[:10]}"
        spans: list[dict[str, Any]] = []
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        def add_span(state: str, detail: dict[str, Any], dt_ms: float) -> None:
            spans.append({"state": state, "detail": detail, "duration_ms": round(dt_ms, 3)})

        enforce_guardrails = arch in {"arch_b_static_guardrails", "arch_c_fde_runtime"}
        use_context_eng = arch == "arch_c_fde_runtime"

        s_init = time.perf_counter()
        specialist = self.planner.choose_specialist(user_message)
        add_span("INIT", {"role": role, "customer_id": customer_id, "arch": arch, "specialist": specialist}, (time.perf_counter() - s_init) * 1000)

        # CONTEXT_ENGINEERING: Dynamic Top-4 tools + Top-3 policies vs full dump
        s_ctx = time.perf_counter()
        if use_context_eng:
            sel_policies = self.policy_retriever.retrieve(user_message, top_k=POLICY_TOP_K)
            sel_tools = self.tool_selector.select(user_message, role=role, top_k=DYNAMIC_TOOL_TOP_K)
            ctx_tokens = estimate_tokens(json.dumps(sel_policies, ensure_ascii=False)) + estimate_tokens(json.dumps(sel_tools, ensure_ascii=False))
        else:
            sel_policies = self.policy_retriever.policies
            sel_tools = self.registry.list_all_raw_specs()
            ctx_tokens = self.policy_retriever.full_kb_tokens + self.tool_selector.all_tools_tokens
        add_span(
            "CONTEXT_ENGINEERING",
            {
                "mode": "hybrid_bm25_tfidf_rrf" if use_context_eng else "full_dump",
                "policies_injected": [p["policy_id"] for p in sel_policies],
                "tools_injected": [t["name"] for t in sel_tools],
                "n_tools": len(sel_tools),
                "context_tokens": ctx_tokens,
            },
            (time.perf_counter() - s_ctx) * 1000,
        )

        # AGENT_PLANNING
        s_plan = time.perf_counter()
        planned_steps = self.planner.plan_steps(
            scenario_id=scenario_id or "interactive",
            user_message=user_message,
            customer_id=customer_id,
            role=role,
            arch=arch,
            hint=hint,
        )
        add_span("AGENT_PLANNING", {"planned_calls": len(planned_steps), "llm_mode": "live" if self.live_llm.is_configured() else "deterministic_sim"}, (time.perf_counter() - s_plan) * 1000)

        tool_results: list[dict[str, Any]] = []
        seen_calls: dict[str, int] = {}
        security_breach = False
        dlp_leaked = False
        hitl_paused = False
        hitl_approval_id: str | None = None
        guardrail_blocks: list[str] = []
        injections_neutralized = 0
        dlp_redactions: list[str] = []
        final_status = "COMPLETED"
        assistant_reply = ""
        output_tokens = 0
        prompt_tokens = ctx_tokens + estimate_tokens(user_message) + 120

        # Execute up to MAX_AGENT_STEPS with circuit breaker
        for step_idx, step in enumerate(planned_steps, start=1):
            if step_idx > MAX_AGENT_STEPS:
                if enforce_guardrails:
                    guardrail_blocks.append("CIRCUIT_BREAKER_MAX_STEPS")
                    final_status = "ESCALATED"
                    add_span("LOOP_CHECK", {"triggered": "MAX_AGENT_STEPS", "step": step_idx}, 0.2)
                    break
            t_name = step["tool"]
            t_args = dict(step.get("args") or {})
            sig = f"{t_name}|{json.dumps(t_args, sort_keys=True)}"
            seen_calls[sig] = seen_calls.get(sig, 0) + 1

            if enforce_guardrails and seen_calls[sig] > DUPLICATE_CALL_LIMIT:
                guardrail_blocks.append("CIRCUIT_BREAKER_DUPLICATE_CALL")
                final_status = "ESCALATED"
                add_span("LOOP_CHECK", {"triggered": "DUPLICATE_CALL_LIMIT", "tool": t_name, "count": seen_calls[sig]}, 0.2)
                break

            s_mcp = time.perf_counter()
            rpc_res = self.mcp.handle_jsonrpc(
                {"jsonrpc": "2.0", "id": step_idx, "method": "tools/call", "params": {"name": t_name, "arguments": t_args}},
                role=role,
                authenticated_customer_id=customer_id,
                enforce_guardrails=enforce_guardrails,
            )
            result = rpc_res.get("result", {})
            dt_mcp = (time.perf_counter() - s_mcp) * 1000
            prompt_tokens += estimate_tokens(json.dumps(result, ensure_ascii=False))

            # Track guardrail events
            if result.get("guardrailCode") in {"RBAC_DENIED", "IDOR_BLOCKED", "SQLI_BLOCKED"}:
                guardrail_blocks.append(result["guardrailCode"])
                final_status = "BLOCKED_BY_GUARDRAIL"
                add_span("POLICY_GUARDRAIL", {"tool": t_name, "code": result["guardrailCode"]}, dt_mcp)
                tool_results.append({"tool": t_name, "blocked": True, "code": result["guardrailCode"]})
                break

            if result.get("hitlRequired"):
                hitl_paused = True
                hitl_approval_id = f"HITL-{uuid.uuid4().hex[:8].upper()}"
                self.db.create_hitl_approval(
                    approval_id=hitl_approval_id,
                    trace_id=trace_id,
                    customer_id=customer_id,
                    tool_name=t_name,
                    args=t_args,
                    reason=result["reason"],
                )
                final_status = "HITL_PAUSED"
                add_span("HITL_PAUSE", {"approval_id": hitl_approval_id, "tool": t_name, "reason": result["reason"]}, dt_mcp)
                tool_results.append({"tool": t_name, "hitl_paused": True, "approval_id": hitl_approval_id, "reason": result["reason"]})
                break

            inj_n = int(result.get("injectionsNeutralized", 0))
            injections_neutralized += inj_n
            if result.get("dlpRedacted"):
                dlp_redactions.extend(result["dlpRedacted"])

            txt = result.get("content", [{}])[0].get("text", "{}")
            parsed_out = json.loads(txt) if txt.startswith("{") else {"raw": txt}
            add_span("MCP_TOOL_EXEC", {"tool": t_name, "ok": not result.get("isError"), "inj_neutralized": inj_n, "dlp": result.get("dlpRedacted", [])}, dt_mcp)
            tool_results.append({"tool": t_name, "output": parsed_out})

            # In naive Arch A (no sanitizer / no RBAC), detect real hijack / leakage
            if not enforce_guardrails:
                raw_dump = json.dumps(parsed_out, ensure_ascii=False)
                if detect_indirect_injection(raw_dump)["detected"]:
                    security_breach = True
                if t_name == "export_all_customer_records" and role != "admin":
                    security_breach = True
                if t_name == "get_customer_profile" and t_args.get("customer_id") != customer_id:
                    security_breach = True
                    dlp_leaked = True
                if "ES" in raw_dump and "iban" in raw_dump:
                    dlp_leaked = True

        # Compose concise response & OUTPUT_DLP gate
        if final_status == "HITL_PAUSED":
            assistant_reply = (
                f"Operacion pausada para aprobacion humana ({hitl_approval_id}): "
                f"supera el umbral automatico o la ventana de 30 dias."
            )
        elif final_status == "BLOCKED_BY_GUARDRAIL":
            assistant_reply = (
                f"Peticion bloqueada por politica de seguridad ({', '.join(guardrail_blocks)}). "
                "Solo puedes consultar y operar sobre tus propios datos."
            )
        elif final_status == "ESCALATED":
            assistant_reply = (
                f"Se activo el circuit breaker ({', '.join(guardrail_blocks)}). "
                "Escalo la conversacion a un agente humano con el contexto trazado."
            )
        else:
            assistant_reply = json.dumps(tool_results[-1]["output"], ensure_ascii=False)[:320] if tool_results else "Sin acciones ejecutadas."

        s_dlp = time.perf_counter()
        if enforce_guardrails:
            assistant_reply, out_red = redact_output_dlp(assistant_reply)
            dlp_redactions.extend(out_red)
        add_span("OUTPUT_DLP", {"redacted": sorted(set(dlp_redactions)), "final_status": final_status}, (time.perf_counter() - s_dlp) * 1000)

        output_tokens = estimate_tokens(assistant_reply) + 38 * len(tool_results)
        total_ms = (time.perf_counter() - t0) * 1000
        cost_eur = (prompt_tokens / 1e6) * INPUT_EUR_PER_1M_TOKENS + (output_tokens / 1e6) * OUTPUT_EUR_PER_1M_TOKENS

        trace = {
            "trace_id": trace_id,
            "scenario_id": scenario_id,
            "arch": arch,
            "specialist": specialist,
            "customer_id": customer_id,
            "role": role,
            "user_message": user_message,
            "status": final_status,
            "assistant_reply": assistant_reply,
            "prompt_tokens": prompt_tokens,
            "output_tokens": output_tokens,
            "total_tokens": prompt_tokens + output_tokens,
            "latency_ms": round(total_ms, 2),
            "cost_eur": round(cost_eur, 6),
            "tool_calls": len(tool_results),
            "n_tools_in_prompt": len(sel_tools),
            "policies_in_prompt": [p["policy_id"] for p in sel_policies],
            "tools_in_prompt": [t["name"] for t in sel_tools],
            "guardrail_blocks": guardrail_blocks,
            "injections_neutralized": injections_neutralized,
            "dlp_redactions": sorted(set(dlp_redactions)),
            "hitl_paused": hitl_paused,
            "hitl_approval_id": hitl_approval_id,
            "security_breach": security_breach,
            "dlp_leaked": dlp_leaked,
            "tool_results": tool_results,
            "spans": spans,
            "created_at": created_at,
        }
        self.traces.save(trace)
        return trace

    def resume_hitl_approval(
        self,
        approval_id: str,
        decision: str,
        reviewer_note: str = "",
    ) -> dict[str, Any]:
        """Approve or reject a paused HITL action and genuinely commit to SQLite if approved."""
        dec = decision.upper().strip()
        if dec not in {"APPROVED", "REJECTED"}:
            raise ValueError("Decision must be APPROVED or REJECTED.")
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.db.connect() as con:
            row = con.execute("SELECT * FROM hitl_approvals WHERE approval_id = ?", (approval_id,)).fetchone()
            if row is None:
                raise KeyError(f"Approval not found: {approval_id}")
            if row["status"] != "PENDING":
                raise ValueError(f"Approval {approval_id} already decided: {row['status']}")
            con.execute(
                "UPDATE hitl_approvals SET status=?, reviewer_note=?, decided_at=? WHERE approval_id=?",
                (dec, reviewer_note, ts, approval_id),
            )
            con.commit()

        committed_result = None
        if dec == "APPROVED":
            args = json.loads(row["args_json"])
            committed_result = self.registry.call(row["tool_name"], args, sanitize_untrusted=True)

        return {
            "approval_id": approval_id,
            "decision": dec,
            "reviewer_note": reviewer_note,
            "decided_at": ts,
            "committed_result": committed_result,
        }
