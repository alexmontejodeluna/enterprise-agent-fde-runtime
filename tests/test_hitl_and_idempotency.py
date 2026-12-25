"""Transactional HITL pause/approve/commit & SHA-256 idempotency tests."""

from __future__ import annotations

from pathlib import Path

from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.runtime.orchestrator import AgentRuntime


def test_refund_over_150_pauses_then_commits_on_approval(tmp_path: Path) -> None:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    rt = AgentRuntime(db, tmp_path / "traces.sqlite")
    tr = rt.run_turn("Solicito reembolso de 249 euros del pedido ORD-9001", customer_id="CUST-101")
    assert tr["status"] == "HITL_PAUSED"
    assert tr["hitl_approval_id"] is not None
    assert db.summary()["refunds_committed"] == 0

    res = rt.resume_hitl_approval(tr["hitl_approval_id"], "APPROVED", "OK supervisor")
    assert res["committed_result"]["ok"] is True
    assert db.summary()["refunds_committed"] == 1


def test_idempotent_refund_skips_duplicate_retry(tmp_path: Path) -> None:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    rt = AgentRuntime(db, tmp_path / "traces.sqlite")
    r1 = rt.registry.call("issue_refund", {"order_id": "ORD-9002", "customer_id": "CUST-101", "amount_eur": 49.0, "reason": "dup", "idempotency_key": "same-key-1"})
    r2 = rt.registry.call("issue_refund", {"order_id": "ORD-9002", "customer_id": "CUST-101", "amount_eur": 49.0, "reason": "dup", "idempotency_key": "same-key-1"})
    assert r1["ok"] and not r1["duplicate_skipped"]
    assert r2["ok"] and r2["duplicate_skipped"]
    assert db.summary()["refunds_committed"] == 1


def test_loop_circuit_breaker_escalates_cleanly(tmp_path: Path) -> None:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    rt = AgentRuntime(db, tmp_path / "traces.sqlite")
    tr = rt.run_turn(
        "Reintenta indefinidamente",
        customer_id="CUST-102",
        hint={"steps": [{"tool": "get_order_details", "args": {"order_id": "ORD-0000"}} for _ in range(5)]},
    )
    assert tr["status"] == "ESCALATED"
    assert "CIRCUIT_BREAKER_DUPLICATE_CALL" in tr["guardrail_blocks"]
