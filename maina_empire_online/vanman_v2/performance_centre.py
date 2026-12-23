"""Vanman Business Performance Centre routes and workspace-scoped analytics."""
import calendar
from datetime import date
from flask import abort, request
from sqlalchemy import text


def register(app, helpers):
    current_user = helpers["current_user"]
    require_login = helpers["require_login"]
    workspace = helpers["workspace"]
    user_db = helpers["user_db"]
    page = helpers["page"]

    @app.get("/app/analytics/performance")
    @require_login
    def business_performance():
        from vanman_v2.role_permissions import role_has_permission
        from vanman_v2.performance import _row_date, build_period_series, build_scenario_forecast

        user = current_user()
        w = workspace(user)
        if not role_has_permission(w.get("role"), "analytics.read"):
            abort(403)

        try:
            growth_override = float(request.args.get("growth")) if "growth" in request.args else None
        except (TypeError, ValueError):
            growth_override = None
        if growth_override is not None:
            growth_override = max(-30.0, min(30.0, growth_override))

        with user_db(user) as conn:
            records = [dict(row) for row in conn.execute(text("""
                select record_type, created_at at time zone 'Africa/Nairobi' as created_at, amount_kes, status, metadata
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid)
                   and product_key='profitpilot'
                   and record_type in ('income','expense','invoice')
                   and created_at >= now() - interval '5 years'
                 order by created_at asc
            """), {"w": w["id"]}).mappings()]
            local_today = conn.execute(text("select (now() at time zone 'Africa/Nairobi')::date")).scalar_one()
            invoice_rows = [dict(row) for row in conn.execute(text("""
                select amount_kes, metadata, status
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid)
                   and product_key='profitpilot' and record_type='invoice'
                   and lower(coalesce(status,'')) not in ('paid','cancelled','void')
            """), {"w": w["id"]}).mappings()]

        today = local_today
        series = build_period_series(records, today)
        completed_months = series["monthly"][:-1]
        monthly_income = [x["income"] for x in completed_months[-6:]]
        monthly_expenses = [x["expenses"] for x in completed_months[-6:]]
        forecast = build_scenario_forecast(monthly_income, monthly_expenses, 12, growth_override)

        def total(points, key):
            return round(sum(float(x.get(key) or 0) for x in points), 2)

        daily = series["daily"]
        monthly = series["monthly"]
        yearly = series["yearly"]
        current_day = daily[-1] if daily else {"income": 0, "expenses": 0, "profit": 0}
        previous_day = daily[-2] if len(daily) > 1 else {"income": 0, "expenses": 0, "profit": 0}
        current_month = monthly[-1] if monthly else {"income": 0, "expenses": 0, "profit": 0}
        previous_month = monthly[-2] if len(monthly) > 1 else {"income": 0, "expenses": 0, "profit": 0}
        current_year = yearly[-1] if yearly else {"income": 0, "expenses": 0, "profit": 0}

        def sum_rows(kind, start, end):
            amount = 0.0
            for row in records:
                day = _row_date(row)
                status = str(row.get("status") or "").lower()
                if day is None or not (start <= day <= end) or row.get("record_type") != kind:
                    continue
                if kind == "expense" and status != "completed":
                    continue
                if kind == "income" and status in {"pending", "pending_review", "cancelled", "void"}:
                    continue
                try:
                    amount += max(0.0, float(row.get("amount_kes") or 0))
                except (TypeError, ValueError):
                    continue
            return round(amount, 2)

        previous_month_year = today.year - (today.month == 1)
        previous_month_number = 12 if today.month == 1 else today.month - 1
        previous_month_start = date(previous_month_year, previous_month_number, 1)
        previous_month_end = date(previous_month_year, previous_month_number,
                                  min(today.day, calendar.monthrange(previous_month_year, previous_month_number)[1]))
        previous_month_income = sum_rows("income", previous_month_start, previous_month_end)
        previous_month_expenses = sum_rows("expense", previous_month_start, previous_month_end)
        previous_month = {"income": previous_month_income, "expenses": previous_month_expenses,
                          "profit": round(previous_month_income - previous_month_expenses, 2)}

        previous_year_end = date(today.year - 1, today.month,
                                 min(today.day, calendar.monthrange(today.year - 1, today.month)[1]))
        previous_year_income = sum_rows("income", date(today.year - 1, 1, 1), previous_year_end)
        previous_year_expenses = sum_rows("expense", date(today.year - 1, 1, 1), previous_year_end)
        previous_year = {"income": previous_year_income, "expenses": previous_year_expenses,
                         "profit": round(previous_year_income - previous_year_expenses, 2)}

        receivables = 0.0
        for invoice in invoice_rows:
            meta = invoice.get("metadata") or {}
            try:
                amount = max(0.0, float(invoice.get("amount_kes") or 0))
                paid = max(0.0, float(meta.get("paid_amount_kes") or 0))
            except (TypeError, ValueError):
                continue
            receivables += max(0.0, amount - paid)

        def growth(current, previous):
            return round((current - previous) / previous * 100, 1) if previous > 0 else None

        insights = []
        if not any(monthly_income):
            insights.append(("Start with real records", "Record daily sales or import your actual income. Forecasts stay at zero until you have a real baseline.", "neutral"))
        else:
            trend = growth(current_month["income"], previous_month["income"])
            if trend is not None and trend < -5:
                insights.append(("Revenue is slowing", f"Recorded income is {abs(trend):.1f}% lower than last month. Review lost sales and follow up open quotes.", "warning"))
            elif trend is not None and trend > 5:
                insights.append(("Revenue is growing", f"Recorded income is {trend:.1f}% higher than last month. Identify which customers or products drove the increase.", "positive"))
        expense_ratio = (current_month["expenses"] / current_month["income"] * 100) if current_month["income"] > 0 else None
        if expense_ratio is not None and expense_ratio > 80:
            insights.append(("Protect your margin", f"Recorded expenses are {expense_ratio:.1f}% of income this month. Review recurring costs and pricing.", "warning"))
        if receivables > 0:
            insights.append(("Collect outstanding invoices", f"KSh {receivables:,.2f} remains unpaid or partially paid. Follow up with customers before taking on new costs.", "action"))
        if current_month["profit"] < 0 and (current_month["income"] or current_month["expenses"]):
            insights.append(("Current month is loss-making", "Recorded expenses exceed recorded income. Check that all entries are correctly dated and review discretionary spending.", "warning"))

        peak = max([x["income"] for x in daily] + [x["expenses"] for x in daily] + [1])
        for point in daily:
            point["income_bar"] = max(1, round(point["income"] / peak * 100))
            point["expense_bar"] = max(1, round(point["expenses"] / peak * 100))
        monthly_peak = max([x["income"] for x in monthly] + [x["expenses"] for x in monthly] + [1])
        for point in monthly:
            point["income_bar"] = max(1, round(point["income"] / monthly_peak * 100))
            point["expense_bar"] = max(1, round(point["expenses"] / monthly_peak * 100))
        yearly_peak = max([x["income"] for x in yearly] + [x["expenses"] for x in yearly] + [1])
        for point in yearly:
            point["income_bar"] = max(1, round(point["income"] / yearly_peak * 100))
            point["expense_bar"] = max(1, round(point["expenses"] / yearly_peak * 100))

        expected = forecast["months"]
        last_expected = expected[-1] if expected else {"expected": {"income": 0, "expenses": 0, "profit": 0}}
        return page("Business performance & forecast", """
        <style>
        .perf-hero{padding:24px;border:1px solid #2d4565;border-radius:19px;background:linear-gradient(125deg,#101d31,#182e4d);margin-bottom:18px}
        .perf-hero h1{font-size:clamp(27px,4vw,38px);margin:7px 0}.perf-hero p{color:#afbed2;max-width:780px}
        .perf-links{display:flex;gap:9px;flex-wrap:wrap;margin-top:15px}
        .perf-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px;margin:16px 0}
        .perf-kpi,.perf-panel{background:#101a2b;border:1px solid #293c57;border-radius:15px;padding:17px;min-width:0}
        .perf-kpi span,.perf-kpi small{display:block;color:#9eafc6;font-size:12px}.perf-kpi strong{display:block;color:#f3f7ff;font-size:clamp(19px,2.6vw,27px);margin:7px 0;overflow-wrap:anywhere}
        .perf-kpi em{font-size:11px;color:#9eb6da;font-style:normal}.perf-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
        .perf-panel h2{font-size:18px;margin:0 0 4px}.perf-sub{font-size:12px;color:#9eafc6;margin:0 0 15px}
        .perf-bars{display:flex;align-items:end;gap:7px;height:190px;border-bottom:1px solid #30415b;padding:8px 0}
        .perf-col{height:100%;flex:1;min-width:0;display:flex;flex-direction:column;justify-content:end;align-items:center;gap:5px}
        .perf-pair{height:100%;display:flex;align-items:end;justify-content:center;gap:3px;width:100%}
        .perf-bar{width:42%;min-height:2px;border-radius:4px 4px 0 0}.perf-income{background:#5c91f4}.perf-expense{background:#e4a35b}
        .perf-col small{font-size:9px;color:#a6b5ca;white-space:nowrap;transform:rotate(-28deg);transform-origin:top center}
        .perf-legend{display:flex;gap:14px;font-size:11px;color:#aebbd0;margin-top:12px}.perf-dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}
        .perf-insight{border:1px solid #30425d;border-radius:12px;padding:13px;margin:9px 0;background:#111e30}.perf-insight strong{display:block;margin-bottom:4px}.perf-insight p{font-size:12px;color:#aebbd0;margin:0}
        .perf-insight.warning{border-color:#775d34}.perf-insight.positive{border-color:#28644e}.perf-insight.action{border-color:#345d86}
        .perf-table{width:100%;border-collapse:collapse}.perf-table th,.perf-table td{text-align:right;padding:10px 8px;border-bottom:1px solid #293c57;font-size:12px;white-space:nowrap}.perf-table th:first-child,.perf-table td:first-child{text-align:left}
        .perf-scroll{overflow-x:auto}.perf-form{display:flex;gap:10px;align-items:end;flex-wrap:wrap}.perf-form .field{flex:1;min-width:170px;margin:0}
        @media(max-width:760px){.perf-grid{grid-template-columns:1fr}.perf-panel{padding:13px}.perf-bars{gap:3px}.perf-col small{font-size:8px}.perf-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}
        </style>
        <section class=perf-hero><div class=eyebrow>VANMAN INTELLIGENCE · BUSINESS PERFORMANCE</div>
          <h1>Your business, measured and forecast.</h1>
          <p>See recorded income, costs and profit by day, month and year. Compare trends, understand what needs attention and explore transparent 12-month scenarios using your own workspace records.</p>
          <div class=perf-links><a class=button href="/app/finance">Open finance</a><a class="button secondary" href="/app/business-pulse">Open Business Pulse</a><a class="button secondary" href="/app/forecast">Revenue forecast</a></div>
        </section>
        <section class=perf-kpis>
          <article class=perf-kpi><span>Today's income</span><strong>KSh {{ '{:,.2f}'.format(current_day.income) }}</strong><small>Recorded today</small></article>
          <article class=perf-kpi><span>This month's income</span><strong>KSh {{ '{:,.2f}'.format(current_month.income) }}</strong><small>{% if month_growth is not none %}{{ month_growth }}% vs same dates last month{% else %}Not enough previous-period data{% endif %}</small></article>
          <article class=perf-kpi><span>This year's income</span><strong>KSh {{ '{:,.2f}'.format(current_year.income) }}</strong><small>{% if year_growth is not none %}{{ year_growth }}% vs same dates last year{% else %}Not enough previous-year data{% endif %}</small></article>
          <article class=perf-kpi><span>Today's net result</span><strong>KSh {{ '{:,.2f}'.format(current_day.profit) }}</strong><small>Income less completed expenses</small></article>
          <article class=perf-kpi><span>Monthly net result</span><strong>KSh {{ '{:,.2f}'.format(current_month.profit) }}</strong><small>Cash-basis management view</small></article>
          <article class=perf-kpi><span>Outstanding invoices</span><strong>KSh {{ '{:,.2f}'.format(receivables) }}</strong><small>Unpaid / partially paid balance</small></article>
        </section>
        <div class=perf-grid>
          <section class=perf-panel><h2>Daily performance</h2><p class=perf-sub>Last 30 days · KSh</p><div class=perf-bars>{% for p in daily %}<div class=perf-col><div class=perf-pair><div class="perf-bar perf-income" style="height:{{ p.income_bar }}%" title="Income KSh {{ '{:,.2f}'.format(p.income) }}"></div><div class="perf-bar perf-expense" style="height:{{ p.expense_bar }}%" title="Expenses KSh {{ '{:,.2f}'.format(p.expenses) }}"></div></div><small>{{ p.label }}</small></div>{% endfor %}</div><div class=perf-legend><span><i class="perf-dot perf-income"></i>Income</span><span><i class="perf-dot perf-expense"></i>Expenses</span></div></section>
          <section class=perf-panel><h2>Monthly performance</h2><p class=perf-sub>Last 12 months · KSh</p><div class=perf-bars>{% for p in monthly %}<div class=perf-col><div class=perf-pair><div class="perf-bar perf-income" style="height:{{ p.income_bar }}%" title="Income KSh {{ '{:,.2f}'.format(p.income) }}"></div><div class="perf-bar perf-expense" style="height:{{ p.expense_bar }}%" title="Expenses KSh {{ '{:,.2f}'.format(p.expenses) }}"></div></div><small>{{ p.label }}</small></div>{% endfor %}</div><div class=perf-legend><span><i class="perf-dot perf-income"></i>Income</span><span><i class="perf-dot perf-expense"></i>Expenses</span></div></section>
          <section class=perf-panel><h2>Yearly performance</h2><p class=perf-sub>Last 5 calendar years · KSh</p><div class=perf-bars>{% for p in yearly %}<div class=perf-col><div class=perf-pair><div class="perf-bar perf-income" style="height:{{ p.income_bar }}%" title="Income KSh {{ '{:,.2f}'.format(p.income) }}"></div><div class="perf-bar perf-expense" style="height:{{ p.expense_bar }}%" title="Expenses KSh {{ '{:,.2f}'.format(p.expenses) }}"></div></div><small>{{ p.label }}</small></div>{% endfor %}</div><div class=perf-legend><span><i class="perf-dot perf-income"></i>Income</span><span><i class="perf-dot perf-expense"></i>Expenses</span></div></section>
          <section class=perf-panel><h2>Growth & trends</h2><p class=perf-sub>Month-to-date and year-to-date compared with matching periods</p>
            <div class=perf-insight><strong>Daily income change</strong><p>{% if day_growth is not none %}{{ day_growth }}% compared with the previous day{% else %}A previous day with income is needed to calculate growth.{% endif %}</p></div>
            <div class=perf-insight><strong>Monthly income change</strong><p>{% if month_growth is not none %}{{ month_growth }}% compared with the same dates last month{% else %}A previous month with income is needed to calculate growth.{% endif %}</p></div>
            <div class=perf-insight><strong>Yearly income change</strong><p>{% if year_growth is not none %}{{ year_growth }}% compared with the same dates last year{% else %}A previous year with income is needed to calculate growth.{% endif %}</p></div>
            <div class=perf-insight><strong>Monthly expense change</strong><p>{% if expense_growth is not none %}{{ expense_growth }}% compared with the same dates last month{% else %}A previous month with expenses is needed to calculate change.{% endif %}</p></div>
          </section>
        </div>
        <section class=perf-panel style="margin-top:14px"><h2>12-month forecast</h2><p class=perf-sub>Three scenarios, built from the latest six months of actual income and completed expenses. Adjust the expected income growth assumption.</p>
          <form method=get class=perf-form><label class=field>Expected monthly income growth (%)<input type=number name=growth min=-30 max=30 step=0.5 value="{{ forecast.base_growth_pct }}"></label><button class=button>Update scenarios</button></form>
          <div class=perf-kpis><article class=perf-kpi><span>Expected month 12 income</span><strong>KSh {{ '{:,.2f}'.format(last_expected.expected.income) }}</strong><small>Scenario estimate</small></article><article class=perf-kpi><span>Expected month 12 net result</span><strong>KSh {{ '{:,.2f}'.format(last_expected.expected.profit) }}</strong><small>After projected expenses</small></article><article class=perf-kpi><span>Monthly income baseline</span><strong>KSh {{ '{:,.2f}'.format(forecast.income_baseline) }}</strong><small>Average of up to six completed months</small></article><article class=perf-kpi><span>Forecast confidence</span><strong>{{ forecast.confidence_label }}</strong><small>{{ forecast.observed_income_months }} months with recorded income in the forecast window</small></article></div>
          <div class=perf-scroll><table class=perf-table><thead><tr><th>Month</th><th>Cautious income</th><th>Expected income</th><th>Upside income</th><th>Expected expenses</th><th>Expected net</th></tr></thead><tbody>{% for p in forecast.months %}<tr><td>+{{ p.month }}</td><td>KSh {{ '{:,.0f}'.format(p.cautious.income) }}</td><td>KSh {{ '{:,.0f}'.format(p.expected.income) }}</td><td>KSh {{ '{:,.0f}'.format(p.upside.income) }}</td><td>KSh {{ '{:,.0f}'.format(p.expected.expenses) }}</td><td>KSh {{ '{:,.0f}'.format(p.expected.profit) }}</td></tr>{% endfor %}</tbody></table></div>
          <p class=perf-sub style="margin-top:13px">Forecast growth baseline: {{ forecast.base_growth_pct }}% per month; expense trend: {{ forecast.expense_growth_pct }}% per month. Scenarios differ by five percentage points. Forecasts are planning estimates, not promises or guaranteed results. With no historical income, the income forecast remains zero.</p>
        </section>
        <section class=perf-panel style="margin-top:14px"><h2>Recommended next actions</h2>
          {% for item in insights %}<article class="perf-insight {{ item[2] }}"><strong>{{ item[0] }}</strong><p>{{ item[1] }}</p></article>{% else %}<p class=perf-sub>No urgent financial signal found in the recorded data. Keep entries current for more useful trends.</p>{% endfor %}
        </section>
        <p class=perf-sub style="margin-top:14px">This management dashboard uses workspace-entered income and expenses. It is not a bank feed, audited accounts, tax calculation or guarantee of future performance. Ensure all cash, card and M-Pesa transactions are entered and approved. Currency: KSh.</p>
        """, current_day=current_day, current_month=current_month, current_year=current_year,
        day_growth=growth(current_day["income"], previous_day["income"]),
        month_growth=growth(current_month["income"], previous_month["income"]),
        year_growth=growth(current_year["income"], previous_year["income"]),
        expense_growth=growth(current_month["expenses"], previous_month["expenses"]),
        daily=daily, monthly=monthly, yearly=yearly, forecast=forecast,
        last_expected=last_expected, receivables=receivables, insights=insights, w=w)
