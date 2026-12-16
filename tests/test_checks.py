"""A check that never fails proves nothing: here every rule is broken and its check must notice."""

from __future__ import annotations

import duckdb
import pytest
from conftest import NOT_TYPED

from planning_db.database import sql_files
from planning_db.library import load_checks, parse_header, run_checks

PLANNED_WARNINGS = {
    "unpriced_activities": 2,
    "untimed_activities": 1,
    "studies_without_entry_marker": 1,
}
FIRST_TYPED = "(SELECT min(appointment_id) FROM appointment WHERE status = 'CRF entered')"

# How to break each rule. Most damage is done to the data. A rule about a view needs a wrong view.
DAMAGE: dict[str, str] = {
    "everyone_has_appointments": """
        INSERT INTO subject BY NAME
        SELECT * REPLACE ('NEW-ALB-00001' AS subject_id) FROM subject
        WHERE mother_subject_id IS NULL LIMIT 1
    """,
    "executed_work_has_a_date": f"""
        UPDATE appointment SET performed_on = NULL, crf_entered_on = NULL
        WHERE appointment_id = {FIRST_TYPED}
    """,
    "time_travel": f"""
        UPDATE appointment SET performed_on = DATE '2026-12-15', crf_entered_on = NULL
        WHERE appointment_id = {FIRST_TYPED}
    """,
    "pending_forms": f"""
        UPDATE appointment SET {NOT_TYPED} WHERE appointment_id = {FIRST_TYPED}
    """,
    "activity_belongs_to_the_study": """
        UPDATE appointment
        SET activity_id = (SELECT min(activity_id) FROM activity WHERE study_code = 'BOREAL-102')
        WHERE appointment_id = (
            SELECT min(appointment_id) FROM appointment JOIN subject USING (subject_id)
            WHERE study_code = 'ATLAS-301'
        )
    """,
    "location_belongs_to_the_site": """
        UPDATE appointment
        SET location_id = (SELECT min(location_id) FROM location WHERE site_code = 'DUN')
        WHERE appointment_id = (
            SELECT min(appointment_id) FROM appointment JOIN subject USING (subject_id)
            WHERE site_code = 'ALB'
        )
    """,
    "open_days": f"""
        UPDATE calendar SET is_business_day = FALSE
        WHERE (site_code, calendar_date) = (
            SELECT (l.site_code, a.performed_on)
            FROM appointment AS a JOIN location AS l USING (location_id)
            WHERE a.appointment_id = {FIRST_TYPED}
        )
    """,
    "mothers_and_infants": """
        INSERT INTO subject BY NAME
        SELECT * REPLACE ('COR-ALB-TWIN' AS subject_id) FROM subject
        WHERE mother_subject_id IS NOT NULL LIMIT 1
    """,
    "exit_after_entry": """
        CREATE TABLE people AS SELECT * FROM mart.subject_timeline;
        UPDATE people SET exit_on = entry_on - 1
        WHERE subject_id = (SELECT min(subject_id) FROM people WHERE exit_on IS NOT NULL);
        CREATE OR REPLACE VIEW mart.subject_timeline AS SELECT * FROM people
    """,
    "balance_closes": """
        CREATE TABLE balance AS SELECT * FROM mart.subject_balance;
        UPDATE balance SET exits = exits + 1 WHERE month = DATE '2025-06-01' AND site_code = 'ALB';
        CREATE OR REPLACE VIEW mart.subject_balance AS SELECT * FROM balance
    """,
    "balance_matches_the_people": """
        CREATE TABLE balance AS SELECT * FROM mart.subject_balance;
        UPDATE balance SET closing = closing + 1 WHERE month = DATE '2026-11-01';
        CREATE OR REPLACE VIEW mart.subject_balance AS SELECT * FROM balance
    """,
    "validity_without_gaps": """
        UPDATE role_cost SET valid_to = valid_to - 1
        WHERE site_code = 'ALB' AND role_id = 'NURSE' AND valid_from = DATE '2025-01-01'
    """,
    "plans_stay_in_their_window": """
        UPDATE plan_version SET is_current = TRUE WHERE version_id = 'BUD-2026'
    """,
    "money_reconciles": """
        CREATE TABLE statement AS SELECT * FROM mart.pnl_month;
        UPDATE statement SET revenue_usd = revenue_usd + 0.01
        WHERE series = 'Actual' AND month = DATE '2025-06-01' AND study_code = 'LUMEN-118'
          AND site_code = 'ALB';
        CREATE OR REPLACE VIEW mart.pnl_month AS SELECT * FROM statement
    """,
    "unpriced_activities": """
        DELETE FROM activity_price
        WHERE activity_id = (SELECT min(activity_id) FROM activity WHERE study_code = 'ATLAS-301')
    """,
    "untimed_activities": """
        DELETE FROM time_standard
        WHERE activity_id = (SELECT min(activity_id) FROM activity WHERE study_code = 'ATLAS-301')
    """,
    "studies_without_entry_marker": """
        UPDATE activity SET milestone = 'Follow-up'
        WHERE study_code = 'ATLAS-301' AND milestone = 'First Activity'
    """,
}


def _without_the_filter_of_cancelled_studies() -> str:
    script = dict(sql_files("marts"))["30_value.sql"]
    rule = "WHERE st.status <> 'Cancelled'"
    assert script.count(rule) == 1
    return script.replace(rule, "")


DAMAGE["cancelled_studies_out"] = _without_the_filter_of_cancelled_studies()


def _failures(con: duckdb.DuckDBPyConnection, slug: str) -> int:
    check = next(check for check in load_checks() if check.slug == slug)
    return len(con.execute(check.sql).fetchall())


def test_every_check_has_a_way_to_break_its_rule():
    assert set(DAMAGE) == {check.slug for check in load_checks()}


@pytest.mark.parametrize("slug", [check.slug for check in load_checks()])
def test_a_broken_rule_is_noticed(scratch: duckdb.DuckDBPyConnection, slug: str):
    before = _failures(scratch, slug)
    scratch.execute(DAMAGE[slug])
    assert _failures(scratch, slug) > before


def test_a_plan_with_months_outside_its_window_is_noticed(scratch: duckdb.DuckDBPyConnection):
    scratch.execute(
        "UPDATE plan_version SET last_month = DATE '2026-06-01' WHERE version_id = 'BUD-2026'"
    )
    assert _failures(scratch, "plans_stay_in_their_window") > 0


def test_a_healthy_database_only_has_the_gaps_left_on_purpose(con: duckdb.DuckDBPyConnection):
    results = run_checks(con)
    assert [r.check.slug for r in results if r.status == "error"] == []
    warnings = {r.check.slug: r.failures for r in results if r.status == "warning"}
    assert warnings == PLANNED_WARNINGS


def test_the_result_keeps_a_few_of_the_bad_rows(scratch: duckdb.DuckDBPyConnection):
    scratch.execute(f"UPDATE appointment SET {NOT_TYPED} WHERE status = 'CRF entered'")
    result = next(r for r in run_checks(scratch, examples=3) if r.check.slug == "pending_forms")
    assert result.status == "error"
    assert result.failures > 1000
    assert len(result.examples) == 3


def test_a_check_needs_a_header_with_keys():
    assert parse_header("a.sql", "/*\ntitle: One: two\n*/\nSELECT 1") == (
        {"title": "One: two"},
        "SELECT 1\n",
    )
    with pytest.raises(ValueError, match="missing"):
        parse_header("a.sql", "SELECT 1")
    with pytest.raises(ValueError, match="without a key"):
        parse_header("a.sql", "/*\nno key here\n*/\nSELECT 1")
