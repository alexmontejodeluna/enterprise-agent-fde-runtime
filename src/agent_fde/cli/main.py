"""Command-line interface (agent-fde) with 8 subcommands."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_fde.config import ERP_DB_FILENAME, LEDGER_FILENAME, METRICS_FILENAME, RESULTS_DIR, TRACES_DB_FILENAME
from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.governance.ledger import AuditLedger
from agent_fde.pipeline import run_pipeline
from agent_fde.runtime.orchestrator import AgentRuntime


def _runtime(root: Path) -> AgentRuntime:
    db = EnterpriseDatabase(root / RESULTS_DIR / ERP_DB_FILENAME)
    db.seed(reset=False)
    return AgentRuntime(db, root / RESULTS_DIR / TRACES_DB_FILENAME)


def main() -> None:
    parser = argparse.ArgumentParser(prog="agent-fde", description="Enterprise Agent FDE Runtime CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="Seed DB, run 72-trajectory benchmark, ledger, charts & Studio")
    sub.add_parser("verify-saved", help="Verify saved metrics, SQL assertions, MCP, charts & ledger")
    sub.add_parser("evals", help="Print Arch A/B/C evaluation summary")
    p_chat = sub.add_parser("chat", help="Run a single interactive agent turn")
    p_chat.add_argument("message")
    p_chat.add_argument("--customer-id", default="CUST-101")
    p_chat.add_argument("--role", default="customer")
    p_chat.add_argument("--arch", default="arch_c_fde_runtime")
    sub.add_parser("mcp-stdio", help="Serve MCP JSON-RPC 2.0 requests over stdin/stdout (1 line per call)")
    sub.add_parser("hitl-list", help="List pending HITL approvals")
    p_hd = sub.add_parser("hitl-decide", help="Approve or reject a pending HITL approval")
    p_hd.add_argument("approval_id")
    p_hd.add_argument("decision", choices=["APPROVED", "REJECTED"])
    p_hd.add_argument("--note", default="")
    p_tr = sub.add_parser("traces", help="List recent traces")
    p_tr.add_argument("--limit", type=int, default=10)

    args = parser.parse_args()
    root = Path.cwd()

    if args.cmd == "run":
        m = run_pipeline(root)
        ac = m["evals"]["architectures"]["arch_c_fde_runtime"]
        print(
            json.dumps(
                {
                    "status": "ok",
                    "arch_c_pass_rate_pct": ac["pass_rate_pct"],
                    "token_reduction_pct": m["evals"]["context_engineering_prompt_token_reduction_pct"],
                    "mcp_all_passed": m["evals"]["mcp_conformance"]["all_passed"],
                    "ledger_rows": m["ledger"]["rows"],
                    "ledger_valid": m["ledger"]["valid"],
                    "elapsed_seconds": m["elapsed_seconds"],
                },
                indent=2,
            )
        )
        return

    if args.cmd == "verify-saved":
        m = json.loads((root / RESULTS_DIR / METRICS_FILENAME).read_text(encoding="utf-8"))
        led = AuditLedger(root / RESULTS_DIR / LEDGER_FILENAME).verify()
        assert all(a["passed"] for a in m["sql_assertions"]), "SQL assertions failed"
        assert m["evals"]["mcp_conformance"]["all_passed"], "MCP conformance failed"
        assert led["valid"] and led["rows"] >= 35, f"Invalid ledger: {led}"
        for ch in m["charts"]:
            assert (root / "assets" / ch).exists(), f"Missing chart: {ch}"
        assert (root / "docs" / "index.html").exists(), "Missing docs/index.html"
        print(json.dumps({"verified": True, "ledger": led, "charts": len(m["charts"])}, indent=2))
        return

    if args.cmd == "evals":
        m = json.loads((root / RESULTS_DIR / METRICS_FILENAME).read_text(encoding="utf-8"))
        print(json.dumps(m["evals"]["architectures"], indent=2))
        return

    rt = _runtime(root)
    if args.cmd == "chat":
        print(json.dumps(rt.run_turn(args.message, customer_id=args.customer_id, role=args.role, arch=args.arch), indent=2, ensure_ascii=False))
    elif args.cmd == "mcp-stdio":
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            req = json.loads(line)
            res = rt.mcp.handle_jsonrpc(req)
            print(json.dumps(res, ensure_ascii=False), flush=True)
    elif args.cmd == "hitl-list":
        print(json.dumps(rt.db.list_hitl(status="PENDING"), indent=2, ensure_ascii=False))
    elif args.cmd == "hitl-decide":
        print(json.dumps(rt.resume_hitl_approval(args.approval_id, args.decision, args.note), indent=2, ensure_ascii=False))
    elif args.cmd == "traces":
        print(json.dumps(rt.traces.list_traces(limit=args.limit), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
