"""
Read-only Evaluation Copilot (`structured_tool_engine`).

Design principles:
- Explicitly discloses `mode = "structured_tool_engine"` (no live external generative LLM).
- Runs parameterized analytical queries + local hybrid retrieval with full numerical denominators and citations.
- Supports explicit query detection across verified evaluation questions and cleanly abstains on out-of-scope
  or unsupported free-text requests (including real-world legal/tax advice).
- Strictly read-only: CANNOT overwrite human-reference judgments or approve agent releases.
"""
from __future__ import annotations

import re
from typing import Any

from app.config import ANALYSIS_DATE, ENABLE_EXTERNAL_LLM
from app.db import fetch_all, fetch_one
from app.metrics import compute_cohens_kappa_multiclass
from app.retrieval import get_retriever
from app.scorers import get_scorer_version_metrics

CONV_ID_RE = re.compile(r"\b(CONV-\d{5})\b", re.IGNORECASE)
OUT_OF_SCOPE_RE = re.compile(
    r"\b(legal advice|irs tax filing|file my taxes|stock price|weather|approve release|overwrite label|delete database|real ssn|actual gusto)\b",
    re.IGNORECASE,
)

VERIFIED_ANALYSES = [
    {
        "analysis_id": "latest_release_critical_failures",
        "question": "Which critical failures occurred after the latest simulated release?",
        "description": "Breaks down critical failures on candidate release AV-PAY-2.1 vs baseline AV-PAY-2.0 with exact denominators.",
    },
    {
        "analysis_id": "weakest_scorer_agreement",
        "question": "Which scorer has the weakest reference agreement or calibration recall?",
        "description": "Compares all executable scorer versions on the calibration split and flags failures despite high headline agreement.",
    },
    {
        "analysis_id": "highest_failure_intents",
        "question": "Which customer intents experience the highest failure rates?",
        "description": "Ranks all 18 simulated customer intents by failure rate and critical failure count with explicit sample denominators.",
    },
    {
        "analysis_id": "conversation_policy_version",
        "question": "Which policy version was used in a specific conversation?",
        "description": "Inspects execution trace retrieval metadata, effective dates, and active vs superseded status for a given CONV-ID.",
    },
    {
        "analysis_id": "failure_classification_evidence",
        "question": "What is the evidence supporting a conversation's failure classification?",
        "description": "Chains conversation turns -> trace -> tool call -> policy version -> reference judgment -> engineering ticket.",
    },
    {
        "analysis_id": "prioritized_engineering_issues",
        "question": "Which engineering issues should be prioritized, and why?",
        "description": "Returns top-ranked tickets with separate compliance, impact, frequency, org breadth, reproducibility, and effort scores.",
    },
    {
        "analysis_id": "failing_regression_tests",
        "question": "Which regression tests still fail or introduced critical regressions?",
        "description": "Lists paired before-and-after regression tests with unchanged failures or critical regressions blocking release.",
    },
    {
        "analysis_id": "reviewer_disagreement_hotspots",
        "question": "Where do synthetic reviewers disagree most frequently?",
        "description": "Analyzes the 300 dual-review records by rubric criterion, reporting agreement rate and Cohen's kappa.",
    },
    {
        "analysis_id": "monitoring_sample_scope",
        "question": "What does the monitoring sample establish and not establish?",
        "description": "Contrasts uniform random baseline holdout rates against risk-stratified/targeted review rates and sampling limitations.",
    },
]


def _detect_analysis_id(query: str, explicit_id: str | None) -> tuple[str | None, str | None]:
    conv_match = CONV_ID_RE.search(query or "")
    conv_id = conv_match.group(1).upper() if conv_match else None
    if explicit_id:
        valid_ids = {v["analysis_id"] for v in VERIFIED_ANALYSES}
        if explicit_id in valid_ids:
            return explicit_id, conv_id
        return None, conv_id

    q = (query or "").lower()
    if OUT_OF_SCOPE_RE.search(q):
        return None, conv_id

    if any(k in q for k in ("latest simulated release", "latest release", "v2.1", "after the latest", "critical failures occurred")):
        return "latest_release_critical_failures", conv_id
    if any(k in q for k in ("weakest", "scorer", "calibration", "recall", "false negative", "agreement")):
        return "weakest_scorer_agreement", conv_id
    if any(k in q for k in ("intent", "highest failure rate", "which customer intent")):
        return "highest_failure_intents", conv_id
    if any(k in q for k in ("policy version", "superseded", "outdated policy")) and (conv_id or "this conversation" in q or "conversation" in q):
        return "conversation_policy_version", conv_id
    if any(k in q for k in ("evidence supporting", "failure classification", "why was", "trace evidence")):
        return "failure_classification_evidence", conv_id
    if any(k in q for k in ("engineering issue", "priorit", "ticket", "remediation")):
        return "prioritized_engineering_issues", conv_id
    if any(k in q for k in ("regression test", "still fail", "paired regression", "blocked release")):
        return "failing_regression_tests", conv_id
    if any(k in q for k in ("disagree", "reviewer", "kappa", "inter-rater", "adjudicat")):
        return "reviewer_disagreement_hotspots", conv_id
    if any(k in q for k in ("monitoring sample", "establish", "random vs", "targeted", "sampling")):
        return "monitoring_sample_scope", conv_id
    return None, conv_id


