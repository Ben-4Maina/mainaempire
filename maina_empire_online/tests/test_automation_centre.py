from vanman_v2.automation_centre import (
    TRIGGERS, SCHEDULE_MINUTES, validate_rule, _metadata,
    RULE_ACTIVE_STATUS, RULE_PAUSED_STATUS, RUN_RECORD_STATUS,
    _rule_status, _run_outcome,
)


def test_supported_triggers_have_defined_schedules():
    assert set(TRIGGERS) == {"manual", "low_stock", "invoice_overdue", "daily_summary"}
    assert SCHEDULE_MINUTES == {
        "low_stock": 60,
        "invoice_overdue": 60,
        "daily_summary": 1440,
    }


def test_validate_rule_accepts_internal_automation_templates():
    rule = validate_rule("Daily report", "daily_summary", "")
    assert rule["trigger"] == "daily_summary"
    assert rule["title"] == "Daily report"


def test_validate_rule_requires_instructions_for_manual_tasks():
    try:
        validate_rule("Follow up", "manual", "")
    except ValueError as exc:
        assert "Describe the task" in str(exc)
    else:
        raise AssertionError("Manual rules must require task instructions.")


def test_validate_rule_rejects_unknown_triggers_and_oversized_text():
    for trigger, details in (("external_webhook", "task"), ("manual", "x" * 1201)):
        try:
            validate_rule("A valid title", trigger, details)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid automation configuration was accepted.")


def test_metadata_parser_is_fail_closed():
    assert _metadata('{"trigger":"manual"}') == {"trigger": "manual"}
    assert _metadata("not-json") == {}
    assert _metadata(["not", "an", "object"]) == {}



def test_automation_rule_states_match_suite_record_database_constraint():
    # v2_suite_records permits open/in_progress/completed/cancelled only.
    assert _rule_status(True) == RULE_ACTIVE_STATUS == "open"
    assert _rule_status(False) == RULE_PAUSED_STATUS == "cancelled"


def test_no_action_run_keeps_valid_persisted_status_and_separate_outcome():
    assert RUN_RECORD_STATUS == "completed"
    assert _run_outcome(0) == "no_actions"
    assert _run_outcome(1) == "completed"
