"""Import records from the original Maina Empire SQLite ledger.
Legacy orders are deliberately imported as PENDING because the old app marked
orders SETTLED without independently verifying payment receipt.
Usage: python migrate_legacy.py /path/to/empire_ledger.db
"""
import sqlite3, sys
from decimal import Decimal
from app import app, db, Order, Outreach, Subsidiary

def main(path):
    src = sqlite3.connect(path); src.row_factory = sqlite3.Row
    with app.app_context():
        db.create_all()
        tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "orders" in tables:
            for r in src.execute("SELECT * FROM orders"):
                exists = Order.query.filter_by(notes=f"Imported legacy order #{r['id']}").first()
                if exists: continue
                db.session.add(Order(
                    pillar=r["pillar"] or "Legacy", subsidiary=r["subsidiary"] or "",
                    customer=r["customer"] or "Legacy customer", email=r["email"] or "",
                    amount_kes=Decimal(str(r["amount_kes"] or 0)),
                    expense_kes=Decimal(str(r["expense_kes"] or 0)),
                    delivery_ref=r["delivery_token"] or "", routing_tier=r["routing_tier"] or "",
                    payment_status="PENDING",
                    notes=f"Imported legacy order #{r['id']}; prior status: {r['payment_status'] or 'unknown'}"
                ))
        if "outreach_logs" in tables:
            for r in src.execute("SELECT * FROM outreach_logs"):
                db.session.add(Outreach(channel=r["channel"] or "Legacy", emails_sent=r["emails_sent"] or 0,
                    ad_spend_kes=Decimal(str(r["ad_spend_kes"] or 0)), notes="Imported from legacy ledger"))
        if "subsidiary_registry" in tables:
            for r in src.execute("SELECT * FROM subsidiary_registry"):
                if not Subsidiary.query.filter_by(code=r["code"]).first():
                    db.session.add(Subsidiary(code=r["code"], name=r["name"] or r["code"],
                        wave=r["wave"] or "Unscheduled", status=r["status"] or "PLANNED"))
        db.session.commit()
    src.close()
    print("Legacy import complete. Review imported orders and verify payment manually.")

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("Usage: python migrate_legacy.py /path/to/empire_ledger.db")
    main(sys.argv[1])
