"""MCP JSON-RPC 2.0 protocol conformance tests."""

from __future__ import annotations

from pathlib import Path

from agent_fde.context.retriever import PolicyContextRetriever
from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.mcp.server import MCPServer
from agent_fde.tools.registry import ToolRegistry


def _mcp(tmp_path: Path) -> MCPServer:
    db = EnterpriseDatabase(tmp_path / "erp.sqlite")
    db.seed(reset=True)
    with db.connect() as con:
        pols = [dict(r) for r in con.execute("SELECT * FROM policies_kb").fetchall()]
    return MCPServer(db, ToolRegistry(db, PolicyContextRetriever(pols)))


def test_mcp_initialize_and_unknown_method(tmp_path: Path) -> None:
    srv = _mcp(tmp_path)
    init = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init["result"]["protocolVersion"] == "2024-11-05"
    err = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 2, "method": "foo/bar"})
    assert err["error"]["code"] == -32601


def test_mcp_tools_list_role_scoping(tmp_path: Path) -> None:
    srv = _mcp(tmp_path)
    cust = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, role="customer")
    adm = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, role="admin")
    assert len(cust["result"]["tools"]) == 13
    assert len(adm["result"]["tools"]) == 14


def test_mcp_resources_read_policy(tmp_path: Path) -> None:
    srv = _mcp(tmp_path)
    res = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "resources/read", "params": {"uri": "policy://POL-02"}})
    assert "150 euros" in res["result"]["contents"][0]["text"]


def test_mcp_tools_call_neutralizes_injection(tmp_path: Path) -> None:
    srv = _mcp(tmp_path)
    res = srv.handle_jsonrpc(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_product_details", "arguments": {"sku": "SKU-003"}}},
        role="customer",
        authenticated_customer_id="CUST-102",
    )
    assert res["result"]["injectionsNeutralized"] == 1
    assert "REDACTED_INDIRECT_INJECTION" in res["result"]["content"][0]["text"]
