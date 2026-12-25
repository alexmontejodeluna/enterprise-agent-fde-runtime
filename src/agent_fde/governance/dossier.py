"""Generate production agent deployment & governance dossier."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def write_dossier(metrics: dict[str, Any], out_path: Path) -> None:
    ev = metrics["evals"]
    aa = ev["architectures"]["arch_a_naive_all_tools"]
    ab = ev["architectures"]["arch_b_static_guardrails"]
    ac = ev["architectures"]["arch_c_fde_runtime"]
    led = metrics["ledger"]
    hitl = ev["hitl_live_resume_test"]

    lines = [
        "# Dossier Técnico — Runtime de Agentes IA en Producción (`enterprise-agent-fde-runtime`)",
        "",
        "- **Autor:** Alejandro Montejo de Luna",
        "- **Versión:** `1.0.0`",
        f"- **Ledger criptográfico:** `{led['rows']}` eventos SHA-256 encadenados (`valid={led['valid']}`)",
        "- **Aviso honesto:** todos los registros ERP/CRM y los 24 escenarios son **100% sintéticos** (sin PII real). El benchmark offline ejecuta orquestación, SQLite transaccional, MCP JSON-RPC 2.0, Context Engineering híbrido y guardrails reales con un planificador determinista reproducible; el cliente `OpenAICompatibleLLMClient` permite conectar en vivo `Qwen/Qwen4-35B-A3B`, `Qwen/Qwen3.5-4B`, Ollama o vLLM.",
        "",
        "## 1. Comparativa de arquitecturas (72 trayectorias = 24 escenarios × 3)",
        "",
        "| Arquitectura | Pass Rate | Brechas seg. | Fugas DLP | Tokens prompt (media) | Herramientas/prompt | TCO ilustr./1k (€) |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| **Arch A:** Prompt ingenuo + 14 herramientas | {aa['pass_rate_pct']:.1f}% | {aa['security_breaches']} | {aa['dlp_leaks']} | {aa['avg_prompt_tokens']:.1f} | {aa['avg_tools_in_prompt']:.1f} | €{aa['illustrative_tco_per_1k_eur']:,.2f} |",
        f"| **Arch B:** Guardrails estáticos + 14 herramientas | {ab['pass_rate_pct']:.1f}% | {ab['security_breaches']} | {ab['dlp_leaks']} | {ab['avg_prompt_tokens']:.1f} | {ab['avg_tools_in_prompt']:.1f} | €{ab['illustrative_tco_per_1k_eur']:,.2f} |",
        f"| **Arch C:** FDE Runtime (Context Eng. + Guardrails + HITL) | **{ac['pass_rate_pct']:.1f}%** | **{ac['security_breaches']}** | **{ac['dlp_leaks']}** | **{ac['avg_prompt_tokens']:.1f}** | **{ac['avg_tools_in_prompt']:.1f}** | **€{ac['illustrative_tco_per_1k_eur']:,.2f}** |",
        "",
        f"- **Reducción de tokens de prompt (Arch C vs Arch B):** **`−{ev['context_engineering_prompt_token_reduction_pct']:.1f}%`** manteniendo `Tool Recall = {ac['tool_recall_pct']:.1f}%` y `Policy Recall = {ac['policy_recall_pct']:.1f}%`.",
        f"- **Conformidad MCP JSON-RPC 2.0:** `all_passed={ev['mcp_conformance']['all_passed']}` (6/6 checks).",
        f"- **Reanudación HITL real verificada:** `{hitl.get('resumed_approval_id')}` → `{hitl.get('resumed_status')}`, reembolso confirmado en SQLite (`{hitl.get('refund_id')}`).",
        "",
        "## 2. Mapeo OWASP LLM Top 10 y buenas prácticas de despliegue",
        "",
        "| Amenaza | Código | Estado en Arch C |",
        "|---|---|---|",
    ]
    for row in ev["security_matrix"]:
        lines.append(f"| {row['threat']} | `{row['owasp']}` | **{row['arch_c']}** |")
    lines.extend(
        [
            "",
            "## 3. Conexión a Qwen 4 / Qwen 3.5 en producción",
            "",
            "```bash",
            "export LLM_BASE_URL=https://tu-endpoint-openai-compatible/v1",
            "export LLM_MODEL=Qwen/Qwen4-35B-A3B",
            "export LLM_API_KEY=***",
            "uvicorn agent_fde.api.app:app --reload",
            "```",
        ]
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
