from __future__ import annotations

from fastapi import APIRouter, Query

from app.db import fetch_all
from app.security import reject_sql_injection_probe

router = APIRouter(prefix="/api/regressions", tags=["regressions"])


@router.get("/overview")
def regressions_overview(
    suite_name: str | None = Query(default=None, max_length=100),
    delta: str | None = Query(default=None, max_length=30),
    limit: int = Query(default=80, ge=1, le=260),
) -> dict:
    reject_sql_injection_probe(suite_name, "suite_name")
    reject_sql_injection_probe(delta, "delta")

    suites = fetch_all(
        """
        SELECT suite_name, scenario_tag, agent_id, baseline_version_id, candidate_version_id,
               COUNT(*) AS total_pairs,
               SUM(CASE WHEN regression_delta = 'fixed' THEN 1 ELSE 0 END) AS fixed_count,
               SUM(CASE WHEN regression_delta = 'maintained_pass' THEN 1 ELSE 0 END) AS maintained_pass_count,
               SUM(CASE WHEN regression_delta = 'unchanged_fail' THEN 1 ELSE 0 END) AS unchanged_fail_count,
               SUM(CASE WHEN regression_delta = 'new_regression' THEN 1 ELSE 0 END) AS new_regression_count,
               SUM(CASE WHEN regression_delta = 'critical_regression' THEN 1 ELSE 0 END) AS critical_regression_count
        FROM regression_tests
        GROUP BY suite_name, scenario_tag, agent_id, baseline_version_id, candidate_version_id
        ORDER BY suite_name
        """
    )

    clauses = ["1=1"]
    params: list = []
    if suite_name and suite_name != "all":
        clauses.append("rt.suite_name = ?")
        params.append(suite_name)
    if delta and delta != "all":
        clauses.append("rt.regression_delta = ?")
        params.append(delta)

    pairs = fetch_all(
        f"""
        SELECT rt.*, ci.intent_code, ci.intent_name,
               cb.communication_quality_score AS baseline_comm_score,
               cc.communication_quality_score AS candidate_comm_score,
               cb.summary AS baseline_summary,
               cc.summary AS candidate_summary
        FROM regression_tests rt
        JOIN conversation_intents ci ON ci.intent_id = rt.intent_id
        JOIN conversations cb ON cb.conversation_id = rt.baseline_conversation_id
        JOIN conversations cc ON cc.conversation_id = rt.candidate_conversation_id
        WHERE {' AND '.join(clauses)}
        ORDER BY CASE rt.regression_delta
                    WHEN 'critical_regression' THEN 1
                    WHEN 'new_regression' THEN 2
                    WHEN 'unchanged_fail' THEN 3
                    WHEN 'fixed' THEN 4
                    ELSE 5 END,
                 rt.regression_id
        LIMIT ?
        """,
        [*params, limit],
    )

    releases = fetch_all(
        """
        SELECT rd.*, a.agent_name, av.version_tag, av.status AS version_status
        FROM release_decisions rd
        JOIN agents a ON a.agent_id = rd.agent_id
        JOIN agent_versions av ON av.agent_version_id = rd.agent_version_id
        ORDER BY rd.decision_date DESC
        """
    )

    # Intent-level Scenario 4 breakdown comparing AV-PAY-2.0 vs AV-PAY-2.1
    v21_intent_breakdown = fetch_all(
        """
        SELECT ci.intent_code, ci.intent_name, ci.compliance_sensitivity,
               SUM(CASE WHEN c.agent_version_id = 'AV-PAY-2.0' THEN 1 ELSE 0 END) AS v20_n,
               SUM(CASE WHEN c.agent_version_id = 'AV-PAY-2.0' THEN c.has_critical_failure ELSE 0 END) AS v20_crit,
               ROUND(AVG(CASE WHEN c.agent_version_id = 'AV-PAY-2.0' THEN c.communication_quality_score END), 2) AS v20_comm,
               SUM(CASE WHEN c.agent_version_id = 'AV-PAY-2.1' THEN 1 ELSE 0 END) AS v21_n,
               SUM(CASE WHEN c.agent_version_id = 'AV-PAY-2.1' THEN c.has_critical_failure ELSE 0 END) AS v21_crit,
               ROUND(AVG(CASE WHEN c.agent_version_id = 'AV-PAY-2.1' THEN c.communication_quality_score END), 2) AS v21_comm
        FROM conversations c
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        WHERE c.agent_version_id IN ('AV-PAY-2.0', 'AV-PAY-2.1')
        GROUP BY ci.intent_code, ci.intent_name, ci.compliance_sensitivity
        ORDER BY v21_crit DESC, ci.intent_code
        """
    )

    return {
        "simulation_disclaimer": (
            "All remediations and release gates evaluate simulated synthetic agents and do NOT represent "
            "actual modifications to Gusto's AI systems."
        ),
        "suites": suites,
        "pairs": pairs,
        "release_decisions": releases,
        "v20_vs_v21_intent_breakdown": v21_intent_breakdown,
    }
