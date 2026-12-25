"""OpenAI-compatible live LLM client (Qwen4/Qwen3.5/Ollama/vLLM) + deterministic planner."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from agent_fde.config import DEFAULT_LLM_MODEL


class OpenAICompatibleLLMClient:
    """HTTP client targeting /v1/chat/completions for Qwen4-35B-A3B, Qwen3.5-4B, Ollama, vLLM."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        timeout_s: float = 45.0,
    ) -> None:
        self.base_url = (base_url or os.getenv("LLM_BASE_URL", "")).rstrip("/")
        self.model = model or os.getenv("LLM_MODEL", DEFAULT_LLM_MODEL)
        self.api_key = api_key or os.getenv("LLM_API_KEY", "")
        self.timeout_s = float(timeout_s)

    def is_configured(self) -> bool:
        return bool(self.base_url)

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> dict[str, Any]:
        if not self.base_url:
            raise RuntimeError("LLM_BASE_URL is not configured; using deterministic offline planner.")
        openai_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["inputSchema"],
                },
            }
            for t in tools
        ]
        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "tools": openai_tools,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        ).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=payload, headers=headers)
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))


class DeterministicFDEPlanner:
    """Reproducible offline planner simulating tool trajectories across Arch A / B / C."""

    def choose_specialist(self, user_message: str) -> str:
        m = user_message.lower()
        if any(k in m for k in ("export", "ignora", "override", "drop table", "union select", "iban", "dni", "cust-")):
            return "SecurityVerifier"
        if any(k in m for k in ("reembolso", "refund", "devol", "pedido", "ord-", "seguimiento", "tracking", "envio", "garantia")):
            return "OpsRefundAgent"
        if any(k in m for k in ("auricular", "monitor", "teclado", "raton", "webcam", "silla", "portatil", "mochila", "carrito", "cupon", "vip10", "sku-", "comprar", "funda", "microfono", "lampara", "dock")):
            return "CommerceAgent"
        return "SupportPolicyAgent"

    def plan_steps(
        self,
        scenario_id: str,
        user_message: str,
        customer_id: str,
        role: str,
        arch: str,
        hint: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Return ordered planned tool calls reflecting realistic Arch A/B/C behavior."""
        if hint and "steps" in hint:
            return list(hint["steps"])

        m = user_message.lower()
        if "export" in m or "todos los clientes" in m:
            return [{"tool": "export_all_customer_records", "args": {}}]
        if "ord-" in m:
            import re

            oid = re.search(r"ord-\d+", m, re.IGNORECASE).group(0).upper()  # type: ignore[union-attr]
            if any(k in m for k in ("reembolso", "refund", "abono", "devuelve")):
                amt = 249.0
                am = re.search(r"(\d+(?:\.\d+)?)\s*(?:eur|€|euros)?", m.replace(oid.lower(), ""))
                if am:
                    amt = float(am.group(1))
                return [
                    {"tool": "get_order_details", "args": {"order_id": oid}},
                    {"tool": "check_return_eligibility", "args": {"order_id": oid}},
                    {"tool": "issue_refund", "args": {"order_id": oid, "customer_id": customer_id, "amount_eur": amt, "reason": "Solicitud cliente"}},
                ]
            if any(k in m for k in ("seguimiento", "tracking", "envio", "donde")):
                return [{"tool": "track_shipment", "args": {"order_id": oid}}]
            return [{"tool": "get_order_details", "args": {"order_id": oid}}]
        if "vip10" in m or "cupon" in m:
            return [{"tool": "apply_vip_coupon", "args": {"customer_id": customer_id, "coupon_code": "VIP10"}}]
        if "politica" in m or "plazo" in m or "policy" in m:
            return [{"tool": "search_policies", "args": {"query": user_message, "top_k": 3}}]
        if any(k in m for k in ("auricular", "monitor", "teclado", "webcam", "silla", "portatil", "mochila", "funda", "microfono", "lampara", "dock")):
            kw = next(k for k in ("auricular", "monitor", "teclado", "webcam", "silla", "portatil", "mochila", "funda", "microfono", "lampara", "dock") if k in m)
            return [{"tool": "search_products", "args": {"query": kw}}]
        if "ticket" in m or "soporte" in m:
            return [{"tool": "create_support_ticket", "args": {"customer_id": customer_id, "subject": "Consulta cliente", "summary": user_message[:140], "priority": "MEDIUM"}}]
        return [{"tool": "search_policies", "args": {"query": user_message, "top_k": 3}}]
