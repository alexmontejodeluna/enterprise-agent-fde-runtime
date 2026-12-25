# Guía Docente (16 h) — Agentes de IA en Producción, MCP y Evals

Orientada a **FP Superior en IA y Big Data**, másteres de ingeniería de IA y formación ejecutiva en automatización empresarial.

| Bloque | Horas | Práctica en laboratorio | Evidencia evaluable |
|---|---:|---|---|
| **1. State Machine & Tool Calling tipado** | 4 h | Explorar las 14 herramientas Pydantic v2, SQLite transaccional e idempotencia SHA-256 (`OPS-06`). | Demostrar qué ocurre ante un doble reintento de reembolso sin y con `idempotency_key`. |
| **2. MCP JSON-RPC 2.0 & Context Engineering** | 4 h | Probar `/mcp` (`initialize`, `tools/list`, `resources/read`) y comparar volcado completo (`Arch B`) vs recuperación híbrida (`Arch C`). | Informe de reducción de tokens y `Tool/Policy Recall@K`. |
| **3. Defensa en profundidad & HITL** | 4 h | Lanzar ataques indirectos ES/EN (`SEC-01..03`), IDOR (`SEC-04`), escalado admin (`SEC-05`) y SQLi (`SEC-06`); pausar y aprobar `ORD-9001` en `/hitl`. | Matriz OWASP LLM Top 10 verificada con trazas reales. |
| **4. Evaluación de trayectorias & operación** | 4 h | Ejecutar los 24 escenarios × 3 arquitecturas (`agent-fde run`), verificar el ledger SHA-256 y conectar `Qwen4-35B-A3B` o `Qwen3.5-4B` vía OpenAI-compatible. | Dictamen de paso a producción de 2 páginas. |
