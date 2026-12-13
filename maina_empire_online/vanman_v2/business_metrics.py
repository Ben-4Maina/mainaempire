"""Transparent business operating metrics used by the ProfitPilot insights workspace."""
from math import isfinite


def _number(value, default=0.0):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if isfinite(result) and result >= 0 else default


def _ratio(numerator, denominator):
    return round((numerator / denominator) * 100, 2) if denominator > 0 else 0.0


def calculate_business_metrics(data):
    """Calculate operational KPIs from workspace-entered figures; no sample data."""
    revenue = _number(data.get("revenue"))
    cogs = _number(data.get("cost_of_goods"))
    operating = _number(data.get("operating_expenses"))
    taxes = _number(data.get("taxes"))
    interest = _number(data.get("interest"))
    fixed_costs = _number(data.get("fixed_costs"))
    selling_price = _number(data.get("selling_price"))
    variable_cost = _number(data.get("variable_cost_per_unit"))
    marketing = _number(data.get("marketing_spend"))
    new_customers = _number(data.get("new_customers"))
    average_order = _number(data.get("average_order_value"))
    purchases_per_year = _number(data.get("purchases_per_year"))
    retention_years = _number(data.get("retention_years"))
    cash = _number(data.get("cash_balance"))
    monthly_burn = _number(data.get("monthly_cash_burn"))
    leads = _number(data.get("leads"))
    won = min(_number(data.get("deals_won")), leads)
    attributed_revenue = _number(data.get("marketing_attributed_revenue"))
    daily_demand = _number(data.get("average_daily_units"))
    lead_time = _number(data.get("supplier_lead_days"))
    safety_stock = _number(data.get("safety_stock_units"))
    tickets = _number(data.get("tickets_total"))
    on_time = min(_number(data.get("tickets_on_time")), tickets)
    billable_hours = _number(data.get("billable_hours"))
    available_hours = _number(data.get("available_hours"))
    average_inventory = _number(data.get("average_inventory_value"))

    gross_profit = revenue - cogs
    operating_profit = gross_profit - operating
    net_profit = operating_profit - taxes - interest
    contribution = selling_price - variable_cost
    break_even_units = fixed_costs / contribution if contribution > 0 else None
    cac = marketing / new_customers if new_customers > 0 else None
    clv = average_order * purchases_per_year * retention_years * _ratio(gross_profit, revenue) / 100
    return {
        "gross_profit": round(gross_profit, 2),
        "operating_profit": round(operating_profit, 2),
        "net_profit": round(net_profit, 2),
        "gross_margin_pct": _ratio(gross_profit, revenue),
        "net_margin_pct": _ratio(net_profit, revenue),
        "break_even_units": round(break_even_units, 2) if break_even_units is not None else None,
        "customer_acquisition_cost": round(cac, 2) if cac is not None else None,
        "customer_lifetime_value": round(clv, 2),
        "clv_to_cac_ratio": round(clv / cac, 2) if cac and cac > 0 else None,
        "lead_conversion_pct": _ratio(won, leads),
        "return_on_ad_spend": round(attributed_revenue / marketing, 2) if marketing > 0 else None,
        "cash_runway_months": round(cash / monthly_burn, 2) if monthly_burn > 0 else None,
        "inventory_reorder_point_units": round(daily_demand * lead_time + safety_stock, 2),
        "support_sla_pct": _ratio(on_time, tickets),
        "team_utilization_pct": _ratio(billable_hours, available_hours),
        "inventory_turnover": round(cogs / average_inventory, 2) if average_inventory > 0 else None,
    }
