from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.db import fetch_all, fetch_one
from app.scorers import get_scorer_version_metrics
from app.security import reject_sql_injection_probe

router = APIRouter(prefix="/api/calibration", tags=["calibration"])


@router.get("/scorers")
def list_scorers(split_name: str = Query(default="calibration", max_length=30)) -> dict:
    reject_sql_injection_probe(split_name, "split_name")
    if split_name not in ("calibration", "held_out_test", "regression_suite"):
        raise HTTPException(status_code=422, detail="split_name must be 'calibration', 'held_out_test', or 'regression_suite'.")

    versions = fetch_all(
        """
        SELECT sv.scorer_version_id, sv.scorer_id, sv.version_tag, sv.created_at,
               sv.calibrated_on_split, sv.status, sv.change_notes, sv.is_active,
               s.scorer_code, s.scorer_name, s.execution_mode, s.is_critical_safety,
               s.criterion_id, ec.name AS criterion_name
        FROM scorer_versions sv
        JOIN scorers s ON s.scorer_id = sv.scorer_id
        JOIN evaluation_criteria ec ON ec.criterion_id = s.criterion_id
        ORDER BY s.scorer_id, sv.version_tag
        """
    )

    items = []
    for v in versions:
        eval_res = get_scorer_version_metrics(v["scorer_version_id"], split_name=split_name)
        items.append(eval_res)

    return {
        "split_name": split_name,
        "split_warning": (
            "LOCKED HELD-OUT TEST SPLIT: Read-only evaluation view. Do not tune scorer thresholds against these metrics."
            if split_name == "held_out_test"
            else "Calibration split used for iterative scorer tuning; held-out test families remain completely disjoint."
        ),
        "threshold_disclosure": (
            "Proposed demonstration calibration thresholds (Critical Safety Recall >= 98%, General Precision >= 90%, "
            "Reference Agreement >= 85%, min n >= 30) are NOT official Gusto standards."
        ),
        "scorer_vs_agent_note": (
            "Important evaluation principle: upgrading a scorer (e.g., SV-04-1.0 -> SV-04-2.0) increases observed "
            "failure detections without the underlying agent becoming worse."
        ),
        "items": items,
    }


@router.get("/scorers/{scorer_version_id}")
def get_scorer_detail(
    scorer_version_id: str,
    split_name: str = Query(default="calibration", max_length=30),
    bucket: str | None = Query(default=None, max_length=12),
    limit: int = Query(default=40, ge=1, le=120),
) -> dict:
    reject_sql_injection_probe(scorer_version_id, "scorer_version_id")
    reject_sql_injection_probe(split_name, "split_name")
    reject_sql_injection_probe(bucket, "bucket")
    if split_name not in ("calibration", "held_out_test", "regression_suite"):
        raise HTTPException(status_code=422, detail="Invalid split_name.")

    try:
        detail = get_scorer_version_metrics(scorer_version_id, split_name=split_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    # Also return sibling versions for direct before/after comparison
    siblings = fetch_all(
        "SELECT scorer_version_id, version_tag, status FROM scorer_versions WHERE scorer_id = ? ORDER BY version_tag",
        (detail["scorer_version"]["scorer_id"],),
    )

    clauses = ["sr.scorer_version_id = ?", "ds.split_name = ?"]
    params: list = [scorer_version_id, split_name]
    if bucket and bucket != "all":
        clauses.append("sr.confusion_bucket = ?")
        params.append(bucket.upper())

    cases = fetch_all(
        f"""
        SELECT sr.result_id, sr.conversation_id, sr.predicted_label, sr.reference_label,
               sr.confusion_bucket, sr.is_critical_case, sr.confidence_score, sr.evidence_summary,
               c.agent_version_id, ci.intent_name, c.summary
        FROM scorer_results sr
        JOIN dataset_splits ds ON ds.split_id = sr.split_id
        JOIN conversations c ON c.conversation_id = sr.conversation_id
        JOIN conversation_intents ci ON ci.intent_id = c.intent_id
        WHERE {' AND '.join(clauses)}
        ORDER BY CASE sr.confusion_bucket WHEN 'FN' THEN 1 WHEN 'FP' THEN 2 WHEN 'TP' THEN 3 WHEN 'TN' THEN 4 ELSE 5 END,
                 sr.result_id
        LIMIT ?
        """,
        [*params, limit],
    )

    # Also compute held-out readout alongside calibration for side-by-side verification
    heldout_summary = None
    if detail["executed"] and split_name != "held_out_test":
        heldout_summary = get_scorer_version_metrics(scorer_version_id, split_name="held_out_test")

    return {
        **detail,
        "sibling_versions": siblings,
        "held_out_comparison": heldout_summary,
        "cases": cases,
    }
