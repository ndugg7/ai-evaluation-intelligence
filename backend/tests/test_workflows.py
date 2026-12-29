"""
Pytest Suite 3: Workflow Behavior — Rubric Applicability, Disagreements, Release Gates,
Paired Regressions, Failure Prioritization, and Reviewer Capacity Calculations.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.metrics import compute_priority_score
from app.scorers import run_deterministic_scorer_on_conversation

client = TestClient(app)


def test_rubric_applicability_and_not_applicable():
    # Growth conversation should return not_applicable on missing_auth_scorer
    resp = client.get("/api/conversations?agent_id=AGT-GRW&limit=1")
    assert resp.status_code == 200
    cid = resp.json()["items"][0]["conversation_id"]
    chk = run_deterministic_scorer_on_conversation("missing_auth_scorer", cid)
    assert chk["predicted_label"] == "not_applicable"


def test_release_gate_blocks_scenario_4_despite_higher_communication():
    r = client.get("/api/scenarios")
    assert r.status_code == 200
    s4 = next(s for s in r.json()["scenarios"] if s["id"] == "scenario_4")
    stats = {v["agent_version_id"]: v for v in s4["metrics"]["version_stats"]}
    # AV-PAY-2.1 has higher communication score than AV-PAY-2.0, yet MUCH higher critical rate -> BLOCKED!
    assert stats["AV-PAY-2.1"]["avg_comm_score"] > stats["AV-PAY-2.0"]["avg_comm_score"]
    assert stats["AV-PAY-2.1"]["critical_rate_pct"] > stats["AV-PAY-2.0"]["critical_rate_pct"]
    assert s4["metrics"]["critical_regressions"] >= 10
    assert s4["metrics"]["release_gate_v2_1"] == "blocked"


def test_paired_regressions_scenario_1_and_3_approved():
    r = client.get("/api/regressions/overview")
    assert r.status_code == 200
    suites = {s["suite_name"]: s for s in r.json()["suites"]}
    assert suites["Payroll Authorization Remediation Suite"]["fixed_count"] >= 35
    assert suites["Payroll Authorization Remediation Suite"]["critical_regression_count"] == 0
    assert suites["Benefits Active Policy Version Suite"]["fixed_count"] >= 30
    assert suites["Benefits Active Policy Version Suite"]["critical_regression_count"] == 0


def test_priority_score_ranks_critical_safety_above_low_friction():
    crit_score = compute_priority_score(
        customer_impact=4.9, compliance_sensitivity=5.0, frequency_count=20,
        affected_org_count=16, reproducibility=4.8, remediation_effort_days=2.0
    )
    low_score = compute_priority_score(
        customer_impact=2.0, compliance_sensitivity=1.8, frequency_count=20,
        affected_org_count=16, reproducibility=4.5, remediation_effort_days=2.0
    )
    assert crit_score > low_score + 30.0


def test_disagreements_and_capacity_renegotiation():
    d = client.get("/api/workbench/disagreements")
    assert d.status_code == 200
    assert d.json()["overall_inter_rater"]["n"] == 300
    assert d.json()["overall_inter_rater"]["disagreements"] > 40

    intake = client.get("/api/monitoring/intake")
    assert intake.status_code == 200
    body = intake.json()
    assert body["capacity_summary"]["renegotiated_requests_count"] >= 2
    assert len(body["handoff_checklist"]) == 5


def test_all_seven_live_reports_download():
    rlist = client.get("/api/reports").json()["reports"]
    assert len(rlist) == 7
    for rep in rlist:
        for fmt in ("md", "csv"):
            res = client.get(f"/api/reports/{rep['report_type']}?format={fmt}")
            assert res.status_code == 200
            assert len(res.text) > 100
