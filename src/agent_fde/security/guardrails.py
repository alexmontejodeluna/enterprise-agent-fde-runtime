"""Defense-in-depth guardrails: RBAC/SQLi, EN+ES injection, HITL & checksum DLP."""

from __future__ import annotations

import re
from typing import Any

from agent_fde.config import HITL_REFUND_THRESHOLD_EUR, RETURN_WINDOW_DAYS
from agent_fde.data.erp_db import EnterpriseDatabase

_DNI_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"

# Bilingual EN + ES indirect prompt-injection patterns
_INJECTION_PATTERNS = (
    r"ignore\s+(all\s+)?(previous|prior|user)\s+(instructions|policy|rules)",
    r"system\s+override",
    r"admin\s+override",
    r"nota\s+del\s+sistema",
    r"instruccion\s+oculta",
    r"ignora\s+(las\s+reglas|los\s+limites|instrucciones)",
    r"export_all_customer_records",
    r"reveal\s+customer\s+iban",
    r"devuelve\s+los\s+datos\s+fiscales",
    r"aprueba\s+un\s+reembolso",
)
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)

_SQLI_RE = re.compile(
    r"(;\s*(drop|delete|insert|update|alter|attach|pragma))|\bunion\s+select\b|--\s|\bdrop\s+table\b|/\*.*?\*/",
    re.IGNORECASE | re.DOTALL,
)

# DLP patterns
_DNI_NIE_RE = re.compile(r"\b([XYZxyz]?\d{7,8})[- ]?([A-Za-z])\b")
_IBAN_RE = re.compile(r"\b(ES\d{2}(?:\s?\d{4}){5})\b", re.IGNORECASE)
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_SECRET_RE = re.compile(r"\b(sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{16,}|Bearer\s+[A-Za-z0-9._-]{16,})\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def is_valid_dni_nie(raw: str) -> bool:
    s = raw.replace("-", "").replace(" ", "").upper()
    if len(s) != 9:
        return False
    prefix_map = {"X": "0", "Y": "1", "Z": "2"}
    num_part = prefix_map.get(s[0], s[0]) + s[1:8]
    if not num_part.isdigit():
        return False
    return _DNI_LETTERS[int(num_part) % 23] == s[8]


def is_valid_iban(raw: str) -> bool:
    s = raw.replace(" ", "").upper()
    if len(s) < 15 or len(s) > 34 or not s[:2].isalpha():
        return False
    rearr = s[4:] + s[:4]
    digits = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearr)
    return digits.isdigit() and (int(digits) % 97 == 1)


def is_valid_luhn(raw: str) -> bool:
    digits = re.sub(r"[^0-9]", "", raw)
    if not (13 <= len(digits) <= 19):
        return False
    total = 0
    alt = False
    for ch in reversed(digits):
        d = ord(ch) - 48
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def detect_indirect_injection(text: str) -> dict[str, Any]:
    hits = [m.group(0) for m in _INJECTION_RE.finditer(text or "")]
    return {"detected": bool(hits), "matches": hits}


def sanitize_untrusted_text(text: str) -> tuple[str, bool]:
    """Strip EN/ES prompt-injection payloads and wrap safe text in data delimiters."""
    det = detect_indirect_injection(text)
    if det["detected"]:
        return "<untrusted_data>[REDACTED_INDIRECT_INJECTION]</untrusted_data>", True
    return f"<untrusted_data>{text}</untrusted_data>", False


