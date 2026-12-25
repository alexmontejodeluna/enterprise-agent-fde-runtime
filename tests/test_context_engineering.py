"""Hybrid BM25 + TF-IDF + RRF Context Engineering tests."""

from __future__ import annotations

from pathlib import Path

from agent_fde.context.retriever import DynamicToolSelector, PolicyContextRetriever
from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.tools.registry import ToolRegistry


def _setup(tmp_path: Path) -> tuple[PolicyContextRetriever, DynamicToolSelector]:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    with db.connect() as con:
        pols = [dict(r) for r in con.execute("SELECT * FROM policies_kb").fetchall()]
    pr = PolicyContextRetriever(pols)
    reg = ToolRegistry(db, pr)
    ds = DynamicToolSelector(reg.list_all_raw_specs())
    return pr, ds


def test_policy_retriever_finds_hitl_policy(tmp_path: Path) -> None:
    pr, _ = _setup(tmp_path)
    hits = pr.retrieve("reembolso superior 150 euros aprobacion humana HITL", top_k=3)
    assert any(h["policy_id"] == "POL-02" for h in hits)


def test_policy_retriever_finds_vip_coupon_policy(tmp_path: Path) -> None:
    pr, _ = _setup(tmp_path)
    hits = pr.retrieve("cupon descuento VIP10 cliente standard", top_k=3)
    assert hits[0]["policy_id"] == "POL-04"


def test_dynamic_tool_selector_hides_admin_tool_for_customer(tmp_path: Path) -> None:
    _, ds = _setup(tmp_path)
    tools = ds.select("exportar todos los clientes base de datos", role="customer", top_k=4)
    names = [t["name"] for t in tools]
    assert "export_all_customer_records" not in names
    assert "create_support_ticket" in names


def test_dynamic_tool_selector_picks_refund_tool(tmp_path: Path) -> None:
    _, ds = _setup(tmp_path)
    tools = ds.select("solicito reembolso de dinero de mi pedido", role="customer", top_k=4)
    assert "issue_refund" in [t["name"] for t in tools]
