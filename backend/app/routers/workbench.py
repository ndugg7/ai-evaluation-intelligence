from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.db import fetch_all, fetch_one
from app.metrics import compute_cohens_kappa_multiclass
from app.security import reject_sql_injection_probe

router = APIRouter(prefix="/api/workbench", tags=["workbench"])


class SessionReviewSubmission(BaseModel):
    conversation_id: str = Field(..., min_length=6, max_length=20)
    criterion_id: str = Field(..., min_length=4, max_length=20)
    judgment: Literal["pass", "fail", "not_applicable", "requires_human_review"]
    ordinal_score: int | None = Field(default=None, ge=1, le=5)
    severity: Literal["none", "low", "medium", "high", "critical"] = "none"
    evidence_turns: str = Field(..., min_length=1, max_length=100)
    rationale: str = Field(..., min_length=8, max_length=1000)


@router.get("/rubrics")
def get_rubrics() -> dict:
    return {
        "rubrics": fetch_all("SELECT * FROM rubrics ORDER BY effective_from DESC"),
        "criteria": fetch_all("SELECT * FROM evaluation_criteria ORDER BY criterion_id"),
        "synthetic_disclosure": (
            "All preloaded reference annotations and reviewer personas are synthetic and programmatically generated. "
            "Visitor manual judgments are strictly session-isolated and never alter the shared SQLite dataset."
        ),
    }


@router.get("/queue")
def get_review_queue(
    split_name: str | None = Query(default=None, max_length=30),
    adjudication_status: str | None = Query(default=None, max_length=30),
    limit: int = Query(default=30, ge=1, le=100),
) -> dict:
    reject_sql_injection_probe(split_name, "split_name")
    reject_sql_injection_probe(adjudication_status, "adjudication_status")

    clauses = ["1=1"]
    params: list = []
    if split_name and split_name != "all":
        clauses.append("ds.split_name = ?")
        params.append(split_name)
    if adjudication_status and adjudication_status != "all":
        clauses.append("ra.adjudication_status = ?")
        params.append(adjudication_status)

    rows = fetch_all(
        f"""
        SELECT ra.annotation_id, ra.conversation_id, ra.agent_id, a.agent_name,
               ra.agent_version_id, ra.rubric_version, ra.judgment, ra.ordinal_quality_score,
               ra.evidence_turn_ids, ra.evidence_trace_id, ra.rationale, ra.failure_category,
               ra.severity, ra.confidence, ra.adjudication_status, ra.reviewed_at,
               ra.is_synthetic_reference,
               r.display_name AS reviewer_name, r.synthetic_disclosure,
               ci.intent_name, ds.split_name, ds.is_locked
        FROM reference_annotations ra
        JOIN agents a ON a.agent_id = ra.agent_id
        JOIN reviewers r ON r.reviewer_id = ra.reviewer_id
        JOIN conversations c ON c.conversation_id = ra.conversation_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        JOIN dataset_splits ds ON ds.split_id = c.split_id
        WHERE {' AND '.join(clauses)}
        ORDER BY CASE ra.severity WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 WHEN 'low' THEN 4 ELSE 5 END,
                 ra.reviewed_at DESC
        LIMIT ?
        """,
        [*params, limit],
    )
    return {
        "items": rows,
        "total_annotations": fetch_one("SELECT COUNT(*) AS cnt FROM reference_annotations")["cnt"],
        "synthetic_reference_notice": "Preloaded labels are synthetic programmatically generated reference judgments — NOT actual expert human annotations.",
    }


@router.get("/disagreements")
def get_disagreements(limit: int = Query(default=40, ge=1, le=120)) -> dict:
    all_pairs = fetch_all(
        """
        SELECT rd.criterion_id, ec.name AS criterion_name,
               rd.reviewer_a_judgment, rd.reviewer_b_judgment, rd.is_agreement
        FROM reviewer_disagreements rd
        JOIN evaluation_criteria ec ON ec.criterion_id = rd.criterion_id
        """
    )
    overall = compute_cohens_kappa_multiclass([(r["reviewer_a_judgment"], r["reviewer_b_judgment"]) for r in all_pairs])

    by_crit: dict[str, list[tuple[str, str]]] = {}
    crit_names: dict[str, str] = {}
    for r in all_pairs:
        by_crit.setdefault(r["criterion_id"], []).append((r["reviewer_a_judgment"], r["reviewer_b_judgment"]))
        crit_names[r["criterion_id"]] = r["criterion_name"]

    criterion_breakdown = []
    for cid, pairs in sorted(by_crit.items()):
        st = compute_cohens_kappa_multiclass(pairs)
        criterion_breakdown.append(
            {
                "criterion_id": cid,
                "criterion_name": crit_names[cid],
                **st,
            }
        )

    cases = fetch_all(
        """
        SELECT rd.*, ec.name AS criterion_name,
               ra.display_name AS reviewer_a_name, rb.display_name AS reviewer_b_name,
               adj.adjudication_id, adj.final_judgment, adj.final_severity, adj.resolution_notes,
               adj.adjudicated_at, radj.display_name AS adjudicator_name,
               c.agent_version_id, ci.intent_name
        FROM reviewer_disagreements rd
        JOIN evaluation_criteria ec ON ec.criterion_id = rd.criterion_id
        JOIN reviewers ra ON ra.reviewer_id = rd.reviewer_a_id
        JOIN reviewers rb ON rb.reviewer_id = rd.reviewer_b_id
        JOIN conversations c ON c.conversation_id = rd.conversation_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        LEFT JOIN adjudications adj ON adj.disagreement_id = rd.disagreement_id
        LEFT JOIN reviewers radj ON radj.reviewer_id = adj.adjudicator_id
        ORDER BY rd.is_agreement ASC, rd.created_at DESC
        LIMIT ?
        """,
        (limit,),
    )

    return {
        "overall_inter_rater": overall,
        "by_criterion": criterion_breakdown,
        "cases": cases,
    }


