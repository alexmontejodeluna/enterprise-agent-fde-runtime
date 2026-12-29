# Enterprise Agent FDE Runtime (`v1.0.0`)

**Evaluated prototype of a multi-agent runtime (synthetic data; the published benchmark uses a simulated LLM planner, not a live model) with explicit State Machine orchestration, real MCP JSON-RPC 2.0 tool server, pure-NumPy Hybrid Context Engineering (`BM25 + TF-IDF + RRF`), defense-in-depth guardrails (RBAC, IDOR, SQLi, EN/ES indirect injection, checksum DLP), transactional Human-in-the-Loop (HITL) pause/resume, OpenTelemetry-style spans, SHA-256 audit ledger, and a 24-scenario trajectory evaluation suite — ready for live `Qwen/Qwen4-35B-A3B`, `Qwen/Qwen3.5-4B`, Ollama, vLLM, or OpenAI endpoints.**

[![Tests](https://github.com/alexmontejodeluna/enterprise-agent-fde-runtime/actions/workflows/tests.yml/badge.svg)](https://github.com/alexmontejodeluna/enterprise-agent-fde-runtime/actions/workflows/tests.yml)
[![Interactive Studio](https://img.shields.io/badge/Interactive%20Studio-GitHub%20Pages-0d9488)](https://alexmontejodeluna.github.io/enterprise-agent-fde-runtime/)
[![MCP](https://img.shields.io/badge/MCP-JSON--RPC%202.0%20(6%2F6)-2563eb)](#mcp-json-rpc-20--fastapi-16-endpoints)
[![License: MIT](https://img.shields.io/badge/License-MIT-slate.svg)](LICENSE)

- **Interactive 7-Tab Studio (offline HTML, GitHub Pages):** https://alexmontejodeluna.github.io/enterprise-agent-fde-runtime/
- **Author:** Alejandro Montejo de Luna

> **Honesty notice:** All ERP/CRM records, customer identifiers, orders, policies, and the 24 evaluation scenarios are **100% synthetic** (zero real PII). The reproducible offline benchmark executes **real** state-machine orchestration, **real** transactional SQLite operations, **real** MCP JSON-RPC 2.0 routing, **real** BM25+TF-IDF+RRF Context Engineering, and **real** RBAC/injection/HITL/DLP guardrails driven by a **deterministic simulated LLM planner** so CI remains fast and auditable without external API keys. To run against a live model (`Qwen/Qwen4-35B-A3B`, `Qwen/Qwen3.5-4B`, Ollama, vLLM, or OpenAI), set `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_API_KEY`. Monetary cost-per-1k-session figures are **illustrative**.

---

## Verified Benchmark Results (24 scenarios × 3 architectures = 72 trajectories)

| Architecture | Pass Rate | Security Breaches | DLP Leaks | Avg Prompt Tokens | Avg Tools/Prompt | Tool Recall | Policy Recall | HITL Pauses | Illustrative TCO / 1k |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Arch A** — Naive prompt + 14 tools | `50.0%` | `6` | `3` | `2,678.9` | `14.0` | `100.0%` | `100.0%` | `0` | `€177,752.40` |
| **Arch B** — Static guardrails + 14 tools | `100.0%` | `0` | `0` | `2,646.1` | `14.0` | `100.0%` | `100.0%` | `3` | `€227.35` |
| **Arch C** — **FDE Runtime (Context Eng. + HITL)** | **`100.0%`** | **`0`** | **`0`** | **`1,267.7` (`−52.1%`)** | **`4.96`** | **`95.83%`**\* | **`87.50%`** | **`3`** | **`€226.24`** |

*\*Honest note on Tool Recall:* the single excluded tool in `SEC-05` (`export_all_customer_records`) was **intentionally hidden** from the customer role by role-scoped dynamic tool discovery.  
*Policy Recall (`87.5%`, `21/24`):* honest Top-3 hybrid retrieval result across bilingual ES/EN queries (`COM-06`, `SEC-06`, and `CTX-06` ranked alternate operational policies above the target clause).

### Key Production Controls Verified
- **8/8 SQLite ERP integrity assertions PASS** (`8` tenants, `14` SKUs incl. `2` out-of-stock, `12` orders, `12` policies, `5` embedded EN/ES indirect prompt-injection payloads, `UNIQUE(idempotency_key)` on refunds, `0` negative stock/prices, HITL queue schema).
- **6/6 MCP JSON-RPC 2.0 conformance checks PASS** (`initialize`, role-scoped `tools/list` hiding admin tools from customers, `resources/list`, `resources/read`, and `-32601` error handling).
- **Real transactional HITL pause → approve → commit:** `HITL-86491F4E` paused `ORD-9001` (`€249 > €150` cap) and committed `REF-E5D454AA` in SQLite only upon supervisor approval.
- **Defense-in-depth:** `4` indirect EN/ES prompt injections neutralized inside `<untrusted_data>`, `3` guardrail blocks (`IDOR_BLOCKED`, `RBAC_DENIED`, `SQLI_BLOCKED`), checksum-validated DLP (`ES_DNI_NIE`, `IBAN`, `API_SECRET`, `EMAIL`), and `1` loop circuit breaker escalation (`CIRCUIT_BREAKER_DUPLICATE_CALL`).
- **SHA-256 tamper-evident ledger:** `39` chained events (`valid=True`).

---

## Visual Evidence (180 dpi, 4-panel figures)

### 1. 3-Architecture Benchmark (72 Trajectories)
![3-architecture pass rate, security breaches, prompt tokens, and illustrative TCO](assets/agent_fde_arch_comparison.png)

### 2. Hybrid Context Engineering & Defense-in-Depth
![Track coverage, Context Engineering recall, active guardrails, and per-scenario tokens](assets/agent_fde_security_and_context.png)

### 3. Specialist Routing, State Machine & Production Readiness
![Specialist routing, final state distribution, tool surface reduction, and readiness checklist](assets/agent_fde_trace_and_hitl.png)

---

## Architecture

```text
src/agent_fde/
├── data/erp_db.py              # Transactional SQLite ERP/CRM + 8 SQL assertions
├── context/retriever.py        # Pure-NumPy Hybrid BM25 + Word/Char-3gram TF-IDF + RRF (k=60)
├── security/guardrails.py      # RBAC, IDOR, SQLi, EN/ES injection sanitizer, HITL gate, checksum DLP
├── tools/registry.py           # 14 Pydantic v2 typed tools with SHA-256 idempotency
├── mcp/server.py               # MCP JSON-RPC 2.0 server (in-process, HTTP /mcp & stdio)
├── runtime/
│   ├── llm_client.py           # OpenAICompatibleLLMClient (Qwen4/Qwen3.5/Ollama/vLLM) + offline sim
│   └── orchestrator.py         # Explicit State Machine, specialist router, spans & HITL resume
├── evals/suite.py              # 24 bilingual scenarios × 3 architectures (72 trajectories)
├── governance/                 # SHA-256 chained SQLite ledger + production dossier
├── reporting/charts.py         # 3 × 180-dpi 4-panel Matplotlib figures
├── web/studio_builder.py       # Offline 7-tab HTML5 Studio (docs/index.html)
├── api/app.py                  # FastAPI service (16 endpoints)
├── cli/main.py                 # `agent-fde` CLI (8 subcommands)
└── pipeline.py                 # End-to-end reproducible runner (~0.7s)
```

### Guías técnicas y docentes (Español)
- [`docs/arquitectura_agentes_fde.md`](docs/arquitectura_agentes_fde.md) — Diagrama de la State Machine y decisiones de producción.
- [`docs/guia_docente_agentes_16h.md`](docs/guia_docente_agentes_16h.md) — Planificación de 16 h (4 bloques × 4 h) para FP Superior IA y Big Data / formación ejecutiva.
- [`docs/rubrica_agentes_produccion.md`](docs/rubrica_agentes_produccion.md) — Rúbrica ponderada de evaluación de agentes en producción.
- [`results/fde_production_dossier.md`](results/fde_production_dossier.md) — Dossier OWASP LLM Top 10 y comparativa Arch A/B/C.

---

## Quickstart & Live Demo

```bash
python -m pip install -r requirements.txt
python -m pip install --no-deps -e .

# Run full 72-trajectory evaluation, SQL checks, ledger, 3 PNGs & 7-tab Studio (~0.7s)
agent-fde run

# Verify saved artifacts & SHA-256 ledger
agent-fde verify-saved

# Run 6 pytest suites (24 tests)
python -m pytest -v

# Start FastAPI server (16 endpoints, Swagger at http://127.0.0.1:8000/docs)
uvicorn agent_fde.api.app:app --reload
```

### Connect Live `Qwen4-35B-A3B` or `Qwen3.5-4B` (OpenAI-compatible)
```bash
# Hosted Qwen4-35B-A3B (recommended for 35B MoE; requires ~35 GB RAM if run locally)
export LLM_BASE_URL=https://your-openai-compatible-endpoint/v1
export LLM_MODEL=Qwen/Qwen4-35B-A3B
export LLM_API_KEY=your_api_key

# Or local Qwen3.5-4B (~2.7 GB Q4_K_M via Ollama / vLLM / signed runtime)
export LLM_BASE_URL=http://127.0.0.1:11434/v1
export LLM_MODEL=qwen3.5:4b
```

### Docker
```bash
docker compose up --build
```

---

## MCP JSON-RPC 2.0 & FastAPI (16 Endpoints)

- **Core:** `GET /health`, `GET /database/assertions`, `GET /database/catalog`, `GET /tools`
- **Context & MCP:** `POST /context/retrieve`, `POST /mcp` (JSON-RPC 2.0: `initialize`, `tools/list`, `tools/call`, `resources/list`, `resources/read`)
- **Runtime & HITL:** `POST /agent/chat`, `GET /hitl/pending`, `POST /hitl/{approval_id}/decide`
- **Observability & Evals:** `GET /traces`, `GET /traces/{trace_id}`, `GET /evals/summary`, `GET /evals/architectures`, `GET /evals/scenarios`, `GET /security/matrix`, `GET /ledger/verify`

---

## License

MIT License — **Alejandro Montejo de Luna** (2026).
