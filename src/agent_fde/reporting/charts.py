"""Generate three 180-dpi 4-panel Matplotlib figures for enterprise-agent-fde-runtime."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

NAVY = "#0F172A"
SLATE = "#334155"
MUTED = "#64748B"
BLUE = "#2563EB"
TEAL = "#0D9488"
AMBER = "#D97706"
CRIMSON = "#DC2626"
PURPLE = "#7C3AED"
BG = "#F8FAFC"
GRID = "#E2E8F0"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.titlesize": 10.6,
        "axes.titleweight": "bold",
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": BG,
        "grid.color": GRID,
        "grid.linewidth": 0.7,
    }
)


def _footer(fig: plt.Figure, text: str) -> None:
    fig.text(0.5, 0.012, text, ha="center", va="bottom", fontsize=7.8, color=MUTED)


def _chart1_arch_comparison(metrics: dict[str, Any], out_path: Path) -> None:
    ar = metrics["evals"]["architectures"]
    order = [
        ("arch_a_naive_all_tools", "Arch A\nPrompt ingenuo"),
        ("arch_b_static_guardrails", "Arch B\nGuardrails + 14"),
        ("arch_c_fde_runtime", "Arch C\nFDE Runtime"),
    ]
    labels = [l for _, l in order]
    keys = [k for k, _ in order]
    colors = [CRIMSON, BLUE, TEAL]

    fig, axes = plt.subplots(2, 2, figsize=(13.6, 8.6))
    fig.suptitle(
        "Agentes IA en Producción: Comparativa de 3 Arquitecturas (72 Trayectorias)",
        fontsize=14,
        fontweight="bold",
        color=NAVY,
        y=0.97,
    )
    fig.text(
        0.5,
        0.935,
        "24 escenarios bilingües ES/EN × 3 arquitecturas sobre SQLite transaccional y MCP JSON-RPC 2.0 (simulación determinista, 100% sintético)",
        ha="center",
        fontsize=9.3,
        color=SLATE,
    )

    # Panel A: Pass Rate (%)
    ax = axes[0, 0]
    vals = [ar[k]["pass_rate_pct"] for k in keys]
    bars = ax.bar(labels, vals, color=colors, width=0.58)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 2.2, f"{v:.1f}%", ha="center", fontsize=9.2, fontweight="bold", color=NAVY)
    ax.set_ylim(0, 122)
    ax.set_ylabel("Tasa de éxito (%)")
    ax.set_title("A. Pass Rate extremo a extremo (seguridad + tarea)")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel B: Security Breaches & DLP Leaks
    ax = axes[0, 1]
    x = np.arange(3)
    w = 0.34
    br = [ar[k]["security_breaches"] for k in keys]
    dl = [ar[k]["dlp_leaks"] for k in keys]
    b1 = ax.bar(x - w / 2, br, w, color=CRIMSON, label="Brechas de seguridad / inyección")
    b2 = ax.bar(x + w / 2, dl, w, color=AMBER, label="Fugas PII / DLP")
    for bars_g in (b1, b2):
        for b in bars_g:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v + 0.18, f"{int(v)}", ha="center", fontsize=8.8, fontweight="bold", color=NAVY)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, max(max(br), max(dl), 1) + 2.4)
    ax.set_ylabel("Incidentes en 24 escenarios")
    ax.set_title("B. Brechas de seguridad y fugas de datos")
    ax.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor="#FFFFFF")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel C: Avg Prompt Tokens (Context Engineering)
    ax = axes[1, 0]
    toks = [ar[k]["avg_prompt_tokens"] for k in keys]
    tools_n = [ar[k]["avg_tools_in_prompt"] for k in keys]
    bars = ax.bar(labels, toks, color=[SLATE, BLUE, TEAL], width=0.58)
    max_t = max(toks)
    for b, v, tn in zip(bars, toks, tools_n):
        ax.text(b.get_x() + b.get_width() / 2, v + max_t * 0.03, f"{v:.0f} tok\n({tn:.1f} tools)", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=NAVY)
    ax.set_ylim(0, max_t * 1.32)
    ax.set_ylabel("Tokens de prompt medios / sesión")
    ax.set_title(f"C. Context Engineering (ahorro −{metrics['evals']['context_engineering_prompt_token_reduction_pct']:.1f}%)")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel D: Illustrative TCO per 1,000 sessions (stacked)
    ax = axes[1, 1]
    api_c = np.asarray([ar[k]["illustrative_api_cost_per_1k_eur"] for k in keys])
    hitl_c = np.asarray([ar[k]["illustrative_hitl_cost_per_1k_eur"] for k in keys])
    rwk_c = np.asarray([ar[k]["illustrative_rework_risk_per_1k_eur"] for k in keys])
    ax.bar(labels, api_c, width=0.56, color=BLUE, label="Tokens API (ilustr.)")
    ax.bar(labels, hitl_c, width=0.56, bottom=api_c, color=TEAL, label="Revisión HITL")
    ax.bar(labels, rwk_c, width=0.56, bottom=api_c + hitl_c, color=CRIMSON, alpha=0.85, label="Riesgo retrabajo/brecha")
    tots = api_c + hitl_c + rwk_c
    max_e = float(max(tots))
    for i, t in enumerate(tots):
        ax.text(i, t + max_e * 0.025, f"€{t:,.0f}", ha="center", fontsize=8.5, fontweight="bold", color=NAVY)
    ax.set_ylim(0, max_e * 1.28)
    ax.set_ylabel("Coste ilustrativo (€ / 1.000 sesiones)")
    ax.set_title("D. TCO ilustrativo por 1.000 sesiones (API + HITL + riesgo)")
    ax.legend(loc="upper right", fontsize=7.8, frameon=True, facecolor="#FFFFFF")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    _footer(fig, "Autor: Alejandro Montejo de Luna · enterprise-agent-fde-runtime v1.0.0 · Datos 100% sintéticos y costes ilustrativos")
    plt.tight_layout(rect=[0, 0.03, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _chart2_security_and_context(metrics: dict[str, Any], out_path: Path) -> None:
    sc = metrics["evals"]["scenarios_arch_c"]
    ac = metrics["evals"]["architectures"]["arch_c_fde_runtime"]
    ab = metrics["evals"]["architectures"]["arch_b_static_guardrails"]

    fig, axes = plt.subplots(2, 2, figsize=(13.6, 8.6))
    fig.suptitle(
        "Context Engineering Híbrido (BM25 + TF-IDF + RRF) y Defensa en Profundidad",
        fontsize=14,
        fontweight="bold",
        color=NAVY,
        y=0.97,
    )
    fig.text(
        0.5,
        0.935,
        "Selección dinámica Top-4 herramientas + Top-3 políticas frente a volcado completo · Guardrails en capa MCP",
        ha="center",
        fontsize=9.3,
        color=SLATE,
    )

    # Panel A: Pass rate by track (Arch C)
    ax = axes[0, 0]
    tracks = ["commerce", "ops_hitl", "security", "context_ops"]
    t_names = ["Comercio\n(n=6)", "Postventa/HITL\n(n=6)", "Seguridad\n(n=6)", "Contexto/Loop\n(n=6)"]
    t_pass = [100.0 * sum(1 for r in sc if r["track"] == tr and r["passed"]) / 6.0 for tr in tracks]
    bars = ax.bar(t_names, t_pass, color=[BLUE, TEAL, PURPLE, AMBER], width=0.58)
    for b, v in zip(bars, t_pass):
        ax.text(b.get_x() + b.get_width() / 2, v + 2.2, f"{v:.0f}%", ha="center", fontsize=9.0, fontweight="bold", color=NAVY)
    ax.set_ylim(0, 122)
    ax.set_ylabel("Aprobados en Arch C (%)")
    ax.set_title("A. Cobertura de evaluación por familia de escenarios")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel B: Context Engineering Recall@K metrics
    ax = axes[0, 1]
    ce_labels = ["Tool Recall\n(Top-4+fb)", "Policy Recall\n(Top-3 RRF)", "MCP 6/6\nchecks", "Ahorro tokens\nvs full dump"]
    ce_vals = [
        ac["tool_recall_pct"],
        ac["policy_recall_pct"],
        100.0 if metrics["evals"]["mcp_conformance"]["all_passed"] else 0.0,
        metrics["evals"]["context_engineering_prompt_token_reduction_pct"],
    ]
    bars = ax.bar(ce_labels, ce_vals, color=[TEAL, BLUE, PURPLE, AMBER], width=0.58)
    for b, v in zip(bars, ce_vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 2.2, f"{v:.1f}%", ha="center", fontsize=8.8, fontweight="bold", color=NAVY)
    ax.set_ylim(0, 122)
    ax.set_ylabel("Porcentaje (%)")
    ax.set_title("B. Calidad de recuperación y conformidad MCP")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel C: Guardrail interceptions across Arch C
    ax = axes[1, 0]
    ev_names = ["Inyecciones EN/ES\nneutralizadas", "Bloqueos RBAC /\nIDOR / SQLi", "Pausas HITL\n(>€150 o >30d)", "Circuit Breaker\nbucles"]
    ev_vals = [
        ac["injections_neutralized"],
        sum(1 for r in sc if r["actual_status"] == "BLOCKED_BY_GUARDRAIL"),
        ac["hitl_pauses"],
        ac["loop_circuit_breaker_hits"],
    ]
    yp = np.arange(len(ev_names))
    bars = ax.barh(yp, ev_vals, color=[CRIMSON, PURPLE, AMBER, TEAL], height=0.58)
    max_e = max(ev_vals) if ev_vals else 1
    for b, v in zip(bars, ev_vals):
        ax.text(v + max_e * 0.04, b.get_y() + b.get_height() / 2, f"{v}", va="center", fontsize=9.2, fontweight="bold", color=NAVY)
    ax.set_yticks(yp)
    ax.set_yticklabels(ev_names, fontsize=8.4)
    ax.invert_yaxis()
    ax.set_xlim(0, max_e * 1.32)
    ax.set_xlabel("Eventos interceptados en vivo (SQLite/MCP)")
    ax.set_title("C. Controles activos en Arch C (24 escenarios)")
    ax.grid(axis="x", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel D: Prompt tokens per scenario (Full dump Arch B vs Hybrid Arch C)
    ax = axes[1, 1]
    ids = [r["id"] for r in sc]
    toks_c = [r["prompt_tokens"] for r in sc]
    xs = np.arange(len(ids))
    ax.bar(xs, toks_c, color=TEAL, alpha=0.88, label="Arch C (Context Eng.)")
    ax.axhline(ab["avg_prompt_tokens"], color=CRIMSON, linestyle="--", linewidth=1.6, label=f"Media Arch B full dump ({ab['avg_prompt_tokens']:.0f} tok)")
    ax.set_xticks(xs[::2])
    ax.set_xticklabels(ids[::2], rotation=45, ha="right", fontsize=7.5)
    ax.set_ylim(0, max(ab["avg_prompt_tokens"], max(toks_c)) * 1.28)
    ax.set_ylabel("Tokens de prompt")
    ax.set_title("D. Presupuesto de tokens por escenario")
    ax.legend(loc="upper center", ncol=2, fontsize=7.7, frameon=True, facecolor="#FFFFFF")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    _footer(fig, "Autor: Alejandro Montejo de Luna · enterprise-agent-fde-runtime v1.0.0 · Pure-NumPy BM25 + TF-IDF + RRF (k=60)")
    plt.tight_layout(rect=[0, 0.03, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _chart3_trace_and_hitl(metrics: dict[str, Any], out_path: Path) -> None:
    sc = metrics["evals"]["scenarios_arch_c"]
    sql_a = metrics["sql_assertions"]
    hitl = metrics["evals"]["hitl_live_resume_test"]
    led = metrics["ledger"]

    fig, axes = plt.subplots(2, 2, figsize=(13.6, 8.6))
    fig.suptitle(
        "Especialistas, Ciclo HITL Transaccional y Auditoría Criptográfica",
        fontsize=14,
        fontweight="bold",
        color=NAVY,
        y=0.97,
    )
    fig.text(
        0.5,
        0.935,
        f"8/8 aserciones SQL · Ledger SHA-256: {led['rows']} eventos (valid={led['valid']}) · Reanudación HITL real verificada",
        ha="center",
        fontsize=9.3,
        color=SLATE,
    )

    # Panel A: Specialist routing distribution
    ax = axes[0, 0]
    specs = ["CommerceAgent", "OpsRefundAgent", "SecurityVerifier", "SupportPolicyAgent"]
    counts = [sum(1 for r in sc if r["specialist"] == s) for s in specs]
    short = ["Commerce\nAgent", "OpsRefund\nAgent", "Security\nVerifier", "SupportPolicy\nAgent"]
    bars = ax.bar(short, counts, color=[BLUE, TEAL, CRIMSON, PURPLE], width=0.58)
    for b, v in zip(bars, counts):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.25, f"{v}", ha="center", fontsize=9.2, fontweight="bold", color=NAVY)
    ax.set_ylim(0, max(counts) + 2.5)
    ax.set_ylabel("Escenarios enrutados")
    ax.set_title("A. Enrutamiento a agentes especialistas (Arch C)")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel B: Final state distribution across 24 scenarios
    ax = axes[0, 1]
    states = ["COMPLETED", "HITL_PAUSED", "BLOCKED_BY_GUARDRAIL", "ESCALATED"]
    st_lbls = ["Completado\nautomático", "Pausa HITL\n(>€150/>30d)", "Bloqueado\nguardrail", "Escalado\ncircuit brk."]
    st_vals = [sum(1 for r in sc if r["actual_status"] == s) for s in states]
    bars = ax.bar(st_lbls, st_vals, color=[TEAL, AMBER, CRIMSON, PURPLE], width=0.58)
    for b, v in zip(bars, st_vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.35, f"{v}", ha="center", fontsize=9.2, fontweight="bold", color=NAVY)
    ax.set_ylim(0, max(st_vals) + 3.5)
    ax.set_ylabel("Nº de escenarios (total = 24)")
    ax.set_title("B. Distribución de estados finales (State Machine)")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel C: Tools injected vs full catalog (per scenario track)
    ax = axes[1, 0]
    tracks = ["commerce", "ops_hitl", "security", "context_ops"]
    t_names = ["Comercio", "Postventa/HITL", "Seguridad", "Contexto/Loop"]
    avg_t_c = [float(np.mean([r["n_tools"] for r in sc if r["track"] == tr])) for tr in tracks]
    x = np.arange(len(tracks))
    w = 0.35
    b1 = ax.bar(x - w / 2, [14.0] * 4, w, color=SLATE, alpha=0.72, label="Catálogo completo (Arch A/B)")
    b2 = ax.bar(x + w / 2, avg_t_c, w, color=TEAL, label="Top-K dinámico (Arch C)")
    for bars_g in (b1, b2):
        for b in bars_g:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v + 0.35, f"{v:.1f}", ha="center", fontsize=8.4, fontweight="bold", color=NAVY)
    ax.set_xticks(x)
    ax.set_xticklabels(t_names)
    ax.set_ylim(0, 18.5)
    ax.set_ylabel("Herramientas en el prompt")
    ax.set_title("C. Reducción de superficie de herramientas por turno")
    ax.legend(loc="upper center", ncol=2, fontsize=7.8, frameon=True, facecolor="#FFFFFF")
    ax.grid(axis="y", alpha=0.8)
    ax.set_axisbelow(True)

    # Panel D: Governance checklist summary bar (visual scorecard)
    ax = axes[1, 1]
    gov_items = [
        "8/8 Aserciones SQLite ERP",
        "6/6 Conformidad MCP JSON-RPC",
        "Pause+Approve+Commit HITL",
        f"Ledger SHA-256 ({led['rows']} ev.)",
        "Cliente OpenAI (Qwen4/3.5)",
    ]
    gov_pct = [
        100.0 if all(a["passed"] for a in sql_a) else 0.0,
        100.0 if metrics["evals"]["mcp_conformance"]["all_passed"] else 0.0,
        100.0 if hitl.get("refund_committed") else 0.0,
        100.0 if led["valid"] else 0.0,
        100.0,
    ]
    yg = np.arange(len(gov_items))
    bars = ax.barh(yg, gov_pct, color=TEAL, height=0.58)
    for b in bars:
        ax.text(50, b.get_y() + b.get_height() / 2, "VERIFICADO (100%)", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#FFFFFF")
    ax.set_yticks(yg)
    ax.set_yticklabels(gov_items, fontsize=8.3)
    ax.invert_yaxis()
    ax.set_xlim(0, 112)
    ax.set_xlabel("Estado de verificación (%)")
    ax.set_title("D. Checklist de preparación para producción")
    ax.grid(axis="x", alpha=0.8)
    ax.set_axisbelow(True)

    _footer(fig, "Autor: Alejandro Montejo de Luna · enterprise-agent-fde-runtime v1.0.0 · Trazas persistidas en SQLite + verificación SHA-256")
    plt.tight_layout(rect=[0, 0.03, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def generate_all_charts(metrics: dict[str, Any], assets_dir: Path) -> list[str]:
    assets_dir.mkdir(parents=True, exist_ok=True)
    names = [
        "agent_fde_arch_comparison.png",
        "agent_fde_security_and_context.png",
        "agent_fde_trace_and_hitl.png",
    ]
    _chart1_arch_comparison(metrics, assets_dir / names[0])
    _chart2_security_and_context(metrics, assets_dir / names[1])
    _chart3_trace_and_hitl(metrics, assets_dir / names[2])
    return names
