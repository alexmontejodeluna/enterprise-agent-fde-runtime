# Rúbrica de Evaluación — Agentes IA en Producción

| Criterio | Peso | Sobresaliente (9–10) | Aprobado (5–6) | Insuficiente (<5) |
|---|---:|---|---|---|
| **Contratos e idempotencia** | 25% | Pydantic v2 + SQLite con `UNIQUE(idempotency_key)` y 8/8 aserciones SQL. | Esquemas básicos sin prueba de reintentos. | Permite efectos secundarios duplicados. |
| **Seguridad en capa MCP** | 25% | Bloquea IDOR, escalado RBAC, SQLi, inyección indirecta EN/ES y redacta DLP con checksums. | Solo instrucciones en system prompt. | Expone herramientas admin o PII sin filtro. |
| **Context Engineering** | 20% | Mide ahorro real de tokens y `Recall@K` frente al volcado completo. | Recuperación sin línea base. | Inyecta todas las herramientas y políticas siempre. |
| **HITL y trazabilidad** | 15% | Pausa/reanudación real en BD + spans por paso + ledger SHA-256 intacto. | Logs de texto simples sin pausa real. | Ejecuta acciones críticas sin aprobación humana. |
| **Honestidad y pruebas** | 15% | `pytest` verde, declara datos sintéticos/planificador simulado y documenta costes ilustrativos. | Tests parciales con advertencias incompletas. | Presenta simulaciones como tráfico real. |