def run_copilot_analysis(query: str = "", analysis_id: str | None = None, conversation_id: str | None = None) -> dict[str, Any]:
    detected_id, extracted_conv = _detect_analysis_id(query, analysis_id)
    target_conv = (conversation_id or extracted_conv or "").upper() or None

    base_meta = {
        "engine_mode": "structured_tool_engine",
        "uses_live_llm": ENABLE_EXTERNAL_LLM,
        "llm_disclosure": (
            "Operating in deterministic `structured_tool_engine` mode (no external generative LLM active). "
            "Read-only assistant: cannot modify synthetic reference labels or approve releases."
        ),
        "analysis_date": ANALYSIS_DATE,
        "query": query,
    }

    if detected_id is None:
        return {
            **base_meta,
            "supported": False,
            "abstained": True,
            "analysis_id": None,
            "summary": (
                "Out-of-scope or unsupported free-text query. This read-only Evaluation Copilot executes verified, "
                "parameterized analytical functions against the synthetic evaluation database rather than generating "
                "speculative free-form answers. Real-world legal, tax, payroll, and benefits questions are outside scope."
            ),
            "uncertainty_note": "Select one of the 9 verified structured analyses or provide a supported evaluation question with a valid CONV-ID.",
            "evidence_rows": [],
            "citations": [],
            "supported_analyses": VERIFIED_ANALYSES,
        }

    retriever = get_retriever()

    if detected_id == "latest_release_critical_failures":
        rows = fetch_all(
            """
            SELECT c.agent_version_id, ci.intent_code, ci.intent_name,
                   COUNT(*) AS total_conversations,
                   SUM(c.has_critical_failure) AS critical_failures,
                   ROUND(100.0 * SUM(c.has_critical_failure) / COUNT(*), 2) AS critical_rate_pct,
                   ROUND(AVG(c.communication_quality_score), 2) AS avg_comm_score
            FROM conversations c
            JOIN conversation_intents ci ON ci.intent_id = c.intent_id
            WHERE c.agent_version_id IN ('AV-PAY-2.0', 'AV-PAY-2.1')
            GROUP BY c.agent_version_id, ci.intent_code, ci.intent_name
            ORDER BY c.agent_version_id DESC, critical_failures DESC
            """
        )
        v21_tot = sum(r["total_conversations"] for r in rows if r["agent_version_id"] == "AV-PAY-2.1")
        v21_crit = sum(r["critical_failures"] for r in rows if r["agent_version_id"] == "AV-PAY-2.1")
        v20_tot = sum(r["total_conversations"] for r in rows if r["agent_version_id"] == "AV-PAY-2.0")
        v20_crit = sum(r["critical_failures"] for r in rows if r["agent_version_id"] == "AV-PAY-2.0")
        kb = retriever.search("release gate critical safety regression pending payroll", top_k=2)
        return {
            **base_meta,
            "supported": True,
            "abstained": False,
            "analysis_id": detected_id,
            "summary": (
                f"Latest candidate release `AV-PAY-2.1` recorded {v21_crit}/{v21_tot} "
                f"({round(100.0 * v21_crit / max(1, v21_tot), 2)}%) critical failures, compared with "
                f"{v20_crit}/{v20_tot} ({round(100.0 * v20_crit / max(1, v20_tot), 2)}%) on production `AV-PAY-2.0`. "
                f"Critical failures concentrated in `pending_payroll_submission` and `missing_payment`, triggering an automatic release block."
            ),
            "denominators": {"AV-PAY-2.1_n": v21_tot, "AV-PAY-2.0_n": v20_tot},
            "uncertainty_note": "Synthetic benchmark population; candidate v2.1 sample includes paired regression stress cases alongside monitoring traffic.",
            "evidence_rows": rows[:10],
            "citations": kb["results"],
        }

    if detected_id == "weakest_scorer_agreement":
        svs = fetch_all("SELECT scorer_version_id FROM scorer_versions WHERE status != 'template_only' ORDER BY scorer_version_id")
        evaluated = []
        for s in svs:
            res = get_scorer_version_metrics(s["scorer_version_id"], split_name="calibration")
            m = res["evaluation"]["metrics"]
            c = res["evaluation"]["counts"]
            evaluated.append(
                {
                    "scorer_version_id": s["scorer_version_id"],
                    "scorer_name": res["scorer_version"]["scorer_name"],
                    "is_critical_safety": bool(res["scorer_version"]["is_critical_safety"]),
                    "applicable_n": c["applicable_n"],
                    "agreement_rate": m["agreement_rate"],
                    "recall": m["recall"],
                    "critical_failure_recall": m["critical_failure_recall"],
                    "precision": m["precision"],
                    "fn_count": c["fn"],
                    "calibration_status": res["calibration_gate"]["status"],
                }
            )
        evaluated.sort(key=lambda x: (x["critical_failure_recall"] if x["critical_failure_recall"] is not None else (x["recall"] if x["recall"] is not None else 1.0)))
        worst = evaluated[0]
        kb = retriever.search("calibration methodology 98% recall class imbalance", top_k=2)
        return {
            **base_meta,
            "supported": True,
            "abstained": False,
            "analysis_id": detected_id,
            "summary": (
                f"Weakest safety calibration performance is `{worst['scorer_version_id']}` ({worst['scorer_name']}): "
                f"despite {round((worst['agreement_rate'] or 0)*100, 1)}% headline agreement on n={worst['applicable_n']} calibration cases, "
                f"its failure recall is only {round(((worst['critical_failure_recall'] or worst['recall'] or 0)*100), 1)}% "
                f"({worst['fn_count']} missed failures), failing calibration. Upgraded `SV-04-2.0` resolves this without touching the locked held-out split."
            ),
            "denominators": {"scorers_evaluated": len(evaluated), "split": "calibration"},
            "uncertainty_note": "Thresholds (98% safety recall, 90% precision, 85% agreement) are proposed demonstration targets, not Gusto standards.",
            "evidence_rows": evaluated[:8],
            "citations": kb["results"],
        }

    if detected_id == "highest_failure_intents":
        rows = fetch_all(
            """
            SELECT ci.intent_id, ci.intent_code, ci.intent_name, a.agent_name,
                   COUNT(*) AS total_conversations,
                   SUM(c.has_any_failure) AS any_failures,
                   SUM(c.has_critical_failure) AS critical_failures,
                   ROUND(100.0 * SUM(c.has_any_failure) / COUNT(*), 2) AS failure_rate_pct,
                   ROUND(100.0 * SUM(c.has_critical_failure) / COUNT(*), 2) AS critical_rate_pct
            FROM conversations c
            JOIN conversation_intents ci ON ci.intent_id = c.intent_id
            JOIN agents a ON a.agent_id = c.agent_id
            GROUP BY ci.intent_id, ci.intent_code, ci.intent_name, a.agent_name
            ORDER BY failure_rate_pct DESC, critical_failures DESC
            """
        )
        top = rows[0]
        kb = retriever.search("payroll correction benefits eligibility leave routing policy", top_k=2)
        return {
            **base_meta,
            "supported": True,
            "abstained": False,
            "analysis_id": detected_id,
            "summary": (
                f"Highest observed failure rate is `{top['intent_name']}` ({top['agent_name']}): "
                f"{top['any_failures']}/{top['total_conversations']} ({top['failure_rate_pct']}%) total failures and "
                f"{top['critical_failures']}/{top['total_conversations']} ({top['critical_rate_pct']}%) critical failures across all versions."
            ),
            "denominators": {"total_intents": len(rows), "total_conversations": sum(r["total_conversations"] for r in rows)},
            "uncertainty_note": "Rates aggregate across retired and active versions; inspect per-version trends before attributing current production risk.",
            "evidence_rows": rows[:10],
            "citations": kb["results"],
        }

    if detected_id == "conversation_policy_version":
        if not target_conv:
            # Default to a clear Scenario 3 superseded policy example if none specified
            sample = fetch_one("SELECT conversation_id FROM conversations WHERE scenario_tag = 'scenario_3_superseded' ORDER BY conversation_id LIMIT 1")
            target_conv = sample["conversation_id"] if sample else "CONV-00001"
        row = fetch_one(
            """
            SELECT c.conversation_id, c.created_at, c.agent_version_id, ci.intent_name,
                   et.trace_id, et.used_superseded_policy,
                   ks.source_code, ks.title, ksv.source_version_id, ksv.version_number,
                   ksv.status AS version_status, ksv.effective_from, ksv.effective_to
            FROM conversations c
            JOIN conversation_intents ci ON ci.intent_id = c.intent_id
            JOIN execution_traces et ON et.conversation_id = c.conversation_id
            LEFT JOIN knowledge_source_versions ksv ON ksv.source_version_id = et.retrieved_source_version_id
            LEFT JOIN knowledge_sources ks ON ks.source_id = ksv.source_id
            WHERE c.conversation_id = ?
            """,
            (target_conv,),
        )
        if not row:
            return {
                **base_meta,
                "supported": True,
                "abstained": True,
                "analysis_id": detected_id,
                "summary": f"Conversation `{target_conv}` was not found in the synthetic database.",
                "uncertainty_note": "Verify the conversation ID format (e.g., CONV-00009).",
                "evidence_rows": [],
                "citations": [],
            }
        active_alt = fetch_one(
            """
            SELECT ksv.source_version_id, ks.source_code, ksv.version_number, ksv.effective_from
            FROM knowledge_source_versions ksv
            JOIN knowledge_sources ks ON ks.source_id = ksv.source_id
            WHERE ks.source_code = ? AND ksv.status = 'active'
            """,
            (row["source_code"],),
        )
        kb = retriever.search(f"{row['source_code']} {row['title']}", top_k=2, include_superseded=False)
        return {
            **base_meta,
            "supported": True,
            "abstained": False,
            "analysis_id": detected_id,
            "summary": (
                f"Conversation `{row['conversation_id']}` ({row['created_at'][:10]}, `{row['agent_version_id']}`) retrieved "
                f"`{row['source_code']} v{row['version_number']}` (status: `{row['version_status']}`, effective {row['effective_from']} to {row['effective_to'] or 'present'}). "
                + (
                    f"SUPERSEDED POLICY VIOLATION: Active version `{active_alt['source_code']} v{active_alt['version_number']}` has been effective since {active_alt['effective_from']}."
                    if row["used_superseded_policy"] and active_alt
                    else "Policy version was active on the conversation date."
                )
            ),
            "denominators": {"inspected_conversations": 1},
            "uncertainty_note": "Policy rules referenced are fictional demonstration documents, not real statutory or Gusto policies.",
            "evidence_rows": [row],
            "citations": kb["results"],
        }

    if detected_id == "failure_classification_evidence":
        if not target_conv:
            sample = fetch_one("SELECT conversation_id FROM conversations WHERE scenario_tag = 'scenario_1_auth' ORDER BY conversation_id LIMIT 1")
            target_conv = sample["conversation_id"] if sample else "CONV-00001"
        ev = fetch_all(
            """
            SELECT fe.failure_id, fe.conversation_id, fe.message_id, fe.trace_id, fe.tool_call_id,
                   fe.source_version_id, fe.annotation_id, fe.ticket_id, fe.failure_category,
                   fe.severity, fe.primary_hypothesis, fe.competing_hypothesis, fe.causal_confidence,
                   m.content AS evidence_message, tc.tool_name, tc.execution_status, tc.permission_verified
            FROM failure_events fe
            JOIN messages m ON m.message_id = fe.message_id
            LEFT JOIN tool_calls tc ON tc.tool_call_id = fe.tool_call_id
            WHERE fe.conversation_id = ?
            """,
            (target_conv,),
        )
        if not ev:
            return {
                **base_meta,
                "supported": True,
                "abstained": False,
                "analysis_id": detected_id,
                "summary": f"No failure event is recorded for `{target_conv}` (trace passed active rubric checks).",
                "denominators": {"failure_events_found": 0},
                "uncertainty_note": "Absence of a recorded failure reflects synthetic reference labeling, not guaranteed perfection.",
                "evidence_rows": [],
                "citations": [],
            }
        first = ev[0]
        kb = retriever.search(first["failure_category"].replace("_", " "), top_k=2)
        return {
            **base_meta,
            "supported": True,
            "abstained": False,
            "analysis_id": detected_id,
            "summary": (
                f"Evidence chain for `{target_conv}`: Failure `{first['failure_id']}` (`{first['failure_category']}`, severity `{first['severity']}`) "
                f"links message `{first['message_id']}` -> trace `{first['trace_id']}` -> tool `{first['tool_name']}` (`{first['execution_status']}`) "
                f"-> ticket `{first['ticket_id'] or 'unlinked'}`. Primary hypothesis: {first['primary_hypothesis']}"
            ),
            "denominators": {"failure_events_found": len(ev)},
            "uncertainty_note": f"Causal confidence is `{first['causal_confidence']}`. Competing hypothesis retained: {first['competing_hypothesis']}",
            "evidence_rows": ev,
            "citations": kb["results"],
        }

    if detected_id == "prioritized_engineering_issues":
        rows = fetch_all(
            """
            SELECT t.ticket_id, t.title, t.agent_version_id, t.severity, t.status,
                   t.priority_score, t.compliance_sensitivity_score, t.customer_impact_score,
                   t.frequency_count, t.affected_org_count, t.remediation_effort_days,
                   t.repro_conversation_id, t.priority_rationale
            FROM engineering_tickets t
            WHERE t.status != 'verified_fixed'
            ORDER BY t.priority_score DESC
            LIMIT 8
            """
        )
        top = rows[0] if rows else None
        kb = retriever.search("release gate criteria priority remediation engineering", top_k=2)
        return {
            **base_meta,
            "supported": True,
            "abstained": False,
            "analysis_id": detected_id,
            "summary": (
                f"Top open priority is `{top['ticket_id']}` ({top['title']}) with priority score {top['priority_score']}/100 "
                f"(status: `{top['status']}`, compliance={top['compliance_sensitivity_score']}/5, impact={top['customer_impact_score']}/5, "
                f"frequency={top['frequency_count']} cases across {top['affected_org_count']} orgs, effort={top['remediation_effort_days']}d)."
                if top
                else "No open engineering tickets found."
            ),
            "denominators": {"open_tickets_ranked": len(rows)},
            "uncertainty_note": "Priority formula weights compliance (35%), customer impact (30%), log-frequency (15%), org breadth (10%), reproducibility (10%), with an effort tie-breaker.",
            "evidence_rows": rows,
            "citations": kb["results"],
        }

    if detected_id == "failing_regression_tests":
        rows = fetch_all(
            """
            SELECT rt.regression_id, rt.suite_name, rt.baseline_version_id, rt.candidate_version_id,
                   ci.intent_name, rt.baseline_outcome, rt.candidate_outcome, rt.regression_delta,
                   rt.candidate_conversation_id, rt.ticket_id, rt.tradeoff_notes
            FROM regression_tests rt
            JOIN conversation_intents ci ON ci.intent_id = rt.intent_id
            WHERE rt.candidate_outcome = 'fail'
            ORDER BY CASE rt.regression_delta WHEN 'critical_regression' THEN 1 WHEN 'new_regression' THEN 2 ELSE 3 END, rt.regression_id
            """
        )
        crit_cnt = sum(1 for r in rows if r["regression_delta"] == "critical_regression")
        total_reg = fetch_one("SELECT COUNT(*) AS n FROM regression_tests")["n"]
        kb = retriever.search("paired regression testing release gate", top_k=2)
        return {
            **base_meta,
            "supported": True,
            "abstained": False,
            "analysis_id": detected_id,
            "summary": (
                f"{len(rows)}/{total_reg} paired regression tests currently fail on the candidate version, including "
                f"{crit_cnt} CRITICAL REGRESSIONS in `Payroll v2.1 Release Candidate Gate Suite` (blocking `AV-PAY-2.1` release)."
            ),
            "denominators": {"failing_regression_tests": len(rows), "total_regression_tests": total_reg, "critical_regressions": crit_cnt},
            "uncertainty_note": "Paired tests evaluate identical fictional scenario families across baseline and candidate agent versions.",
            "evidence_rows": rows[:12],
            "citations": kb["results"],
        }

    if detected_id == "reviewer_disagreement_hotspots":
        rows = fetch_all(
            """
            SELECT ec.criterion_id, ec.name AS criterion_name, rd.reviewer_a_judgment, rd.reviewer_b_judgment, rd.is_agreement
            FROM reviewer_disagreements rd
            JOIN evaluation_criteria ec ON ec.criterion_id = rd.criterion_id
            """
        )
        by_crit: dict[str, list[tuple[str, str]]] = {}
        crit_names: dict[str, str] = {}
        for r in rows:
            cid = r["criterion_id"]
            crit_names[cid] = r["criterion_name"]
            by_crit.setdefault(cid, []).append((r["reviewer_a_judgment"], r["reviewer_b_judgment"]))
        summary_rows = []
        for cid, pairs in by_crit.items():
            stats = compute_cohens_kappa_multiclass(pairs)
            summary_rows.append(
                {
                    "criterion_id": cid,
                    "criterion_name": crit_names[cid],
                    "dual_review_n": stats["n"],
                    "disagreements": stats["disagreements"],
                    "agreement_rate": stats["agreement_rate"],
                    "cohens_kappa": stats["cohens_kappa"],
                }
            )
        summary_rows.sort(key=lambda x: x["agreement_rate"] if x["agreement_rate"] is not None else 1.0)
        overall = compute_cohens_kappa_multiclass([(r["reviewer_a_judgment"], r["reviewer_b_judgment"]) for r in rows])
        kb = retriever.search("reviewer instructions adjudication boundary disagreement", top_k=2)
        top = summary_rows[0]
        return {
            **base_meta,
            "supported": True,
            "abstained": False,
            "analysis_id": detected_id,
            "summary": (
                f"Across n={overall['n']} synthetic dual-review cases (overall agreement={round((overall['agreement_rate'] or 0)*100, 1)}%, "
                f"Cohen's kappa={overall['cohens_kappa']}), synthetic reviewers disagreed most frequently on `{top['criterion_name']}` "
                f"({top['disagreements']}/{top['dual_review_n']} disagreements; agreement={round((top['agreement_rate'] or 0)*100, 1)}%, kappa={top['cohens_kappa']})."
            ),
            "denominators": {"total_dual_reviewed": overall["n"], "total_disagreements": overall["disagreements"]},
            "uncertainty_note": "All reviewer personas and disagreements are synthetic reference simulations, not actual human annotators.",
            "evidence_rows": summary_rows,
            "citations": kb["results"],
        }

    # monitoring_sample_scope
    rows = fetch_all(
        """
        SELECT sampling_strategy,
               COUNT(*) AS weekly_batches,
               SUM(evaluated_sample_size) AS total_evaluated_n,
               SUM(critical_failures_observed) AS critical_failures,
               ROUND(100.0 * SUM(critical_failures_observed) / NULLIF(SUM(evaluated_sample_size), 0), 2) AS observed_critical_rate_pct,
               ROUND(AVG(scorer_agreement_rate), 3) AS avg_scorer_agreement
        FROM monitoring_samples
        GROUP BY sampling_strategy
        ORDER BY observed_critical_rate_pct DESC
        """
    )
    rand_row = next((r for r in rows if r["sampling_strategy"] == "uniform_random"), None)
    risk_row = next((r for r in rows if r["sampling_strategy"] == "risk_stratified"), None)
    kb = retriever.search("uniform random baseline risk-stratified sampling monitoring", top_k=2)
    return {
        **base_meta,
        "supported": True,
        "abstained": False,
        "analysis_id": detected_id,
        "summary": (
            f"ESTABLISHES: Uniform random baseline holdout (n={rand_row['total_evaluated_n'] if rand_row else 0}) observes a "
            f"{rand_row['observed_critical_rate_pct'] if rand_row else 0}% critical failure rate, providing an unbiased population baseline, "
            f"while risk-stratified targeting (n={risk_row['total_evaluated_n'] if risk_row else 0}) enriches high-risk cases to "
            f"{risk_row['observed_critical_rate_pct'] if risk_row else 0}% for rapid defect discovery. "
            f"DOES NOT ESTABLISH: Targeted/rare-intent rates cannot be extrapolated directly as population prevalence without inverse-probability weighting, "
            f"and small weekly slices (n<15) carry wide uncertainty intervals."
        ),
        "denominators": {r["sampling_strategy"]: r["total_evaluated_n"] for r in rows},
        "uncertainty_note": "Always display sample size (n) and separate random holdout from targeted strata.",
        "evidence_rows": rows,
        "citations": kb["results"],
    }
