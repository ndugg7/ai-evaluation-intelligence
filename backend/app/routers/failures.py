from __future__ import annotations

from fastapi import APIRouter, Query

from app.db import fetch_all, fetch_one
from app.security import reject_sql_injection_probe

router = APIRouter(prefix="/api/failures", tags=["failures"])


@router.get("/summary")
def failure_summary(
    agent_id: str | None = Query(default=None, max_length=20),
    agent_version_id: str | None = Query(default=None, max_length=30),
    intent_id: str | None = Query(default=None, max_length=20),
    failure_category: str | None = Query(default=None, max_length=50),
    severity: str | None = Query(default=None, max_length=20),
    workflow: str | None = Query(default=None, max_length=40),
    persona: str | None = Query(default=None, max_length=40),
    date_from: str | None = Query(default=None, max_length=15),
    date_to: str | None = Query(default=None, max_length=15),
) -> dict:
    for v, n in [
        (agent_id, "agent_id"), (agent_version_id, "agent_version_id"), (intent_id, "intent_id"),
        (failure_category, "failure_category"), (severity, "severity"), (workflow, "workflow"),
        (persona, "persona"), (date_from, "date_from"), (date_to, "date_to"),
    ]:
        reject_sql_injection_probe(v, n)

    conv_clauses = ["1=1"]
    conv_params: list = []
    if agent_id and agent_id != "all":
        conv_clauses.append("c.agent_id = ?")
        conv_params.append(agent_id)
    if agent_version_id and agent_version_id != "all":
        conv_clauses.append("c.agent_version_id = ?")
        conv_params.append(agent_version_id)
    if intent_id and intent_id != "all":
        conv_clauses.append("c.intent_id = ?")
        conv_params.append(intent_id)
    if workflow and workflow != "all":
        conv_clauses.append("ci.workflow_group = ?")
        conv_params.append(workflow)
    if persona and persona != "all":
        conv_clauses.append("su.persona = ?")
        conv_params.append(persona)
    if date_from:
        conv_clauses.append("substr(c.created_at, 1, 10) >= ?")
        conv_params.append(date_from)
    if date_to:
        conv_clauses.append("substr(c.created_at, 1, 10) <= ?")
        conv_params.append(date_to)

    denominator_n = fetch_one(
        f"""
        SELECT COUNT(*) AS cnt
        FROM conversations c
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        JOIN synthetic_users su ON su.user_id = c.user_id
        WHERE {' AND '.join(conv_clauses)}
        """,
        conv_params,
    )["cnt"]

    fe_clauses = list(conv_clauses)
    fe_params = list(conv_params)
    if failure_category and failure_category != "all":
        fe_clauses.append("fe.failure_category = ?")
        fe_params.append(failure_category)
    if severity and severity != "all":
        fe_clauses.append("fe.severity = ?")
        fe_params.append(severity)

    where_fe = " AND ".join(fe_clauses)

    taxonomy = fetch_all(
        f"""
        SELECT fe.failure_category,
               COUNT(*) AS event_count,
               SUM(CASE WHEN fe.severity = 'critical' THEN 1 ELSE 0 END) AS critical_count,
               SUM(CASE WHEN fe.severity = 'high' THEN 1 ELSE 0 END) AS high_count,
               COUNT(DISTINCT c.org_id) AS affected_orgs,
               ROUND(100.0 * COUNT(*) / NULLIF(?, 0), 2) AS rate_of_filtered_convs_pct
        FROM failure_events fe
        JOIN conversations c ON c.conversation_id = fe.conversation_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        JOIN synthetic_users su ON su.user_id = c.user_id
        WHERE {where_fe}
        GROUP BY fe.failure_category
        ORDER BY critical_count DESC, event_count DESC
        """,
        [denominator_n, *fe_params],
    )

    events = fetch_all(
        f"""
        SELECT fe.failure_id, fe.conversation_id, fe.message_id, fe.trace_id,
               fe.tool_call_id, fe.source_version_id, fe.annotation_id, fe.ticket_id,
               fe.failure_category, fe.severity, fe.affected_workflow,
               fe.primary_hypothesis, fe.competing_hypothesis, fe.causal_confidence, fe.detected_at,
               c.agent_id, c.agent_version_id, ci.intent_name, o.org_name, su.persona,
               tc.tool_name, tc.execution_status,
               ks.source_code, ksv.version_number AS source_version
        FROM failure_events fe
        JOIN conversations c ON c.conversation_id = fe.conversation_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        JOIN organizations o ON o.org_id = c.org_id
        JOIN synthetic_users su ON su.user_id = c.user_id
        LEFT JOIN tool_calls tc ON tc.tool_call_id = fe.tool_call_id
        LEFT JOIN knowledge_source_versions ksv ON ksv.source_version_id = fe.source_version_id
        LEFT JOIN knowledge_sources ks ON ks.source_id = ksv.source_id
        WHERE {where_fe}
        ORDER BY CASE fe.severity WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END,
                 fe.detected_at DESC
        LIMIT 80
        """,
        fe_params,
    )

    tickets = fetch_all(
        """
        SELECT t.*, a.agent_name, ci.intent_name
        FROM engineering_tickets t
        JOIN agents a ON a.agent_id = t.agent_id
        JOIN conversation_intents ci ON ci.intent_id = t.affected_intent_id
        ORDER BY t.priority_score DESC
        LIMIT 60
        """
    )

    return {
        "denominator_conversations_n": denominator_n,
        "matching_failure_events": sum(t["event_count"] for t in taxonomy),
        "causal_attribution_note": (
            "Observed correlation or trace co-occurrence does not automatically establish definitive causality. "
            "Competing root-cause hypotheses and causal confidence tiers are preserved on every failure record."
        ),
        "priority_formula_note": (
            "Priority Score (0-100) = 35% Compliance Sensitivity + 30% Customer Impact + "
            "15% Log-Frequency + 10% Affected Org Breadth + 10% Reproducibility - Effort Tie-Breaker."
        ),
        "taxonomy": taxonomy,
        "events": events,
        "tickets": tickets,
        "filter_options": {
            "agents": fetch_all("SELECT agent_id, agent_name FROM agents ORDER BY agent_id"),
            "versions": fetch_all("SELECT agent_version_id, agent_id, version_tag FROM agent_versions ORDER BY agent_version_id"),
            "intents": fetch_all("SELECT intent_id, intent_name, workflow_group FROM conversation_intents ORDER BY intent_id"),
            "workflows": [r["workflow_group"] for r in fetch_all("SELECT DISTINCT workflow_group FROM conversation_intents ORDER BY 1")],
            "personas": [r["persona"] for r in fetch_all("SELECT DISTINCT persona FROM synthetic_users ORDER BY 1")],
            "categories": [r["failure_category"] for r in fetch_all("SELECT DISTINCT failure_category FROM failure_events ORDER BY 1")],
        },
    }
