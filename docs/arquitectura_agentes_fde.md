# Arquitectura de Agentes IA en Producción (`enterprise-agent-fde-runtime`)

## Flujo de la State Machine explícita

```text
Usuario / Webhook
   │
   ▼
INIT (rol + tenant customer_id + enrutado a Especialista)
   │
   ▼
CONTEXT_ENGINEERING (BM25 + TF-IDF + RRF k=60 → Top-3 políticas + Top-4 herramientas + fallback ticket)
   │
   ▼
AGENT_PLANNING (OpenAI-compatible Qwen4/Qwen3.5/Ollama/vLLM o planificador determinista offline)
   │
   ▼
LOOP_CHECK (circuit breaker max 6 pasos / max 2 llamadas idénticas)
   │
   ▼
POLICY_GUARDRAIL (RBAC + aislamiento tenant IDOR + filtro SQLi)
   │
   ▼
MCP_TOOL_EXEC (JSON-RPC 2.0 sobre 14 herramientas Pydantic v2 + SQLite transaccional)
   ├──► HITL_PAUSE (si reembolso > €150 o pedido > 30 días → cola `hitl_approvals`)
   └──► OUTPUT_DLP (DNI/NIE mod-23, IBAN mod-97, tarjeta Luhn, secretos API, emails)
```

## Decisiones clave de ingeniería
- **La seguridad vive en la conexión y en la capa MCP**, nunca únicamente en el system prompt.
- **Idempotencia SHA-256** con índice `UNIQUE` en SQLite para `refunds` y control transaccional en `checkout_cart`.
- **Context Engineering medible:** en lugar de volcar las 14 herramientas y 12 políticas en cada turno, el índice híbrido selecciona únicamente el subconjunto relevante manteniendo la herramienta de escalado `create_support_ticket`.
- **Trazabilidad tipo OpenTelemetry:** cada turno persiste spans con latencia, tokens, bloques de seguridad y decisiones HITL.
