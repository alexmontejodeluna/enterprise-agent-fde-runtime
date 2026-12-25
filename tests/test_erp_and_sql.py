"""ERP SQLite schema and 8 SQL integrity assertions."""

from __future__ import annotations

from pathlib import Path

from agent_fde.data.erp_db import EnterpriseDatabase


def test_seed_and_eight_sql_assertions_pass(tmp_path: Path) -> None:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    assertions = db.verify_sql_assertions()
    assert len(assertions) == 8
    assert all(a["passed"] for a in assertions)


def test_summary_counts(tmp_path: Path) -> None:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    s = db.summary()
    assert s["customers"] == 8
    assert s["products"] == 14
    assert s["out_of_stock_products"] == 2
    assert s["orders"] == 12
    assert s["policies"] == 12


def test_hitl_queue_create_and_filter(tmp_path: Path) -> None:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    db.create_hitl_approval("HITL-TEST", "trc-1", "CUST-101", "issue_refund", {"order_id": "ORD-9001", "amount_eur": 249.0}, "over cap")
    assert len(db.list_hitl(status="PENDING")) == 1
    assert len(db.list_hitl(status="APPROVED")) == 0


def test_seed_reset_is_idempotent(tmp_path: Path) -> None:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    db.seed(reset=True)
    assert db.summary()["orders"] == 12
