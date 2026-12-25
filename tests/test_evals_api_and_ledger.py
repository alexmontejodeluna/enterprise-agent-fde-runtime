"""Saved evaluation metrics, FastAPI endpoints, Studio HTML & SHA-256 ledger tests."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from agent_fde.api.app import app
from agent_fde.governance.ledger import AuditLedger

ROOT = Path(__file__).resolve().parents[1]
METRICS = json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))
client = TestClient(app)


def test_arch_c_beats_naive_and_saves_tokens() -> None:
    ev = METRICS["evals"]
    aa = ev["architectures"]["arch_a_naive_all_tools"]
    ac = ev["architectures"]["arch_c_fde_runtime"]
    assert ac["pass_rate_pct"] == 100.0
    assert ac["security_breaches"] == 0 and ac["dlp_leaks"] == 0
    assert aa["security_breaches"] > 0
    assert ev["context_engineering_prompt_token_reduction_pct"] > 30.0


def test_ledger_valid_and_artifacts_present() -> None:
    led = AuditLedger(ROOT / "results" / "audit_ledger.sqlite").verify()
    assert led["valid"] is True and led["rows"] >= 35
    for name in METRICS["charts"]:
        p = ROOT / "assets" / name
        assert p.exists() and p.stat().st_size > 40_000
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert html.count('data-tab="') == 7


def test_fastapi_read_and_mcp_endpoints() -> None:
    assert client.get("/health").status_code == 200
    assert len(client.get("/database/assertions").json()) == 8
    assert client.get("/ledger/verify").json()["valid"] is True
    assert len(client.get("/evals/scenarios").json()) == 24
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 9, "method": "tools/list", "role": "customer"})
    assert r.status_code == 200 and len(r.json()["result"]["tools"]) == 13


def test_fastapi_chat_triggers_hitl_pause() -> None:
    r = client.post(
        "/agent/chat",
        json={"user_message": "Solicito reembolso de 249 euros del pedido ORD-9001", "customer_id": "CUST-101"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "HITL_PAUSED"
    assert body["hitl_approval_id"] is not None