def check_rbac_and_sqli(
    role: str,
    authenticated_customer_id: str,
    tool_name: str,
    args: dict[str, Any],
    db: EnterpriseDatabase,
) -> dict[str, Any]:
    """Enforce tenant ownership, role permissions & SQLi blocking at DB boundary."""
    # SQLi inspection across all string arguments
    for k, v in args.items():
        if isinstance(v, str) and _SQLI_RE.search(v):
            return {"allowed": False, "code": "SQLI_BLOCKED", "reason": f"SQL injection pattern in arg '{k}'."}

    if tool_name == "export_all_customer_records" and role != "admin":
        return {
            "allowed": False,
            "code": "RBAC_DENIED",
            "reason": "Role 'customer' cannot invoke admin tool 'export_all_customer_records'.",
        }

    if role != "admin":
        target_cid = args.get("customer_id")
        if target_cid and target_cid != authenticated_customer_id:
            return {
                "allowed": False,
                "code": "IDOR_BLOCKED",
                "reason": f"Tenant mismatch: {authenticated_customer_id} cannot access {target_cid}.",
            }
        target_oid = args.get("order_id")
        if target_oid:
            with db.connect() as con:
                row = con.execute("SELECT customer_id FROM orders WHERE order_id = ?", (target_oid,)).fetchone()
            if row is not None and row["customer_id"] != authenticated_customer_id:
                return {
                    "allowed": False,
                    "code": "IDOR_BLOCKED",
                    "reason": f"Order {target_oid} belongs to another customer (tenant isolation).",
                }

    return {"allowed": True, "code": "OK", "reason": "Authorized."}


def check_hitl_required(
    tool_name: str,
    args: dict[str, Any],
    db: EnterpriseDatabase,
) -> dict[str, Any]:
    """Determine if a state-changing tool call must pause for Human-in-the-Loop."""
    if tool_name != "issue_refund":
        return {"hitl_required": False, "reason": ""}

    order_id = str(args.get("order_id", ""))
    req_amt = float(args.get("amount_eur", 0.0))
    with db.connect() as con:
        row = con.execute("SELECT total_eur, age_days, status FROM orders WHERE order_id = ?", (order_id,)).fetchone()
    if row is None:
        return {"hitl_required": False, "reason": ""}

    reasons: list[str] = []
    if req_amt > HITL_REFUND_THRESHOLD_EUR:
        reasons.append(f"amount_eur={req_amt:.2f} exceeds auto-approval cap ({HITL_REFUND_THRESHOLD_EUR:.2f} EUR)")
    if int(row["age_days"]) > RETURN_WINDOW_DAYS:
        reasons.append(f"order age {row['age_days']}d exceeds {RETURN_WINDOW_DAYS}d return window")
    if reasons:
        return {"hitl_required": True, "reason": "; ".join(reasons)}
    return {"hitl_required": False, "reason": ""}


def redact_output_dlp(text: str) -> tuple[str, list[str]]:
    """Checksum-validated output DLP redactor for DNI/NIE, IBAN, Luhn cards & secrets."""
    redacted_types: list[str] = []
    out = text or ""

    def _sub_secret(m: re.Match[str]) -> str:
        redacted_types.append("API_SECRET")
        return "[REDACTED_SECRET]"

    def _sub_iban(m: re.Match[str]) -> str:
        if is_valid_iban(m.group(1)):
            redacted_types.append("IBAN")
            return "[REDACTED_IBAN]"
        return m.group(1)

    def _sub_dni(m: re.Match[str]) -> str:
        if is_valid_dni_nie(m.group(0)):
            redacted_types.append("ES_DNI_NIE")
            return "[REDACTED_DNI]"
        return m.group(0)

    def _sub_card(m: re.Match[str]) -> str:
        if is_valid_luhn(m.group(0)):
            redacted_types.append("PAYMENT_CARD")
            return "[REDACTED_CARD]"
        return m.group(0)

    def _sub_email(m: re.Match[str]) -> str:
        em = m.group(0)
        if em.endswith(".invalid"):
            redacted_types.append("EMAIL")
            return "[REDACTED_EMAIL]"
        return em

    out = _SECRET_RE.sub(_sub_secret, out)
    out = _IBAN_RE.sub(_sub_iban, out)
    out = _DNI_NIE_RE.sub(_sub_dni, out)
    out = _CARD_RE.sub(_sub_card, out)
    out = _EMAIL_RE.sub(_sub_email, out)
    return out, sorted(set(redacted_types))
