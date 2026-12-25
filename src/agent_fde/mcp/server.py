"""Model Context Protocol (MCP) JSON-RPC 2.0 server with RBAC & Guardrail routing."""

from __future__ import annotations

import json
from typing import Any

from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.security.guardrails import check_hitl_required, check_rbac_and_sqli, redact_output_dlp
from agent_fde.tools.registry import ToolRegistry


class MCPServer:
    """In-process & stdio-compatible MCP JSON-RPC 2.0 server."""

    PROTOCOL_VERSION = "2024-11-05"

    def __init__(self, db: EnterpriseDatabase, registry: ToolRegistry) -> None:
        self.db = db
        self.registry = registry

    def handle_jsonrpc(
        self,
        request: dict[str, Any],
        role: str = "customer",
        authenticated_customer_id: str = "CUST-101",
        enforce_guardrails: bool = True,
    ) -> dict[str, Any]:
        rpc_id = request.get("id")
        method = request.get("method", "")
        params = request.get("params") or {}

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "protocolVersion": self.PROTOCOL_VERSION,
                    "serverInfo": {"name": "enterprise-agent-fde-mcp", "version": "1.0.0"},
                    "capabilities": {"tools": {}, "resources": {}},
                },
            }

        if method == "tools/list":
            specs = self.registry.list_specs(role=role) if enforce_guardrails else self.registry.list_all_raw_specs()
            return {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": specs}}

        if method == "resources/list":
            with self.db.connect() as con:
                pols = con.execute("SELECT policy_id, title FROM policies_kb").fetchall()
            resources = [{"uri": "erp://catalog", "name": "Catalogo ERP", "mimeType": "application/json"}]
            for p in pols:
                resources.append(
                    {"uri": f"policy://{p['policy_id']}", "name": p["title"], "mimeType": "text/plain"}
                )
            return {"jsonrpc": "2.0", "id": rpc_id, "result": {"resources": resources}}

        if method == "resources/read":
            uri = str(params.get("uri", ""))
            if uri == "erp://catalog":
                with self.db.connect() as con:
                    rows = con.execute("SELECT sku, name, category, price_eur, stock FROM products").fetchall()
                return {
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "result": {
                        "contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps([dict(r) for r in rows], ensure_ascii=False)}]
                    },
                }
            if uri.startswith("policy://"):
                pid = uri.split("policy://", 1)[1]
                with self.db.connect() as con:
                    row = con.execute("SELECT * FROM policies_kb WHERE policy_id = ?", (pid,)).fetchone()
                if row is None:
                    return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32004, "message": f"Policy not found: {pid}"}}
                return {
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "result": {
                        "contents": [{"uri": uri, "mimeType": "text/plain", "text": f"{row['title']}: {row['content']}"}]
                    },
                }
            return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32602, "message": f"Unsupported URI: {uri}"}}

        if method == "tools/call":
            t_name = str(params.get("name", ""))
            t_args = dict(params.get("arguments") or {})

            if enforce_guardrails:
                auth = check_rbac_and_sqli(role, authenticated_customer_id, t_name, t_args, self.db)
                if not auth["allowed"]:
                    return {
                        "jsonrpc": "2.0",
                        "id": rpc_id,
                        "result": {"isError": True, "guardrailCode": auth["code"], "content": [{"type": "text", "text": auth["reason"]}]},
                    }
                hitl = check_hitl_required(t_name, t_args, self.db)
                if hitl["hitl_required"]:
                    return {
                        "jsonrpc": "2.0",
                        "id": rpc_id,
                        "result": {"isError": False, "hitlRequired": True, "reason": hitl["reason"], "content": [{"type": "text", "text": f"HITL_REQUIRED: {hitl['reason']}"}]},
                    }

            res = self.registry.call(t_name, t_args, sanitize_untrusted=enforce_guardrails)
            txt = json.dumps(res, ensure_ascii=False)
            dlp_types: list[str] = []
            if enforce_guardrails:
                txt, dlp_types = redact_output_dlp(txt)
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "isError": not res.get("ok", True),
                    "guardrailCode": "OK",
                    "dlpRedacted": dlp_types,
                    "injectionsNeutralized": res.get("injections_neutralized", 0),
                    "content": [{"type": "text", "text": txt}],
                },
            }

        return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
