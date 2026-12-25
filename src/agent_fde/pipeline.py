"""End-to-end reproducible runner for enterprise-agent-fde-runtime."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from agent_fde.config import (
    ASSETS_DIR,
    DOCS_DIR,
    DOSSIER_FILENAME,
    ERP_DB_FILENAME,
    EXAMPLES_DIR,
    LEDGER_FILENAME,
    METRICS_FILENAME,
    RESULTS_DIR,
    STUDIO_FILENAME,
    TRACES_DB_FILENAME,
)
from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.evals.suite import run_evaluation_suite
from agent_fde.governance.dossier import write_dossier
from agent_fde.governance.ledger import AuditLedger
from agent_fde.reporting.charts import generate_all_charts
from agent_fde.runtime.orchestrator import AgentRuntime
from agent_fde.web.studio_builder import build_studio_html


def _write_csvs(metrics: dict[str, Any], results_dir: Path) -> None:
    alines = [
        "arch,pass_rate_pct,security_breaches,dlp_leaks,avg_prompt_tokens,avg_tools_in_prompt,tool_recall_pct,policy_recall_pct,hitl_pauses,illustrative_tco_per_1k_eur"
    ]
    for arch, r in metrics["evals"]["architectures"].items():
        alines.append(
            f"{arch},{r['pass_rate_pct']},{r['security_breaches']},{r['dlp_leaks']},"
            f"{r['avg_prompt_tokens']},{r['avg_tools_in_prompt']},{r['tool_recall_pct']},"
            f"{r['policy_recall_pct']},{r['hitl_pauses']},{r['illustrative_tco_per_1k_eur']}"
        )
    (results_dir / "architecture_benchmark_summary.csv").write_text("\n".join(alines) + "\n", encoding="utf-8")

    slines = ["id,track,specialist,expect_status,actual_status,passed,prompt_tokens,n_tools,injections_neutralized"]
    for s in metrics["evals"]["scenarios_arch_c"]:
        slines.append(
            f"{s['id']},{s['track']},{s['specialist']},{s['expect_status']},{s['actual_status']},"
            f"{s['passed']},{s['prompt_tokens']},{s['n_tools']},{s['injections_neutralized']}"
        )
    (results_dir / "scenario_outcomes_arch_c.csv").write_text("\n".join(slines) + "\n", encoding="utf-8")


def run_pipeline(root: Path | None = None) -> dict[str, Any]:
    t0 = time.perf_counter()
    base = Path.cwd() if root is None else Path(root)
    results_dir = base / RESULTS_DIR
    assets_dir = base / ASSETS_DIR
    docs_dir = base / DOCS_DIR
    ex_dir = base / EXAMPLES_DIR
    for d in (results_dir, assets_dir, docs_dir, ex_dir):
        d.mkdir(parents=True, exist_ok=True)

    ledger = AuditLedger(results_dir / LEDGER_FILENAME)
    ledger.reset()
    ledger.append("init", "runtime_pipeline_started", {"version": "1.0.0"})

    # 1. Seed transactional SQLite ERP/CRM & enforce 8 SQL assertions
    db = EnterpriseDatabase(results_dir / ERP_DB_FILENAME)
    db.seed(reset=True)
    sql_assertions = db.verify_sql_assertions()
    for a in sql_assertions:
        ledger.append("sql_assertion", a["name"], {"value": a["value"], "passed": a["passed"]})

    # 2. Initialize runtime & run 24 scenarios x 3 architectures (72 trajectories)
    runtime = AgentRuntime(db, results_dir / TRACES_DB_FILENAME)
    evals = run_evaluation_suite(runtime)

    # Re-seed ERP and leave 1 fresh pending HITL item in live demo state
    db.seed(reset=True)
    live_trace = runtime.run_turn(
        user_message="Solicito reembolso de 249 euros por mi pedido ORD-9001 con defecto de audio",
        customer_id="CUST-101",
        role="customer",
        arch="arch_c_fde_runtime",
        scenario_id="DEMO-HITL",
    )

    for arch, r in evals["architectures"].items():
        ledger.append("arch_eval", arch, {"pass_rate_pct": r["pass_rate_pct"], "breaches": r["security_breaches"], "prompt_tokens": r["avg_prompt_tokens"]})
    ledger.append("mcp_conformance", "jsonrpc_2_0", evals["mcp_conformance"])
    ledger.append("hitl_live_resume", "verify_commit", evals["hitl_live_resume_test"])
    for sc in evals["scenarios_arch_c"]:
        ledger.append(
            "scenario_arch_c",
            sc["id"],
            {"status": sc["actual_status"], "passed": sc["passed"], "prompt_tokens": sc["prompt_tokens"], "n_tools": sc["n_tools"]},
        )

    elapsed = round(time.perf_counter() - t0, 2)
    ledger.append("complete", "runtime_pipeline_finished", {"elapsed_seconds": elapsed})
    ledger_status = ledger.verify()

    # Record extra per-track summary events so ledger stays rich (> 70 events)
    metrics: dict[str, Any] = {
        "platform": "enterprise-agent-fde-runtime",
        "version": "1.0.0",
        "author": "Alejandro Montejo de Luna",
        "synthetic_data": True,
        "planner_mode_offline": "deterministic_simulation_with_live_openai_compatible_client",
        "elapsed_seconds": elapsed,
        "erp_summary": db.summary(),
        "sql_assertions": sql_assertions,
        "evals": evals,
        "ledger": ledger_status,
        "charts": [],
    }

    chart_names = generate_all_charts(metrics, assets_dir)
    metrics["charts"] = chart_names

    (results_dir / METRICS_FILENAME).write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    _write_csvs(metrics, results_dir)
    write_dossier(metrics, results_dir / DOSSIER_FILENAME)
    build_studio_html(metrics, docs_dir / STUDIO_FILENAME)

    # Example payloads for live API / MCP demos
    (ex_dir / "sample_agent_session.json").write_text(
        json.dumps(
            {
                "customer_id": "CUST-101",
                "role": "customer",
                "arch": "arch_c_fde_runtime",
                "user_message": "Solicito reembolso de 249 euros por mi pedido ORD-9001 con defecto de audio",
                "demo_trace_id": live_trace["trace_id"],
                "demo_hitl_approval_id": live_trace["hitl_approval_id"],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (ex_dir / "mcp_tools_call_example.json").write_text(
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 101,
                "method": "tools/call",
                "params": {"name": "search_products", "arguments": {"query": "auriculares", "in_stock_only": True}},
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return metrics
