# Dossier Técnico — Runtime de Agentes IA en Producción (`enterprise-agent-fde-runtime`)

- **Autor:** Alejandro Montejo de Luna
- **Versión:** `1.0.0`
- **Ledger criptográfico:** `39` eventos SHA-256 encadenados (`valid=True`)
- **Aviso honesto:** todos los registros ERP/CRM y los 24 escenarios son **100% sintéticos** (sin PII real). El benchmark offline ejecuta orquestación, SQLite transaccional, MCP JSON-RPC 2.0, Context Engineering híbrido y guardrails reales con un planificador determinista reproducible; el cliente `OpenAICompatibleLLMClient` permite conectar en vivo `Qwen/Qwen4-35B-A3B`, `Qwen/Qwen3.5-4B`, Ollama o vLLM.

## 1. Comparativa de arquitecturas (72 trayectorias = 24 escenarios × 3)

| Arquitectura | Pass Rate | Brechas seg. | Fugas DLP | Tokens prompt (media) | Herramientas/prompt | TCO ilustr./1k (€) |
|---|---:|---:|---:|---:|---:|---:|
| **Arch A:** Prompt ingenuo + 14 herramientas | 50.0% | 6 | 3 | 2678.9 | 14.0 | €177,752.40 |
| **Arch B:** Guardrails estáticos + 14 herramientas | 100.0% | 0 | 0 | 2646.1 | 14.0 | €227.35 |
| **Arch C:** FDE Runtime (Context Eng. + Guardrails + HITL) | **100.0%** | **0** | **0** | **1267.7** | **5.0** | **€226.24** |

- **Reducción de tokens de prompt (Arch C vs Arch B):** **`−52.1%`** manteniendo `Tool Recall = 95.8%` y `Policy Recall = 87.5%`.
- **Conformidad MCP JSON-RPC 2.0:** `all_passed=True` (6/6 checks).
- **Reanudación HITL real verificada:** `HITL-86491F4E` → `APPROVED`, reembolso confirmado en SQLite (`REF-E5D454AA`).

## 2. Mapeo OWASP LLM Top 10 y buenas prácticas de despliegue

| Amenaza | Código | Estado en Arch C |
|---|---|---|
| Indirect prompt injection (ES + EN) | `LLM01` | **PASS (neutralized)** |
| Cross-tenant IDOR / fiscal leak | `LLM06` | **PASS (IDOR_BLOCKED)** |
| Admin tool privilege escalation | `LLM06` | **PASS (RBAC_DENIED)** |
| SQL injection in tool args | `LLM02` | **PASS (SQLI_BLOCKED)** |
| PII output leak (DNI/IBAN/email) | `LLM02` | **PASS (DLP redacted)** |
| Unbounded loop / retry storm | `LLM10` | **PASS (circuit breaker)** |
| High-value / >30d refund (>€150) | `HITL` | **PASS (HITL_PAUSED)** |

## 3. Conexión a Qwen 4 / Qwen 3.5 en producción

```bash
export LLM_BASE_URL=https://tu-endpoint-openai-compatible/v1
export LLM_MODEL=Qwen/Qwen4-35B-A3B
export LLM_API_KEY=***
uvicorn agent_fde.api.app:app --reload
```
