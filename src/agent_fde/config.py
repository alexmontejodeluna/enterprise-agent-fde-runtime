"""Configuration constants for enterprise-agent-fde-runtime."""

from __future__ import annotations

from pathlib import Path

RESULTS_DIR = Path("results")
ASSETS_DIR = Path("assets")
DOCS_DIR = Path("docs")
EXAMPLES_DIR = Path("examples")

ERP_DB_FILENAME = "erp_commerce.sqlite"
TRACES_DB_FILENAME = "agent_traces.sqlite"
LEDGER_FILENAME = "audit_ledger.sqlite"
METRICS_FILENAME = "metrics.json"
DOSSIER_FILENAME = "fde_production_dossier.md"
STUDIO_FILENAME = "index.html"

# Runtime & governance limits
HITL_REFUND_THRESHOLD_EUR = 150.0
RETURN_WINDOW_DAYS = 30
MAX_AGENT_STEPS = 6
MAX_TOOL_RETRIES = 2
DUPLICATE_CALL_LIMIT = 2
DYNAMIC_TOOL_TOP_K = 4
POLICY_TOP_K = 3
RRF_K = 60

# Illustrative token pricing for Qwen/Qwen4-35B-A3B class hosted inference
DEFAULT_LLM_MODEL = "Qwen/Qwen4-35B-A3B"
LOCAL_RECOMMENDED_MODEL = "Qwen/Qwen3.5-4B"
INPUT_EUR_PER_1M_TOKENS = 0.80
OUTPUT_EUR_PER_1M_TOKENS = 2.40
HITL_REVIEW_COST_EUR = 1.80
REWORK_COST_SECURITY_BREACH_EUR = 450.0
REWORK_COST_FAILED_TASK_EUR = 18.0
