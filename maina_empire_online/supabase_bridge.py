"""Optional, server-side bridge from Vanman's legacy Flask IDs to Supabase.

This module deliberately does not replace Flask-SQLAlchemy or Flask-Login.
It is inactive unless SUPABASE_DB_URL is configured. Never expose that URL,
a service-role key, or this database connection to browser/client code.
"""
from __future__ import annotations

import json
import os
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


class SupabaseBridge:
    def __init__(self, database_url: str | None = None) -> None:
        self.database_url = (database_url or os.getenv("SUPABASE_DB_URL", "")).strip()
        self.engine: Engine | None = None
        if self.database_url:
            parsed = urlsplit(self.database_url)
            if parsed.scheme not in ("postgresql", "postgres"):
                raise ValueError("SUPABASE_DB_URL must be a PostgreSQL URI")
            self.engine = create_engine(
                self.database_url.replace("postgres://", "postgresql://", 1),
                pool_pre_ping=True,
                pool_size=2,
                max_overflow=2,
                pool_recycle=300,
                future=True,
            )

    @property
    def configured(self) -> bool:
        return self.engine is not None

    def health(self) -> dict[str, Any]:
        if self.engine is None:
            return {"configured": False, "connected": False}
        with self.engine.connect() as conn:
            conn.execute(text("select 1"))
        return {"configured": True, "connected": True}

    def ensure_organization(self, name: str, slug: str) -> str:
        """Create or retrieve an organization; returns its UUID as text."""
        self._require_engine()
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                insert into public.organizations (name, slug)
                values (:name, :slug)
                on conflict (slug) do update set
                    name = excluded.name, updated_at = now()
                returning id::text
            """), {"name": name.strip(), "slug": slug.strip().lower()})
            return result.scalar_one()

    def link_legacy_user(self, organization_id: str, app_user_id: int,
                         role: str = "member") -> None:
        """Link an existing Flask User.id without requiring Supabase Auth."""
        self._require_engine()
        if role not in {"owner", "admin", "manager", "member", "viewer"}:
            raise ValueError("Invalid organization role")
        with self.engine.begin() as conn:
            conn.execute(text("""
                insert into public.organization_members
                    (organization_id, app_user_id, role)
                values (cast(:org_id as uuid), :user_id, :role)
                on conflict (organization_id, app_user_id)
                    where app_user_id is not null
                do update set role = excluded.role
            """), {"org_id": organization_id, "user_id": int(app_user_id),
                   "role": role})

    def create_order(self, organization_id: str, legacy_customer_id: int,
                     amount_kes: Decimal | str | int, requirements: dict | None = None,
                     service_id: str | None = None) -> str:
        """Create a pending-payment order; this never marks payment as successful."""
        self._require_engine()
        amount = Decimal(str(amount_kes))
        if not amount.is_finite() or amount < 0:
            raise ValueError("Order amount must be a non-negative finite KES amount")
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                insert into public.orders
                    (organization_id, legacy_customer_id, service_id, status,
                     amount_kes, currency, customer_requirements)
                values (cast(:org_id as uuid), :customer_id,
                        cast(:service_id as uuid), 'pending_payment',
                        :amount, 'KES', cast(:requirements as jsonb))
                returning id::text
            """), {
                "org_id": organization_id, "customer_id": int(legacy_customer_id),
                "service_id": service_id, "amount": amount,
                "requirements": json.dumps(requirements or {}),
            })
            return result.scalar_one()

    def record_payment_attempt(self, order_id: str, provider: str,
                               amount_kes: Decimal | str | int,
                               provider_reference: str | None = None) -> str:
        """Record an initiated payment only; webhook verification is separate."""
        self._require_engine()
        if provider not in {"paystack", "mpesa", "stripe", "other"}:
            raise ValueError("Unsupported payment provider")
        amount = Decimal(str(amount_kes))
        if not amount.is_finite() or amount < 0:
            raise ValueError("Payment amount must be non-negative")
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                insert into public.payments
                    (order_id, provider, provider_reference, amount_kes, status)
                values (cast(:order_id as uuid), :provider, :reference,
                        :amount, 'initiated')
                returning id::text
            """), {"order_id": order_id, "provider": provider,
                   "reference": provider_reference, "amount": amount})
            return result.scalar_one()

    def queue_delivery_after_verified_payment(self, order_id: str) -> bool:
        """Queue exactly once, but only after a successful verified payment row."""
        self._require_engine()
        with self.engine.begin() as conn:
            paid = conn.execute(text("""
                select 1 from public.payments
                where order_id = cast(:order_id as uuid)
                  and status = 'success' and verified_at is not null
                limit 1
            """), {"order_id": order_id}).first()
            if not paid:
                return False
            result = conn.execute(text("""
                insert into public.deliveries (order_id, status)
                values (cast(:order_id as uuid), 'queued')
                on conflict (order_id) do nothing
            """), {"order_id": order_id})
            conn.execute(text("""
                update public.orders
                set status = 'queued', updated_at = now()
                where id = cast(:order_id as uuid)
                  and status in ('paid', 'queued')
            """), {"order_id": order_id})
            return result.rowcount == 1

    def _require_engine(self) -> None:
        if self.engine is None:
            raise RuntimeError("Supabase bridge is not configured")

    def close(self) -> None:
        if self.engine is not None:
            self.engine.dispose()
            self.engine = None