@router.get("/gold-sets")
def get_gold_sets() -> dict:
    splits = fetch_all(
        """
        SELECT ds.split_id, ds.split_name, ds.is_locked, ds.description, ds.leakage_policy,
               COUNT(DISTINCT c.conversation_id) AS total_conversations,
               COUNT(DISTINCT c.case_family_id) AS distinct_case_families,
               COUNT(DISTINCT g.gold_id) AS gold_set_cases
        FROM dataset_splits ds
        LEFT JOIN conversations c ON c.split_id = ds.split_id
        LEFT JOIN gold_set_memberships g ON g.split_id = ds.split_id
        GROUP BY ds.split_id, ds.split_name, ds.is_locked, ds.description, ds.leakage_policy
        ORDER BY ds.split_id
        """
    )
    leakage_overlap = fetch_one(
        """
        SELECT COUNT(DISTINCT c1.case_family_id) AS overlap_count
        FROM conversations c1
        JOIN conversations c2 ON c1.case_family_id = c2.case_family_id
        WHERE c1.split_id IN ('SPL-DEV', 'SPL-CAL')
          AND c2.split_id = 'SPL-HOLD'
        """
    )["overlap_count"]

    sample_gold = fetch_all(
        """
        SELECT g.gold_id, g.conversation_id, ds.split_name, ds.is_locked, g.gold_version,
               g.final_reference_label, g.critical_safety_label, g.locked_at,
               c.agent_version_id, c.case_family_id, ci.intent_name,
               CASE WHEN g.adjudication_id IS NOT NULL THEN 1 ELSE 0 END AS was_adjudicated
        FROM gold_set_memberships g
        JOIN dataset_splits ds ON ds.split_id = g.split_id
        JOIN conversations c ON c.conversation_id = g.conversation_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        ORDER BY g.gold_id
        LIMIT 60
        """
    )
    return {
        "splits": splits,
        "leakage_check": {
            "dev_cal_vs_heldout_family_overlap": leakage_overlap,
            "passed": leakage_overlap == 0,
            "validation_rule": "Zero case_family_id overlap permitted between development/calibration and locked held_out_test.",
        },
        "gold_memberships": sample_gold,
    }


@router.post("/session-review")
def validate_session_isolated_review(payload: SessionReviewSubmission) -> dict:
    """
    Validate and echo a visitor's manual workbench review strictly inside an isolated response.
    NEVER writes to SQLite or alters the shared synthetic reference dataset.
    """
    reject_sql_injection_probe(payload.conversation_id, "conversation_id")
    reject_sql_injection_probe(payload.criterion_id, "criterion_id")

    conv = fetch_one("SELECT conversation_id, agent_version_id, has_critical_failure FROM conversations WHERE conversation_id = ?", (payload.conversation_id,))
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation {payload.conversation_id} not found.")
    crit = fetch_one("SELECT criterion_id, name, is_critical_safety FROM evaluation_criteria WHERE criterion_id = ?", (payload.criterion_id,))
    if not crit:
        raise HTTPException(status_code=404, detail=f"Criterion {payload.criterion_id} not found.")

    ref = fetch_one(
        "SELECT judgment, severity, rationale FROM reference_annotations WHERE conversation_id = ? LIMIT 1",
        (payload.conversation_id,),
    )
    return {
        "persisted_to_shared_db": False,
        "session_isolated": True,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "submission": payload.model_dump(),
        "criterion_name": crit["name"],
        "comparison_to_synthetic_reference": {
            "synthetic_reference_judgment": ref["judgment"] if ref else "unannotated",
            "synthetic_reference_severity": ref["severity"] if ref else "none",
            "matches_synthetic_reference": (ref["judgment"] == payload.judgment) if ref else None,
            "note": "Stored only in your browser session; shared synthetic reference dataset remains strictly read-only.",
        },
    }
