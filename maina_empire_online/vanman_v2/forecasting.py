"""Transparent, assumption-driven revenue projections for Vanman workspaces."""
from math import isfinite


def build_revenue_forecast(history, monthly_growth_pct=0.0, periods=6):
    """Project revenue from observed monthly revenue; never invent a starting baseline."""
    try:
        growth = float(monthly_growth_pct)
    except (TypeError, ValueError):
        growth = 0.0
    if not isfinite(growth):
        growth = 0.0
    growth = max(-50.0, min(100.0, growth))
    values = []
    for value in history or []:
        try:
            amount = float(value or 0)
        except (TypeError, ValueError):
            amount = 0.0
        if isfinite(amount) and amount >= 0:\n            values.append(amount)
    baseline = sum(values[-6:]) / len(values[-6:]) if values else 0.0
    count = max(0, min(12, int(periods)))
    factor = 1.0 + growth / 100.0
    return [
        {"label": f"Month +{month}", "revenue": round(baseline * (factor ** month), 2)}
        for month in range(1, count + 1)
    ]
