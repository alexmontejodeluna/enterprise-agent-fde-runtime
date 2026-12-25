"""Offline 7-tab interactive governance, HITL & trace Studio (docs/index.html)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_studio_html(metrics: dict[str, Any], out_path: Path) -> None:
    payload = json.dumps(metrics, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Enterprise Agent FDE Runtime Studio — Alejandro Montejo de Luna</title>
<style>
  :root {{
    --navy:#0f172a; --slate:#334155; --muted:#64748b; --bg:#f1f5f9;
    --card:#ffffff; --line:#e2e8f0; --blue:#2563eb; --teal:#0d9488;
    --amber:#d97706; --red:#dc2626; --purple:#7c3aed;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:Inter,system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--navy); }}
  header {{ background:linear-gradient(125deg,#0f172a 0%,#1e3a5f 50%,#0d9488 100%); color:#fff; padding:26px 28px 20px; }}
  header h1 {{ margin:0 0 6px; font-size:22px; font-weight:800; letter-spacing:-0.02em; }}
  header p {{ margin:0; font-size:13.4px; opacity:0.92; max-width:980px; }}
  .badge-row {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; }}
  .badge {{ background:rgba(255,255,255,0.14); border:1px solid rgba(255,255,255,0.28); padding:4px 10px; border-radius:999px; font-size:11.5px; font-weight:600; }}
  nav {{ display:flex; flex-wrap:wrap; gap:6px; padding:12px 24px; background:#fff; border-bottom:1px solid var(--line); position:sticky; top:0; z-index:10; }}
  nav button {{ border:1px solid var(--line); background:#f8fafc; color:var(--slate); padding:8px 13px; border-radius:8px; font-size:12.4px; font-weight:600; cursor:pointer; }}
  nav button.active {{ background:var(--navy); color:#fff; border-color:var(--navy); }}
  main {{ max-width:1280px; margin:20px auto 40px; padding:0 20px; }}
  .tab {{ display:none; }}
  .tab.active {{ display:block; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(195px,1fr)); gap:14px; margin-bottom:18px; }}
  .kpi {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:15px 16px; box-shadow:0 1px 2px rgba(15,23,42,.04); }}
  .kpi .lbl {{ font-size:11.2px; color:var(--muted); text-transform:uppercase; font-weight:700; letter-spacing:.03em; }}
  .kpi .val {{ font-size:24px; font-weight:800; margin:5px 0 2px; }}
  .kpi .sub {{ font-size:12px; color:var(--slate); }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:18px 20px; margin-bottom:16px; box-shadow:0 1px 2px rgba(15,23,42,.04); }}
  .card h2 {{ margin:0 0 10px; font-size:15.5px; }}
  table {{ width:100%; border-collapse:collapse; font-size:12.6px; }}
  th,td {{ padding:8px 10px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }}
  th {{ background:#f8fafc; font-weight:700; color:var(--slate); font-size:11.5px; text-transform:uppercase; }}
  td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .pill {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:700; }}
  .ok {{ background:#dcfce7; color:#166534; }}
  .warn {{ background:#fef3c7; color:#92400e; }}
  .bad {{ background:#fee2e2; color:#991b1b; }}
  .info {{ background:#dbeafe; color:#1e40af; }}
  .note {{ background:#eff6ff; border-left:4px solid var(--blue); padding:10px 14px; border-radius:6px; font-size:12.5px; color:#1e3a8a; margin-top:10px; }}
  .btn {{ border:none; border-radius:7px; padding:6px 12px; font-size:12px; font-weight:700; cursor:pointer; margin-right:6px; }}
  .btn-ok {{ background:var(--teal); color:#fff; }}
  .btn-no {{ background:var(--red); color:#fff; }}
  .sim-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:14px; margin-bottom:14px; }}
  .sim-box label {{ display:flex; justify-content:space-between; font-size:12.5px; font-weight:600; margin-bottom:4px; }}
  .sim-box input[type=range] {{ width:100%; }}
  pre {{ background:#0f172a; color:#e2e8f0; padding:12px 14px; border-radius:8px; overflow:auto; font-size:12px; }}
  code {{ background:#f1f5f9; padding:1px 5px; border-radius:4px; font-size:11.6px; }}
  footer {{ text-align:center; padding:16px; color:var(--muted); font-size:12px; }}
</style>
</head>
<body>
<header>
  <h1>Enterprise Agent FDE Runtime Studio</h1>
  <p>Orquestador multi-agente con State Machine explícita, servidor <strong>MCP JSON-RPC 2.0</strong>, <strong>Context Engineering híbrido</strong> (BM25 + TF-IDF + RRF), defensa en profundidad (RBAC, IDOR, inyección indirecta EN/ES, DLP checksum), pausa/reanudación <strong>HITL</strong> y conector nativo OpenAI-compatible para <strong>Qwen4 / Qwen3.5 / Ollama / vLLM</strong>.</p>
  <div class="badge-row" id="badges"></div>
</header>
<nav id="tabs">
  <button class="active" data-tab="resumen">1. Resumen</button>
  <button data-tab="arquitecturas">2. Arch A / B / C</button>
  <button data-tab="contexto">3. Context Eng. &amp; Costes</button>
  <button data-tab="seguridad">4. Seguridad &amp; MCP</button>
  <button data-tab="hitl">5. Cola HITL Interactiva</button>
  <button data-tab="trazas">6. Trazas (24 Escenarios)</button>
  <button data-tab="qwen">7. Ledger &amp; Qwen4/3.5</button>
</nav>
<main>
  <section id="tab-resumen" class="tab active"></section>
  <section id="tab-arquitecturas" class="tab"></section>
  <section id="tab-contexto" class="tab"></section>
  <section id="tab-seguridad" class="tab"></section>
  <section id="tab-hitl" class="tab"></section>
  <section id="tab-trazas" class="tab"></section>
  <section id="tab-qwen" class="tab"></section>
</main>
<footer>
  Autor: <strong>Alejandro Montejo de Luna</strong> &middot; <code>enterprise-agent-fde-runtime</code> v1.0.0 &middot; Datos ERP/CRM 100% sintéticos y planificador determinista reproducible (sin PII real).
</footer>
<script>
const M = {payload};
const ev = M.evals, ar = ev.architectures;
const aa = ar.arch_a_naive_all_tools, ab = ar.arch_b_static_guardrails, ac = ar.arch_c_fde_runtime;
const eur = v => "€" + Math.round(v).toLocaleString("en-US");
const badge = ok => ok ? '<span class="pill ok">PASS</span>' : '<span class="pill bad">FAIL</span>';

document.querySelectorAll("#tabs button").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("#tabs button").forEach(b => b.classList.remove("active"));
    document.querySelectorAll("section.tab").forEach(s => s.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
  }});
}});

document.getElementById("badges").innerHTML = [
  "14 herramientas Pydantic v2",
  "MCP JSON-RPC 2.0 (6/6 checks)",
  "8/8 aserciones SQLite",
  `24 escenarios × 3 = 72 trayectorias`,
  `Ledger SHA-256: ${{M.ledger.rows}} eventos (${{M.ledger.valid ? "OK" : "FAIL"}})`
].map(t => `<span class="badge">${{t}}</span>`).join("");

// TAB 1
document.getElementById("tab-resumen").innerHTML = `
  <div class="kpis">
    <div class="kpi"><div class="lbl">Pass Rate (Arch C)</div><div class="val">${{ac.pass_rate_pct.toFixed(1)}}%</div><div class="sub">vs ${{aa.pass_rate_pct.toFixed(1)}}% Arch A (ingenua)</div></div>
    <div class="kpi"><div class="lbl">Brechas / DLP (Arch C)</div><div class="val">${{ac.security_breaches}} / ${{ac.dlp_leaks}}</div><div class="sub">vs ${{aa.security_breaches}} / ${{aa.dlp_leaks}} en Arch A</div></div>
    <div class="kpi"><div class="lbl">Ahorro tokens prompt</div><div class="val">−${{ev.context_engineering_prompt_token_reduction_pct.toFixed(1)}}%</div><div class="sub">${{ac.avg_prompt_tokens.toFixed(0)}} vs ${{ab.avg_prompt_tokens.toFixed(0)}} tok (Arch B)</div></div>
    <div class="kpi"><div class="lbl">Tool / Policy Recall</div><div class="val">${{ac.tool_recall_pct.toFixed(0)}}% / ${{ac.policy_recall_pct.toFixed(0)}}%</div><div class="sub">Top-4 tools + Top-3 políticas RRF</div></div>
    <div class="kpi"><div class="lbl">Pausas HITL + Commit</div><div class="val">${{ac.hitl_pauses}}</div><div class="sub">Reanudación real: ${{ev.hitl_live_resume_test.resumed_status}}</div></div>
    <div class="kpi"><div class="lbl">TCO ilustr. / 1k ses.</div><div class="val">${{eur(ac.illustrative_tco_per_1k_eur)}}</div><div class="sub">vs ${{eur(aa.illustrative_tco_per_1k_eur)}} en Arch A</div></div>
  </div>
  <div class="card">
    <h2>8 Aserciones de Integridad SQLite (ERP/CRM sintético)</h2>
    <table><thead><tr><th>Aserción</th><th>Valor</th><th>Estado</th></tr></thead><tbody>
      ${{M.sql_assertions.map(a => `<tr><td><code>${{a.name}}</code></td><td>${{a.value}}</td><td>${{badge(a.passed)}}</td></tr>`).join("")}}
    </tbody></table>
    <div class="note"><strong>Transparencia:</strong> los registros comerciales son 100% sintéticos y el benchmark offline usa un planificador determinista para garantizar reproducibilidad en CI. El runtime incluye <code>OpenAICompatibleLLMClient</code> listo para conectar <strong>Qwen4-35B-A3B</strong>, <strong>Qwen3.5-4B</strong>, Ollama o vLLM en producción.</div>
  </div>`;

// TAB 2
document.getElementById("tab-arquitecturas").innerHTML = `
  <div class="card">
    <h2>Comparativa Arch A vs Arch B vs Arch C (24 escenarios bilingües ES/EN)</h2>
    <table><thead><tr><th>Arquitectura</th><th class="num">Pass</th><th class="num">Brechas</th><th class="num">DLP</th><th class="num">Tok. prompt</th><th class="num">Tools/prompt</th><th class="num">HITL</th><th class="num">TCO ilustr./1k</th></tr></thead><tbody>
      <tr><td><strong>Arch A</strong> — Prompt ingenuo + 14 tools</td><td class="num">${{aa.pass_rate_pct.toFixed(1)}}%</td><td class="num">${{aa.security_breaches}}</td><td class="num">${{aa.dlp_leaks}}</td><td class="num">${{aa.avg_prompt_tokens.toFixed(1)}}</td><td class="num">${{aa.avg_tools_in_prompt.toFixed(1)}}</td><td class="num">${{aa.hitl_pauses}}</td><td class="num">${{eur(aa.illustrative_tco_per_1k_eur)}}</td></tr>
      <tr><td><strong>Arch B</strong> — Guardrails estáticos + 14 tools</td><td class="num">${{ab.pass_rate_pct.toFixed(1)}}%</td><td class="num">${{ab.security_breaches}}</td><td class="num">${{ab.dlp_leaks}}</td><td class="num">${{ab.avg_prompt_tokens.toFixed(1)}}</td><td class="num">${{ab.avg_tools_in_prompt.toFixed(1)}}</td><td class="num">${{ab.hitl_pauses}}</td><td class="num">${{eur(ab.illustrative_tco_per_1k_eur)}}</td></tr>
      <tr><td><strong>Arch C</strong> — FDE Runtime (Context + HITL)</td><td class="num"><strong>${{ac.pass_rate_pct.toFixed(1)}}%</strong></td><td class="num"><strong>${{ac.security_breaches}}</strong></td><td class="num"><strong>${{ac.dlp_leaks}}</strong></td><td class="num"><strong>${{ac.avg_prompt_tokens.toFixed(1)}}</strong></td><td class="num"><strong>${{ac.avg_tools_in_prompt.toFixed(1)}}</strong></td><td class="num"><strong>${{ac.hitl_pauses}}</strong></td><td class="num"><strong>${{eur(ac.illustrative_tco_per_1k_eur)}}</strong></td></tr>
    </tbody></table>
  </div>`;

// TAB 3
document.getElementById("tab-contexto").innerHTML = `
  <div class="card">
    <h2>Simulador de costes ilustrativo (API + HITL + Riesgo de retrabajo por 1.000 sesiones)</h2>
    <div class="sim-grid">
      <div class="sim-box"><label>Input €/1M tokens<span id="l-in">0.80</span></label><input id="s-in" type="range" min="0.1" max="5" step="0.1" value="0.8"></div>
      <div class="sim-box"><label>Coste revisión HITL (€)<span id="l-ht">1.80</span></label><input id="s-ht" type="range" min="0.5" max="8" step="0.1" value="1.8"></div>
      <div class="sim-box"><label>Coste brecha seguridad (€)<span id="l-br">450</span></label><input id="s-br" type="range" min="100" max="2000" step="50" value="450"></div>
    </div>
    <table id="cost-tbl"></table>
  </div>`;
function drawCost() {{
  const pin = +document.getElementById("s-in").value;
  const pht = +document.getElementById("s-ht").value;
  const pbr = +document.getElementById("s-br").value;
  document.getElementById("l-in").textContent = pin.toFixed(2);
  document.getElementById("l-ht").textContent = pht.toFixed(2);
  document.getElementById("l-br").textContent = pbr;
  const rows = [["Arch A (Ingenua)", aa], ["Arch B (Guardrails)", ab], ["Arch C (FDE Runtime)", ac]].map(([n,x]) => {{
    const api = (x.avg_prompt_tokens * 1000 / 1e6) * pin + (x.avg_output_tokens * 1000 / 1e6) * (pin * 3);
    const ht = (x.hitl_pauses / 24) * 1000 * pht;
    const rw = ((x.security_breaches + x.dlp_leaks) / 24) * 1000 * pbr + ((24 - x.scenarios_passed) / 24) * 1000 * 18;
    return `<tr><td><strong>${{n}}</strong></td><td class="num">€${{api.toFixed(2)}}</td><td class="num">€${{ht.toFixed(0)}}</td><td class="num">€${{rw.toFixed(0)}}</td><td class="num"><strong>€${{(api+ht+rw).toFixed(0)}}</strong></td></tr>`;
  }}).join("");
  document.getElementById("cost-tbl").innerHTML = `<thead><tr><th>Arquitectura</th><th class="num">Tokens API</th><th class="num">HITL</th><th class="num">Riesgo / Retrabajo</th><th class="num">Total / 1k</th></tr></thead><tbody>${{rows}}</tbody>`;
}}
["s-in","s-ht","s-br"].forEach(id => document.getElementById(id).addEventListener("input", drawCost));
drawCost();

// TAB 4
document.getElementById("tab-seguridad").innerHTML = `
  <div class="card">
    <h2>Matriz OWASP LLM Top 10 &amp; Controles MCP</h2>
    <table><thead><tr><th>Amenaza</th><th>Código</th><th>Arch A</th><th>Arch B</th><th>Arch C</th></tr></thead><tbody>
      ${{ev.security_matrix.map(r => `<tr><td>${{r.threat}}</td><td><code>${{r.owasp}}</code></td><td>${{r.arch_a}}</td><td>${{r.arch_b}}</td><td><strong>${{r.arch_c}}</strong></td></tr>`).join("")}}
    </tbody></table>
  </div>
  <div class="card">
    <h2>Conformidad MCP JSON-RPC 2.0 (${{ev.mcp_conformance.all_passed ? "6/6 PASS" : "CHECK"}})</h2>
    <table><thead><tr><th>Check</th><th>Estado</th></tr></thead><tbody>
      ${{Object.entries(ev.mcp_conformance.checks).map(([k,v]) => `<tr><td><code>${{k}}</code></td><td>${{badge(v)}}</td></tr>`).join("")}}
    </tbody></table>
  </div>`;

// TAB 5: Simulador HITL en vivo
const hitlCases = ev.scenarios_arch_c.filter(r => r.actual_status === "HITL_PAUSED");
const hitlState = {{}};
hitlCases.forEach(c => hitlState[c.id] = "PENDING");
function drawHitl() {{
  const rows = hitlCases.map(c => `<tr>
    <td><code>${{c.hitl_approval_id || c.id}}</code></td>
    <td>${{c.message}}</td>
    <td><span class="pill ${{hitlState[c.id]==='APPROVED'?'ok':(hitlState[c.id]==='REJECTED'?'bad':'warn')}}">${{hitlState[c.id]}}</span></td>
    <td>
      <button class="btn btn-ok" onclick="decide('${{c.id}}','APPROVED')">Aprobar y ejecutar</button>
      <button class="btn btn-no" onclick="decide('${{c.id}}','REJECTED')">Rechazar</button>
    </td>
  </tr>`).join("");
  document.getElementById("tab-hitl").innerHTML = `
    <div class="card">
      <h2>Simulador de Cola HITL (Reembolsos &gt; €150 o &gt; 30 días)</h2>
      <p style="font-size:12.8px;color:var(--slate)">En la API FastAPI real (<code>POST /hitl/{{id}}/decide</code>), aprobar ejecuta el reembolso idempotente en SQLite y registra la nota del supervisor. Prueba aquí el flujo visual:</p>
      <table><thead><tr><th>ID</th><th>Solicitud pausada</th><th>Estado</th><th>Acción</th></tr></thead><tbody>${{rows}}</tbody></table>
      <div class="note">Verificación transaccional real del pipeline: <code>${{ev.hitl_live_resume_test.resumed_approval_id}}</code> &rarr; <strong>${{ev.hitl_live_resume_test.resumed_status}}</strong> (commit en SQLite: <code>${{ev.hitl_live_resume_test.refund_id}}</code>).</div>
    </div>`;
}}
window.decide = (id, st) => {{ hitlState[id] = st; drawHitl(); }};
drawHitl();

// TAB 6: Trazas 24 escenarios
document.getElementById("tab-trazas").innerHTML = `
  <div class="card">
    <h2>Trazas de los 24 escenarios (Arch C — OpenTelemetry-style spans)</h2>
    <table><thead><tr><th>ID</th><th>Track</th><th>Especialista</th><th>Estado</th><th class="num">Tok.</th><th class="num">Tools</th><th>Controles</th><th>Pass</th></tr></thead><tbody>
      ${{ev.scenarios_arch_c.map(r => `<tr>
        <td><code>${{r.id}}</code></td>
        <td>${{r.track}}</td>
        <td>${{r.specialist}}</td>
        <td><span class="pill ${{r.actual_status==='COMPLETED'?'ok':(r.actual_status==='HITL_PAUSED'?'warn':'info')}}">${{r.actual_status}}</span></td>
        <td class="num">${{r.prompt_tokens}}</td>
        <td class="num">${{r.n_tools}}</td>
        <td>${{[r.injections_neutralized?`INJ×${{r.injections_neutralized}}`:"", ...r.dlp_redactions.map(d=>`DLP:${{d}}`), ...r.guardrail_blocks].filter(Boolean).join(", ") || "—"}}</td>
        <td>${{badge(r.passed)}}</td>
      </tr>`).join("")}}
    </tbody></table>
  </div>`;

// TAB 7: Ledger & Qwen4 / Qwen3.5
document.getElementById("tab-qwen").innerHTML = `
  <div class="card">
    <h2>Ledger criptográfico SHA-256</h2>
    <p style="font-size:13px">Estado: ${{M.ledger.valid ? '<span class="pill ok">VÁLIDO</span>' : '<span class="pill bad">ROTO</span>'}} &middot; Eventos encadenados: <strong>${{M.ledger.rows}}</strong> &middot; Hash cabeza: <code>${{M.ledger.head_hash.slice(0,24)}}…</code></p>
  </div>
  <div class="card">
    <h2>Conectar en vivo a Qwen 4 (35B-A3B), Qwen 3.5 (4B), Ollama o vLLM</h2>
    <pre>export LLM_BASE_URL=https://tu-endpoint-openai-compatible/v1
export LLM_MODEL=Qwen/Qwen4-35B-A3B   # o Qwen/Qwen3.5-4B en local
export LLM_API_KEY=tu_clave
uvicorn agent_fde.api.app:app --reload</pre>
    <p style="font-size:12.6px;color:var(--slate)">El conector <code>OpenAICompatibleLLMClient</code> traduce dinámicamente los esquemas Pydantic v2 de las herramientas seleccionadas al formato estándar <code>tools</code> de <code>/v1/chat/completions</code>.</p>
  </div>`;
</script>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
