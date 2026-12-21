from pathlib import Path


APP_SOURCE = (
    Path(__file__).parents[1] / "vanman_v2" / "app.py"
).read_text(encoding="utf-8")


def test_workspace_navigation_is_grouped_and_keeps_core_destinations():
    for label in (
        "Work",
        "Money &amp; stock",
        "Customers &amp; team",
        "Insights &amp; automation",
        "Workspace settings",
    ):
        assert f"<summary>{label}</summary>" in APP_SOURCE
    for endpoint in (
        "url_for('dashboard')",
        "url_for('crm')",
        "url_for('vanman_finance_mvp.invoices')",
        "url_for('vanman_ops_mvp.field_service')",
        "url_for('vanman_automation.index')",
        "url_for('vanman_features.plan_center')",
    ):
        assert endpoint in APP_SOURCE


def test_dashboard_exposes_common_daily_quick_actions():
    for label in (
        "Create an invoice",
        "Record an expense",
        "Add a customer",
        "Schedule a job",
        "Review approvals",
        "Automate a routine",
    ):
        assert label in APP_SOURCE


def test_workspace_visual_refresh_is_responsive_and_accessible():
    assert "Vanman One workspace experience refresh" in APP_SOURCE
    assert '@media(max-width:640px)' in APP_SOURCE
    assert 'aria-label="Quick actions"' in APP_SOURCE


def test_dashboard_has_a_contextual_setup_checklist():
    for label in (
        "Business setup checklist",
        "Add your first customer",
        "Record your first sale",
        "Track your business expenses",
        "setup_progress",
    ):
        assert label in APP_SOURCE
