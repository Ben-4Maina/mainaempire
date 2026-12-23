"""Workspace-scoped business performance, trend analysis and scenario forecasts."""
from datetime import date, timedelta
from math import isfinite


def _amount(value):
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return number if isfinite(number) else 0.0


def _growth(current, previous):
    if previous > 0:
        return round((current - previous) / previous * 100, 1)
    return None


def _row_date(row):
    metadata = row.get("metadata") or {}
    raw = metadata.get("expense_date") or metadata.get("transaction_date") or metadata.get("income_date") or metadata.get("record_date")
    if raw:
        try:
            return date.fromisoformat(str(raw)[:10])
        except (TypeError, ValueError):
            pass
    stamp = row.get("created_at")
    return stamp.date() if hasattr(stamp, "date") else stamp


def build_period_series(rows, today=None):
    """Build daily (30d), monthly (12m), and yearly (5y) cash-basis series."""
    today = today or date.today()
    clean = []
    for row in rows or []:
        day = _row_date(row)
        if not isinstance(day, date):
            continue
        kind = str(row.get("record_type") or "")
        status = str(row.get("status") or "").lower()
        amount = max(0.0, _amount(row.get("amount_kes")))
        if kind == "expense" and status != "completed":
            continue
        if kind == "income" and status in {"pending", "pending_review", "cancelled", "void"}:
            continue
        if kind not in {"income", "expense"}:
            continue
        clean.append((day, kind, amount))

    def aggregate(start, end, bucket):
        points = []
        cursor = start
        while cursor <= end:
            if bucket == "day":
                next_cursor = cursor + timedelta(days=1)
                label = cursor.strftime("%d %b")
            elif bucket == "month":
                next_cursor = date(cursor.year + (cursor.month == 12), 1 if cursor.month == 12 else cursor.month + 1, 1)
                label = cursor.strftime("%b %y")
            else:
                next_cursor = date(cursor.year + 1, 1, 1)
                label = str(cursor.year)
            income = sum(v for d, k, v in clean if cursor <= d < next_cursor and k == "income")
            expenses = sum(v for d, k, v in clean if cursor <= d < next_cursor and k == "expense")
            points.append({"label": label, "income": round(income, 2), "expenses": round(expenses, 2),
                           "profit": round(income - expenses, 2)})
            cursor = next_cursor
        return points

    day_start = today - timedelta(days=29)
    month_index = today.year * 12 + today.month - 1 - 11
    month_start = date(month_index // 12, month_index % 12 + 1, 1)
    year_start = date(today.year - 4, 1, 1)
    daily = aggregate(day_start, today, "day")
    monthly = aggregate(month_start, date(today.year, today.month, 1), "month")
    yearly = aggregate(year_start, date(today.year, 1, 1), "year")
    return {"daily": daily, "monthly": monthly, "yearly": yearly}


def infer_monthly_growth(values):
    """Estimate a bounded monthly trend from two three-month averages."""
    clean = [_amount(x) for x in (values or [])]
    if len(clean) < 6:
        return 0.0
    older = sum(clean[-6:-3]) / 3
    recent = sum(clean[-3:]) / 3
    if older <= 0 or recent <= 0:
        return 0.0
    rate = ((recent / older) ** (1 / 3) - 1) * 100
    return round(max(-15.0, min(15.0, rate)), 2)


def build_scenario_forecast(monthly_income, monthly_expenses, periods=12, growth_override=None):
    """Return cautious/base/upside cash-basis scenarios, without inventing a baseline."""
    income = [_amount(x) for x in (monthly_income or [])][-6:]
    expenses = [_amount(x) for x in (monthly_expenses or [])][-6:]
    count = max(1, min(12, int(periods)))
    inferred = infer_monthly_growth(income)
    try:
        base_growth = inferred if growth_override is None else float(growth_override)
    except (TypeError, ValueError):
        base_growth = inferred
    if not isfinite(base_growth):
        base_growth = inferred
    base_growth = max(-30.0, min(30.0, base_growth))
    expense_growth = infer_monthly_growth(expenses)
    income_base = sum(income) / len(income) if income else 0.0
    expense_base = sum(expenses) / len(expenses) if expenses else 0.0
    result = []
    for month in range(1, count + 1):
        row = {"month": month}
        for name, adjustment in (("cautious", -5.0), ("expected", 0.0), ("upside", 5.0)):
            inc_rate = max(-30.0, min(30.0, base_growth + adjustment))
            projected_income = income_base * ((1 + inc_rate / 100) ** month)
            projected_expenses = expense_base * ((1 + expense_growth / 100) ** month)
            row[name] = {
                "income": round(projected_income, 2),
                "expenses": round(projected_expenses, 2),
                "profit": round(projected_income - projected_expenses, 2),
            }
        result.append(row)
    observed_months = sum(1 for value in income if value > 0)
    confidence = "Insufficient history" if observed_months < 3 else ("Low" if observed_months < 5 else "Moderate")
    return {"months": result, "income_baseline": round(income_base, 2),
            "expense_baseline": round(expense_base, 2), "base_growth_pct": base_growth,
            "expense_growth_pct": expense_growth, "has_income_history": bool(income),
            "has_expense_history": bool(expenses), "observed_income_months": observed_months,
            "confidence_label": confidence}
