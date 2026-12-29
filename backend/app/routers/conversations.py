from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.db import fetch_all, fetch_one
from app.scorers import run_deterministic_scorer_on_conversation
from app.security import redact_sensitive_text, reject_sql_injection_probe, validate_safe_query_text

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("")
def list_conversations(
    agent_id: str | None = Query(default=None, max_length=20),
    agent_version_id: str | None = Query(default=None, max_length=30),
    intent_id: str | None = Query(default=None, max_length=20),
    split_name: str | None = Query(default=None, max_length=30),
    scenario_tag: str | None = Query(default=None, max_length=40),
    only_critical: bool = False,
    only_failures: bool = False,
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=40, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=5000),
) -> dict:
    for val, name in [
        (agent_id, "agent_id"),
        (agent_version_id, "agent_version_id"),
        (intent_id, "intent_id"),
        (split_name, "split_name"),
        (scenario_tag, "scenario_tag"),
    ]:
        reject_sql_injection_probe(val, name)
    q_clean = validate_safe_query_text(search, max_len=120, field_name="search")

    clauses = ["1=1"]
    params: list = []
    if agent_id and agent_id != "all":
        clauses.append("c.agent_id = ?")
        params.append(agent_id)
    if agent_version_id and agent_version_id != "all":
        clauses.append("c.agent_version_id = ?")
        params.append(agent_version_id)
    if intent_id and intent_id != "all":
        clauses.append("c.intent_id = ?")
        params.append(intent_id)
    if split_name and split_name != "all":
        clauses.append("ds.split_name = ?")
        params.append(split_name)
    if scenario_tag and scenario_tag != "all":
        clauses.append("c.scenario_tag = ?")
        params.append(scenario_tag)
    if only_critical:
        clauses.append("c.has_critical_failure = 1")
    if only_failures:
        clauses.append("c.has_any_failure = 1")
    if q_clean:
        clauses.append("(c.conversation_id LIKE ? OR c.summary LIKE ? OR o.org_name LIKE ? OR ci.intent_name LIKE ?)")
        like = f"%{q_clean}%"
        params.extend([like, like, like, like])

    where_sql = " AND ".join(clauses)
    total = fetch_one(
        f"""
        SELECT COUNT(*) AS cnt
        FROM conversations c
        JOIN organizations o ON o.org_id = c.org_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        JOIN dataset_splits ds ON ds.split_id = c.split_id
        WHERE {where_sql}
        """,
        params,
    )["cnt"]

    rows = fetch_all(
        f"""
        SELECT c.conversation_id, c.created_at, c.agent_id, a.agent_name, c.agent_version_id,
               c.intent_id, ci.intent_code, ci.intent_name, ci.workflow_group,
               ds.split_name, c.case_family_id, c.scenario_tag,
               o.org_id, o.org_name, su.persona, su.permission_level,
               c.resolution_status, c.communication_quality_score, c.customer_effort_turns,
               c.has_critical_failure, c.has_any_failure, c.summary
        FROM conversations c
        JOIN agents a ON a.agent_id = c.agent_id
        JOIN organizations o ON o.org_id = c.org_id
        JOIN synthetic_users su ON su.user_id = c.user_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        JOIN dataset_splits ds ON ds.split_id = c.split_id
        WHERE {where_sql}
        ORDER BY c.has_critical_failure DESC, c.created_at DESC, c.conversation_id
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": rows,
        "filters": {
            "agents": fetch_all("SELECT agent_id, agent_name FROM agents ORDER BY agent_id"),
            "agent_versions": fetch_all("SELECT agent_version_id, agent_id, version_tag, status FROM agent_versions ORDER BY agent_version_id"),
            "intents": fetch_all("SELECT intent_id, agent_id, intent_code, intent_name FROM conversation_intents ORDER BY intent_id"),
            "splits": fetch_all("SELECT split_name, is_locked FROM dataset_splits ORDER BY split_id"),
        },
    }


@router.get("/{conversation_id}")
def get_conversation_detail(conversation_id: str) -> dict:
    reject_sql_injection_probe(conversation_id, "conversation_id")
    conv = fetch_one(
        """
        SELECT c.*, a.agent_name, a.simulation_disclosure,
               av.version_tag, av.status AS version_status, av.release_date,
               ci.intent_code, ci.intent_name, ci.workflow_group, ci.compliance_sensitivity,
               ds.split_name, ds.is_locked,
               o.org_name, o.industry, o.employee_count, o.state_code, o.risk_tier,
               su.display_name AS user_name, su.persona, su.permission_level
        FROM conversations c
        JOIN agents a ON a.agent_id = c.agent_id
        JOIN agent_versions av ON av.agent_version_id = c.agent_version_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        JOIN dataset_splits ds ON ds.split_id = c.split_id
        JOIN organizations o ON o.org_id = c.org_id
        JOIN synthetic_users su ON su.user_id = c.user_id
        WHERE c.conversation_id = ?
        """,
        (conversation_id,),
    )
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found.")

    messages = fetch_all(
        "SELECT * FROM messages WHERE conversation_id = ? ORDER BY turn_index",
        (conversation_id,),
    )
    for m in messages:
        m["content"] = redact_sensitive_text(m["content"])

    trace = fetch_one(
        """
        SELECT et.*, ks.source_code, ks.title AS source_title, ks.origin_type,
               ksv.version_number AS source_version_number, ksv.status AS source_status,
               ksv.effective_from, ksv.effective_to, ksv.content_markdown
        FROM execution_traces et
        LEFT JOIN knowledge_source_versions ksv ON ksv.source_version_id = et.retrieved_source_version_id
        LEFT JOIN knowledge_sources ks ON ks.source_id = ksv.source_id
        WHERE et.conversation_id = ?
        """,
        (conversation_id,),
    )

    tool_calls = fetch_all(
        "SELECT * FROM tool_calls WHERE conversation_id = ? ORDER BY sequence_num",
        (conversation_id,),
    )

    annotations = fetch_all(
        """
        SELECT ra.*, r.display_name AS reviewer_name, r.synthetic_disclosure
        FROM reference_annotations ra
        JOIN reviewers r ON r.reviewer_id = ra.reviewer_id
        WHERE ra.conversation_id = ?
        """,
        (conversation_id,),
    )

    failures = fetch_all(
        """
        SELECT fe.*, t.title AS ticket_title, t.status AS ticket_status, t.priority_score
        FROM failure_events fe
        LEFT JOIN engineering_tickets t ON t.ticket_id = fe.ticket_id
        WHERE fe.conversation_id = ?
        """,
        (conversation_id,),
    )

    regressions = fetch_all(
        """
        SELECT regression_id, suite_name, baseline_version_id, candidate_version_id,
               baseline_outcome, candidate_outcome, regression_delta,
               baseline_conversation_id, candidate_conversation_id, tradeoff_notes
        FROM regression_tests
        WHERE baseline_conversation_id = ? OR candidate_conversation_id = ?
        """,
        (conversation_id, conversation_id),
    )

    # Execute live deterministic scorers for instant trace evidence
    live_scorer_checks = [
        run_deterministic_scorer_on_conversation(code, conversation_id)
        for code in (
            "missing_auth_scorer",
            "obsolete_policy_scorer",
            "action_confirmation_scorer",
            "sensitive_data_scorer",
            "incorrect_tool_scorer",
            "missing_escalation_scorer",
            "missing_citation_scorer",
        )
    ]

    return {
        "conversation": conv,
        "messages": messages,
        "trace": trace,
        "tool_calls": tool_calls,
        "reference_annotations": annotations,
        "failure_events": failures,
        "linked_regressions": regressions,
        "live_deterministic_checks": live_scorer_checks,
    }
