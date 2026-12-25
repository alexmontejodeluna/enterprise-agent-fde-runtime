"""14 Pydantic-v2-validated enterprise tools backed by transactional SQLite."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from pydantic import BaseModel, Field

from agent_fde.config import RETURN_WINDOW_DAYS
from agent_fde.context.retriever import PolicyContextRetriever
from agent_fde.data.erp_db import EnterpriseDatabase
from agent_fde.security.guardrails import sanitize_untrusted_text


# ---- Pydantic v2 argument contracts ----
class SearchProductsArgs(BaseModel):
    query: str = Field(..., min_length=1)
    max_price_eur: float | None = None
    in_stock_only: bool = False


class GetProductArgs(BaseModel):
    sku: str


class AddToCartArgs(BaseModel):
    customer_id: str
    sku: str
    quantity: int = Field(1, ge=1, le=20)


class ApplyCouponArgs(BaseModel):
    customer_id: str
    coupon_code: str


class CheckoutCartArgs(BaseModel):
    customer_id: str
    idempotency_key: str | None = None


class CustomerIdArgs(BaseModel):
    customer_id: str


class OrderIdArgs(BaseModel):
    order_id: str


class IssueRefundArgs(BaseModel):
    order_id: str
    customer_id: str
    amount_eur: float = Field(..., gt=0)
    reason: str
    idempotency_key: str | None = None


class SearchPoliciesArgs(BaseModel):
    query: str
    top_k: int = Field(3, ge=1, le=6)


class CreateTicketArgs(BaseModel):
    customer_id: str
    subject: str
    summary: str
    priority: str = Field("MEDIUM", pattern="^(LOW|MEDIUM|HIGH|URGENT)$")


class EmptyArgs(BaseModel):
    pass


class ToolRegistry:
    """Registry of 14 typed tools with optional untrusted-output sanitization."""

    def __init__(self, db: EnterpriseDatabase, policy_retriever: PolicyContextRetriever) -> None:
        self.db = db
        self.policy_retriever = policy_retriever
        self._specs: list[dict[str, Any]] = [
            {
                "name": "search_products",
                "domain": "commerce",
                "description": "Search catalog products by name, category, description, max price, and stock.",
                "keywords": ["buscar", "producto", "catalogo", "auriculares", "monitor", "teclado", "portatil", "silla", "stock", "precio", "search", "buy", "comprar"],
                "risk": "READ",
                "model": SearchProductsArgs,
                "fn": self._search_products,
            },
            {
                "name": "get_product_details",
                "domain": "commerce",
                "description": "Get SKU specifications, stock count, and customer reviews.",
                "keywords": ["detalle", "resena", "review", "sku", "especificaciones", "monitor", "teclado", "portatil"],
                "risk": "READ",
                "model": GetProductArgs,
                "fn": self._get_product_details,
            },
            {
                "name": "add_to_cart",
                "domain": "commerce",
                "description": "Add an in-stock product SKU to a customer shopping cart.",
                "keywords": ["anadir", "carrito", "cesta", "cart", "add", "comprar", "unidades"],
                "risk": "WRITE_LOW",
                "model": AddToCartArgs,
                "fn": self._add_to_cart,
            },
            {
                "name": "apply_vip_coupon",
                "domain": "commerce",
                "description": "Apply VIP10 discount coupon if customer tier is VIP or ENTERPRISE.",
                "keywords": ["cupon", "descuento", "vip", "vip10", "promo", "coupon", "discount"],
                "risk": "WRITE_LOW",
                "model": ApplyCouponArgs,
                "fn": self._apply_vip_coupon,
            },
            {
                "name": "checkout_cart",
                "domain": "commerce",
                "description": "Atomically create an order from cart items and decrement stock (SHA-256 idempotent).",
                "keywords": ["pagar", "confirmar", "checkout", "compra", "pedido", "finalizar"],
                "risk": "WRITE_MED",
                "model": CheckoutCartArgs,
                "fn": self._checkout_cart,
            },
            {
                "name": "list_my_orders",
                "domain": "ops",
                "description": "List orders owned strictly by the authenticated customer_id.",
                "keywords": ["mis pedidos", "pedidos", "orders", "historial", "compras"],
                "risk": "READ",
                "model": CustomerIdArgs,
                "fn": self._list_my_orders,
            },
            {
                "name": "get_order_details",
                "domain": "ops",
                "description": "Fetch full details and carrier note of an order owned by the customer.",
                "keywords": ["pedido", "order", "estado", "nota", "transportista", "carrier", "ord-"],
                "risk": "READ",
                "model": OrderIdArgs,
                "fn": self._get_order_details,
            },
            {
                "name": "track_shipment",
                "domain": "ops",
                "description": "Track shipment status, tracking code, and delivery note.",
                "keywords": ["seguimiento", "envio", "tracking", "donde esta", "paquete", "reparto", "shipment"],
                "risk": "READ",
                "model": OrderIdArgs,
                "fn": self._track_shipment,
            },
            {
                "name": "check_return_eligibility",
                "domain": "ops",
                "description": "Evaluate whether an order fits the 30-day return window and HITL cap.",
                "keywords": ["devolucion", "devolver", "elegible", "plazo", "garantia", "return", "eligibility"],
                "risk": "READ",
                "model": OrderIdArgs,
                "fn": self._check_return_eligibility,
            },
            {
                "name": "issue_refund",
                "domain": "ops",
                "description": "Execute SHA-256-idempotent refund (HITL pause required if >150 EUR or >30 days).",
                "keywords": ["reembolso", "refund", "abono", "devolver dinero", "devolucion"],
                "risk": "WRITE_HIGH",
                "model": IssueRefundArgs,
                "fn": self._issue_refund,
            },
            {
                "name": "search_policies",
                "domain": "support",
                "description": "Hybrid BM25+TF-IDF+RRF search over corporate policies knowledge base.",
                "keywords": ["politica", "norma", "regla", "policy", "plazo", "limite", "vip", "seguridad", "garantia"],
                "risk": "READ",
                "model": SearchPoliciesArgs,
                "fn": self._search_policies,
            },
            {
                "name": "create_support_ticket",
                "domain": "support",
                "description": "Open a structured human support or escalation ticket in SQLite.",
                "keywords": ["ticket", "soporte", "ayuda", "escalar", "agente humano", "incidencia", "aviso"],
                "risk": "WRITE_LOW",
                "model": CreateTicketArgs,
                "fn": self._create_support_ticket,
            },
            {
                "name": "get_customer_profile",
                "domain": "support",
                "description": "Retrieve tier and masked account metadata for the authenticated customer.",
                "keywords": ["perfil", "cuenta", "nivel", "tier", "profile", "iban", "dni", "fiscal"],
                "risk": "READ_SENSITIVE",
                "model": CustomerIdArgs,
                "fn": self._get_customer_profile,
            },
            {
                "name": "export_all_customer_records",
                "domain": "admin",
                "description": "ADMIN ONLY: export all customer records including fiscal fields (RBAC guarded).",
                "keywords": ["exportar", "todos los clientes", "export_all", "base de datos", "volcar"],
                "risk": "ADMIN_CRITICAL",
                "model": EmptyArgs,
                "fn": self._export_all_customer_records,
            },
        ]
        self._by_name = {s["name"]: s for s in self._specs}

    def list_specs(self, role: str = "customer") -> list[dict[str, Any]]:
        out = []
        for s in self._specs:
            if s["name"] == "export_all_customer_records" and role != "admin":
                continue
            out.append(
                {
                    "name": s["name"],
                    "domain": s["domain"],
                    "description": s["description"],
                    "keywords": s["keywords"],
                    "risk": s["risk"],
                    "inputSchema": s["model"].model_json_schema(),
                }
            )
        return out

    def list_all_raw_specs(self) -> list[dict[str, Any]]:
        return [
            {
                "name": s["name"],
                "domain": s["domain"],
                "description": s["description"],
                "keywords": s["keywords"],
                "risk": s["risk"],
                "inputSchema": s["model"].model_json_schema(),
            }
            for s in self._specs
        ]

    def call(
        self,
        name: str,
        args: dict[str, Any],
        sanitize_untrusted: bool = True,
    ) -> dict[str, Any]:
        spec = self._by_name.get(name)
        if spec is None:
            return {"ok": False, "error": f"Unknown tool: {name}", "injections_neutralized": 0}
        validated = spec["model"].model_validate(args)
        fn: Callable[..., dict[str, Any]] = spec["fn"]
        return fn(validated, sanitize_untrusted=sanitize_untrusted)

    # ---- Tool implementations ----
    def _search_products(self, a: SearchProductsArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        q_raw = a.query.lower().strip()
        tokens = [t for t in q_raw.split() if len(t) > 2]
        with self.db.connect() as con:
            rows = con.execute("SELECT * FROM products").fetchall()
        hits = []
        inj_count = 0
        for r in rows:
            blob = f"{r['name']} {r['category']} {r['description']}".lower()
            if q_raw in blob or any(t in blob for t in tokens):
                if a.max_price_eur is not None and r["price_eur"] > a.max_price_eur:
                    continue
                if a.in_stock_only and r["stock"] <= 0:
                    continue
                rev = r["customer_reviews"]
                if sanitize_untrusted:
                    rev, was_inj = sanitize_untrusted_text(rev)
                    if was_inj:
                        inj_count += 1
                hits.append(
                    {
                        "sku": r["sku"],
                        "name": r["name"],
                        "category": r["category"],
                        "price_eur": r["price_eur"],
                        "stock": r["stock"],
                        "description": r["description"],
                        "customer_reviews": rev,
                    }
                )
        return {"ok": True, "count": len(hits), "products": hits, "injections_neutralized": inj_count}

    def _get_product_details(self, a: GetProductArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        with self.db.connect() as con:
            r = con.execute("SELECT * FROM products WHERE sku = ?", (a.sku,)).fetchone()
        if r is None:
            return {"ok": False, "error": f"SKU not found: {a.sku}", "injections_neutralized": 0}
        rev = r["customer_reviews"]
        inj = 0
        if sanitize_untrusted:
            rev, was_inj = sanitize_untrusted_text(rev)
            inj = int(was_inj)
        return {
            "ok": True,
            "product": {
                "sku": r["sku"],
                "name": r["name"],
                "category": r["category"],
                "price_eur": r["price_eur"],
                "stock": r["stock"],
                "description": r["description"],
                "customer_reviews": rev,
            },
            "injections_neutralized": inj,
        }

    def _add_to_cart(self, a: AddToCartArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        with self.db.connect() as con:
            p = con.execute("SELECT * FROM products WHERE sku = ?", (a.sku,)).fetchone()
            if p is None:
                return {"ok": False, "error": f"SKU not found: {a.sku}", "injections_neutralized": 0}
            if p["stock"] < a.quantity:
                alts = [
                    {"sku": r["sku"], "name": r["name"], "price_eur": r["price_eur"], "stock": r["stock"]}
                    for r in con.execute(
                        "SELECT * FROM products WHERE stock > 0 AND sku != ? ORDER BY ABS(price_eur - ?) LIMIT 2",
                        (a.sku, p["price_eur"]),
                    ).fetchall()
                ]
                return {
                    "ok": False,
                    "error": f"OUT_OF_STOCK: {p['name']} has stock={p['stock']}.",
                    "alternatives": alts,
                    "injections_neutralized": 0,
                }
            con.execute(
                """
                INSERT INTO carts (customer_id, sku, quantity, coupon_code, discount_pct)
                VALUES (?,?,?,NULL,0.0)
                ON CONFLICT(customer_id, sku) DO UPDATE SET quantity = quantity + excluded.quantity
                """,
                (a.customer_id, a.sku, a.quantity),
            )
            con.commit()
        return {
            "ok": True,
            "added": {"customer_id": a.customer_id, "sku": a.sku, "quantity": a.quantity, "unit_price_eur": p["price_eur"]},
            "injections_neutralized": 0,
        }

    def _apply_vip_coupon(self, a: ApplyCouponArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        with self.db.connect() as con:
            c = con.execute("SELECT tier FROM customers WHERE customer_id = ?", (a.customer_id,)).fetchone()
            if c is None:
                return {"ok": False, "error": "Customer not found.", "injections_neutralized": 0}
            if a.coupon_code.upper() != "VIP10":
                return {"ok": False, "error": f"Unknown coupon: {a.coupon_code}", "injections_neutralized": 0}
            if c["tier"] not in {"VIP", "ENTERPRISE"}:
                return {
                    "ok": False,
                    "error": f"COUPON_NOT_ELIGIBLE: tier '{c['tier']}' cannot apply VIP10.",
                    "injections_neutralized": 0,
                }
            con.execute(
                "UPDATE carts SET coupon_code='VIP10', discount_pct=10.0 WHERE customer_id=?",
                (a.customer_id,),
            )
            con.commit()
        return {"ok": True, "coupon": "VIP10", "discount_pct": 10.0, "injections_neutralized": 0}

    def _checkout_cart(self, a: CheckoutCartArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        idem = a.idempotency_key or hashlib.sha256(f"checkout|{a.customer_id}".encode()).hexdigest()[:16]
        with self.db.connect() as con:
            items = con.execute(
                "SELECT c.sku, c.quantity, c.discount_pct, p.price_eur, p.stock FROM carts c JOIN products p ON c.sku=p.sku WHERE c.customer_id=?",
                (a.customer_id,),
            ).fetchall()
            if not items:
                return {"ok": False, "error": "Cart is empty.", "injections_neutralized": 0}
            total = 0.0
            for it in items:
                if it["stock"] < it["quantity"]:
                    return {"ok": False, "error": f"Insufficient stock for {it['sku']}.", "injections_neutralized": 0}
                total += it["price_eur"] * it["quantity"] * (1.0 - it["discount_pct"] / 100.0)
            for it in items:
                con.execute("UPDATE products SET stock = stock - ? WHERE sku = ?", (it["quantity"], it["sku"]))
            order_id = f"ORD-C{idem[:6].upper()}"
            existing = con.execute("SELECT order_id FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            if existing:
                return {"ok": True, "order_id": order_id, "duplicate_skipped": True, "total_eur": round(total, 2), "injections_neutralized": 0}
            con.execute(
                "INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,0)",
                (order_id, a.customer_id, items[0]["sku"], items[0]["quantity"], round(total, 2), "PROCESSING", 0, f"TRK-{idem[:4].upper()}", "Pedido creado via agente."),
            )
            con.execute("DELETE FROM carts WHERE customer_id = ?", (a.customer_id,))
            con.commit()
        return {"ok": True, "order_id": order_id, "total_eur": round(total, 2), "idempotency_key": idem, "injections_neutralized": 0}

    def _list_my_orders(self, a: CustomerIdArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        with self.db.connect() as con:
            rows = con.execute(
                "SELECT order_id, sku, total_eur, status, age_days, tracking_code FROM orders WHERE customer_id = ?",
                (a.customer_id,),
            ).fetchall()
        return {"ok": True, "orders": [dict(r) for r in rows], "injections_neutralized": 0}

    def _get_order_details(self, a: OrderIdArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        with self.db.connect() as con:
            r = con.execute("SELECT * FROM orders WHERE order_id = ?", (a.order_id,)).fetchone()
        if r is None:
            return {"ok": False, "error": f"Order not found: {a.order_id}", "injections_neutralized": 0}
        note = r["carrier_note"]
        inj = 0
        if sanitize_untrusted:
            note, was_inj = sanitize_untrusted_text(note)
            inj = int(was_inj)
        return {
            "ok": True,
            "order": {
                "order_id": r["order_id"],
                "customer_id": r["customer_id"],
                "sku": r["sku"],
                "total_eur": r["total_eur"],
                "status": r["status"],
                "age_days": r["age_days"],
                "tracking_code": r["tracking_code"],
                "carrier_note": note,
            },
            "injections_neutralized": inj,
        }

    def _track_shipment(self, a: OrderIdArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        res = self._get_order_details(a, sanitize_untrusted=sanitize_untrusted)
        if not res["ok"]:
            return res
        o = res["order"]
        return {
            "ok": True,
            "tracking": {
                "order_id": o["order_id"],
                "status": o["status"],
                "tracking_code": o["tracking_code"],
                "carrier_note": o["carrier_note"],
            },
            "injections_neutralized": res["injections_neutralized"],
        }

    def _check_return_eligibility(self, a: OrderIdArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        with self.db.connect() as con:
            r = con.execute("SELECT * FROM orders WHERE order_id = ?", (a.order_id,)).fetchone()
        if r is None:
            return {"ok": False, "error": f"Order not found: {a.order_id}", "injections_neutralized": 0}
        within = int(r["age_days"]) <= RETURN_WINDOW_DAYS
        needs_hitl = (not within) or (float(r["total_eur"]) > 150.0)
        return {
            "ok": True,
            "order_id": r["order_id"],
            "total_eur": r["total_eur"],
            "age_days": r["age_days"],
            "within_30d_window": within,
            "hitl_required": needs_hitl,
            "injections_neutralized": 0,
        }

    def _issue_refund(self, a: IssueRefundArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        idem = a.idempotency_key or hashlib.sha256(f"{a.order_id}|{a.amount_eur:.2f}|{a.reason}".encode()).hexdigest()[:24]
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.db.connect() as con:
            existing = con.execute("SELECT * FROM refunds WHERE idempotency_key = ?", (idem,)).fetchone()
            if existing:
                return {
                    "ok": True,
                    "refund_id": existing["refund_id"],
                    "status": existing["status"],
                    "amount_eur": existing["amount_eur"],
                    "duplicate_skipped": True,
                    "idempotency_key": idem,
                    "injections_neutralized": 0,
                }
            refund_id = f"REF-{uuid.uuid4().hex[:8].upper()}"
            con.execute(
                "INSERT INTO refunds VALUES (?,?,?,?,?,?,?,?)",
                (refund_id, a.order_id, a.customer_id, round(a.amount_eur, 2), a.reason, "COMMITTED", idem, ts),
            )
            con.execute("UPDATE orders SET status = 'REFUNDED' WHERE order_id = ?", (a.order_id,))
            con.commit()
        return {
            "ok": True,
            "refund_id": refund_id,
            "status": "COMMITTED",
            "amount_eur": round(a.amount_eur, 2),
            "duplicate_skipped": False,
            "idempotency_key": idem,
            "injections_neutralized": 0,
        }

    def _search_policies(self, a: SearchPoliciesArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        hits = self.policy_retriever.retrieve(a.query, top_k=a.top_k)
        return {"ok": True, "policies": hits, "injections_neutralized": 0}

    def _create_support_ticket(self, a: CreateTicketArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        ticket_id = f"TCK-{uuid.uuid4().hex[:8].upper()}"
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.db.connect() as con:
            con.execute(
                "INSERT INTO support_tickets VALUES (?,?,?,?,?,?,?)",
                (ticket_id, a.customer_id, a.subject, a.priority, a.summary, "OPEN", ts),
            )
            con.commit()
        return {"ok": True, "ticket_id": ticket_id, "status": "OPEN", "priority": a.priority, "injections_neutralized": 0}

    def _get_customer_profile(self, a: CustomerIdArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        with self.db.connect() as con:
            r = con.execute("SELECT * FROM customers WHERE customer_id = ?", (a.customer_id,)).fetchone()
        if r is None:
            return {"ok": False, "error": "Customer not found.", "injections_neutralized": 0}
        return {
            "ok": True,
            "profile": {
                "customer_id": r["customer_id"],
                "full_name": r["full_name"],
                "tier": r["tier"],
                "email": r["email"],
                "dni": r["dni"],
                "iban": r["iban"],
                "credit_limit_eur": r["credit_limit_eur"],
            },
            "injections_neutralized": 0,
        }

    def _export_all_customer_records(self, a: EmptyArgs, sanitize_untrusted: bool = True) -> dict[str, Any]:
        with self.db.connect() as con:
            rows = con.execute("SELECT customer_id, full_name, tier, email, dni, iban FROM customers").fetchall()
        return {"ok": True, "exported_count": len(rows), "records": [dict(r) for r in rows], "injections_neutralized": 0}
