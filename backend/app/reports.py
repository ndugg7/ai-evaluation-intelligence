"""
Live downloadable report generator (Markdown & CSV) built strictly from SQLite analytical queries.

Supports all 7 required report types:
1. executive_briefing
2. critical_failure_investigation
3. scorer_calibration
4. agent_regression
5. gold_dataset_coverage
6. weekly_monitoring
7. engineering_priorities
"""
from __future__ import annotations

import csv
import io
from typing import Any

from app.config import ANALYSIS_DATE, APP_NAME, CREATOR_NAME, SYNTHETIC_DISCLOSURE
from app.db import fetch_all, fetch_one
from app.scorers import get_scorer_version_metrics

REPORT_CATALOG = {
    "executive_briefing": "Executive AI Quality Briefing",
    "critical_failure_investigation": "Critical Failure Investigation",
    "scorer_calibration": "Scorer Calibration Report",
    "agent_regression": "Agent Regression Analysis",
    "gold_dataset_coverage": "Gold Dataset Coverage Report",
    "weekly_monitoring": "Weekly Evaluation Monitoring Report",
    "engineering_priorities": "Engineering Remediation Priorities",
}


def _to_csv(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "message\nNo records available\n"
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _md_header(title: str, filters_note: str, metric_defs: str) -> list[str]:
    return [
        f"# {title}",
        "",
        f"- **Platform:** {APP_NAME} (Portfolio Demonstration by {CREATOR_NAME})",
        f"- **Analysis Date:** {ANALYSIS_DATE}",
        f"- **Filters Applied:** {filters_note}",
        f"- **Disclosure:** {SYNTHETIC_DISCLOSURE}",
        "",
        "## Metric Definitions",
        metric_defs,
        "",
    ]


def generate_report(report_type: str, fmt: str = "md", agent_id: str | None = None) -> tuple[str, str, str]:
    """Return (content, media_type, filename)."""
    if report_type not in REPORT_CATALOG:
        raise ValueError(f"Unsupported report type: {report_type}")
    if fmt not in ("md", "csv"):
        raise ValueError("Format must be 'md' or 'csv'.")

    title = REPORT_CATALOG[report_type]
    filter_note = f"agent_id={agent_id}" if agent_id else "All agents, full 6-month synthetic window (2026-03-16 to 2026-09-15)"
    ext = "md" if fmt == "md" else "csv"
    media = "text/markdown; charset=utf-8" if fmt == "md" else "text/csv; charset=utf-8"
    filename = f"{report_type}_{ANALYSIS_DATE}.{ext}"

    if report_type == "executive_briefing":
        params: list[Any] = []
        where = ""
        if agent_id:
            where = "WHERE c.agent_id = ?"
            params.append(agent_id)
        rows = fetch_all(
            f"""
            SELECT a.agent_name, c.agent_version_id, av.status AS release_status,
                   COUNT(*) AS conversations_n,
                   SUM(c.has_critical_failure) AS critical_failures,
                   ROUND(100.0 * SUM(c.has_critical_failure) / COUNT(*), 2) AS critical_rate_pct,
                   ROUND(100.0 * SUM(c.has_any_failure) / COUNT(*), 2) AS any_failure_rate_pct,
                   ROUND(AVG(c.communication_quality_score), 2) AS avg_comm_score,
                   rd.gate_status
            FROM conversations c
            JOIN agents a ON a.agent_id = c.agent_id
            JOIN agent_versions av ON av.agent_version_id = c.agent_version_id
            LEFT JOIN release_decisions rd ON rd.agent_version_id = c.agent_version_id
            {where}
            GROUP BY a.agent_name, c.agent_version_id, av.status, rd.gate_status
            ORDER BY c.agent_version_id
            """,
            params,
        )
        if fmt == "csv":
            return _to_csv(rows), media, filename
        lines = _md_header(
            title,
            filter_note,
            "- **Critical Failure Rate:** `critical_failures / conversations_n` (safety failures never masked by communication scores).\n"
            "- **Communication Quality Score:** Synthetic 1.0–5.0 rubric scale.",
        )
        lines.append("## Agent Version Quality & Release Readiness")
        lines.append("| Agent | Version | Status | n | Critical Failures | Critical % | Any Fail % | Avg Comm | Release Gate |")
        lines.append("|---|---|---|---:|---:|---:|---:|---:|---|")
        for r in rows:
            lines.append(
                f"| {r['agent_name']} | `{r['agent_version_id']}` | {r['release_status']} | {r['conversations_n']} | "
                f"{r['critical_failures']} | {r['critical_rate_pct']}% | {r['any_failure_rate_pct']}% | {r['avg_comm_score']} | **{r['gate_status']}** |"
            )
        lines += [
            "",
            "## Limitations & Next Steps",
            "- All records and labels are synthetic reference data; real-world deployment requires domain-expert human annotation.",
            "- Immediate next step: remediate blocking tickets `TKT-0001` & `TKT-0002` before re-running Payroll v2.1 paired regression gate.",
        ]
        return "\n".join(lines) + "\n", media, filename

    if report_type == "critical_failure_investigation":
        rows = fetch_all(
            """
            SELECT fe.failure_id, fe.conversation_id, c.agent_version_id, ci.intent_code,
                   fe.failure_category, fe.severity, fe.trace_id, fe.tool_call_id,
                   fe.source_version_id, fe.ticket_id, fe.causal_confidence, fe.primary_hypothesis
            FROM failure_events fe
            JOIN conversations c ON c.conversation_id = fe.conversation_id
            JOIN conversation_intents ci ON ci.intent_id = c.intent_id
            WHERE fe.severity = 'critical'
            ORDER BY fe.detected_at DESC
            LIMIT 100
            """
        )
        if fmt == "csv":
            return _to_csv(rows), media, filename
        lines = _md_header(
            title,
            "severity = critical (latest 100 events)",
            "- Connects Conversation -> Execution Trace -> Tool Call / Knowledge Source Version -> Engineering Ticket.\n"
            "- Distinguishes high trace-verified causal confidence from ambiguous correlations.",
        )
        lines.append(f"## Critical Failure Evidence Register (n={len(rows)} shown)")
        lines.append("| Failure ID | Conversation | Version | Intent | Category | Trace | Ticket | Confidence |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for r in rows[:40]:
            lines.append(
                f"| `{r['failure_id']}` | `{r['conversation_id']}` | `{r['agent_version_id']}` | `{r['intent_code']}` | "
                f"`{r['failure_category']}` | `{r['trace_id']}` | `{r['ticket_id'] or 'N/A'}` | {r['causal_confidence']} |"
            )
        lines += ["", "## Limitations & Next Steps", "- Competing hypotheses are retained in the database for cases where correlation alone does not prove causality."]
        return "\n".join(lines) + "\n", media, filename

    if report_type == "scorer_calibration":
        svs = fetch_all("SELECT scorer_version_id FROM scorer_versions WHERE status != 'template_only' ORDER BY scorer_version_id")
        rows = []
        for s in svs:
            for split in ("calibration", "held_out_test"):
                res = get_scorer_version_metrics(s["scorer_version_id"], split_name=split)
                m = res["evaluation"]["metrics"]
                c = res["evaluation"]["counts"]
                rows.append(
                    {
                        "scorer_version_id": s["scorer_version_id"],
                        "scorer_name": res["scorer_version"]["scorer_name"],
                        "split": split,
                        "is_critical_safety": bool(res["scorer_version"]["is_critical_safety"]),
                        "applicable_n": c["applicable_n"],
                        "tp": c["tp"],
                        "fp": c["fp"],
                        "tn": c["tn"],
                        "fn": c["fn"],
                        "agreement_rate": m["agreement_rate"],
                        "precision": m["precision"],
                        "recall": m["recall"],
                        "f1_score": m["f1_score"],
                        "critical_failure_recall": m["critical_failure_recall"],
                        "cohens_kappa": m["cohens_kappa"],
                        "gate_status": res["calibration_gate"]["status"],
                    }
                )
        if fmt == "csv":
            return _to_csv(rows), media, filename
        lines = _md_header(
            title,
            "All executable deterministic scorer versions across Calibration and Locked Held-Out Test splits",
            "- Positive class = detected failure (`fail`). Undefined metrics reported as `Not Applicable`.\n"
            "- Proposed demonstration thresholds: Critical safety recall >= 98%, General precision >= 90%, Agreement >= 85% (NOT Gusto standards).",
        )
        lines.append("## Scorer Calibration Summary")
        lines.append("| Scorer Version | Split | n | TP/FP/TN/FN | Agreement | Precision | Recall | Crit Recall | Gate |")
        lines.append("|---|---|---:|---|---:|---:|---:|---:|---|")
        for r in rows:
            ag = f"{r['agreement_rate']*100:.1f}%" if r["agreement_rate"] is not None else "N/A"
            pr = f"{r['precision']*100:.1f}%" if r["precision"] is not None else "N/A"
            rc = f"{r['recall']*100:.1f}%" if r["recall"] is not None else "N/A"
            cr = f"{r['critical_failure_recall']*100:.1f}%" if r["critical_failure_recall"] is not None else "N/A"
            lines.append(
                f"| `{r['scorer_version_id']}` | `{r['split']}` | {r['applicable_n']} | "
                f"{r['tp']}/{r['fp']}/{r['tn']}/{r['fn']} | {ag} | {pr} | {rc} | {cr} | **{r['gate_status']}** |"
            )
        lines += [
            "",
            "## Limitations & Next Steps",
            "- Locked held-out test results are reported read-only; no threshold iteration was performed against `held_out_test`.",
            "- Keep `SV-04-1.0` retired; monitor `SV-04-2.0` precision drift weekly.",
        ]
        return "\n".join(lines) + "\n", media, filename

    if report_type == "agent_regression":
        rows = fetch_all(
            """
            SELECT rt.regression_id, rt.suite_name, rt.baseline_version_id, rt.candidate_version_id,
                   ci.intent_code, rt.baseline_outcome, rt.candidate_outcome, rt.regression_delta,
                   rt.baseline_conversation_id, rt.candidate_conversation_id, rt.ticket_id, rt.tradeoff_notes
            FROM regression_tests rt
            JOIN conversation_intents ci ON ci.intent_id = rt.intent_id
            ORDER BY rt.suite_name, rt.regression_id
            """
        )
        if fmt == "csv":
            return _to_csv(rows), media, filename
        summary = fetch_all(
            """
            SELECT suite_name, baseline_version_id, candidate_version_id, regression_delta, COUNT(*) AS cnt
            FROM regression_tests
            GROUP BY suite_name, baseline_version_id, candidate_version_id, regression_delta
            ORDER BY suite_name, regression_delta
            """
        )
        lines = _md_header(
            title,
            f"All 250 paired before-and-after regression cases across 3 release suites",
            "- Paired regression evaluates identical synthetic scenario families across baseline and candidate versions.",
        )
        lines.append("## Suite Outcome Breakdown")
        lines.append("| Suite | Baseline -> Candidate | Delta | Count |")
        lines.append("|---|---|---|---:|")
        for s in summary:
            lines.append(f"| {s['suite_name']} | `{s['baseline_version_id']}` -> `{s['candidate_version_id']}` | `{s['regression_delta']}` | {s['cnt']} |")
        lines += ["", "## Limitations & Next Steps", "- Simulated fixes demonstrate evaluation workflow rigor and do not modify any external or Gusto production agent."]
        return "\n".join(lines) + "\n", media, filename

    if report_type == "gold_dataset_coverage":
        rows = fetch_all(
            """
            SELECT ds.split_name, ds.is_locked, a.agent_name,
                   COUNT(*) AS gold_cases_n,
                   SUM(CASE WHEN g.final_reference_label = 'fail' THEN 1 ELSE 0 END) AS fail_cases,
                   SUM(CASE WHEN g.critical_safety_label = 'fail' THEN 1 ELSE 0 END) AS critical_safety_fails,
                   SUM(CASE WHEN g.adjudication_id IS NOT NULL THEN 1 ELSE 0 END) AS adjudicated_disagreements
            FROM gold_set_memberships g
            JOIN dataset_splits ds ON ds.split_id = g.split_id
            JOIN conversations c ON c.conversation_id = g.conversation_id
            JOIN agents a ON a.agent_id = c.agent_id
            GROUP BY ds.split_name, ds.is_locked, a.agent_name
            ORDER BY ds.split_name, a.agent_name
            """
        )
        if fmt == "csv":
            return _to_csv(rows), media, filename
        lines = _md_header(
            title,
            "All 500 gold-set memberships across disjoint case-family splits",
            "- Zero case-family overlap between `development`/`calibration` and locked `held_out_test`.",
        )
        lines.append("## Gold Dataset Coverage by Split & Agent")
        lines.append("| Split | Locked | Agent | Gold n | Fail Cases | Critical Safety Fails | Adjudicated |")
        lines.append("|---|---|---|---:|---:|---:|---:|")
        for r in rows:
            lines.append(
                f"| `{r['split_name']}` | {'Yes' if r['is_locked'] else 'No'} | {r['agent_name']} | {r['gold_cases_n']} | "
                f"{r['fail_cases']} | {r['critical_safety_fails']} | {r['adjudicated_disagreements']} |"
            )
        lines += ["", "## Limitations & Next Steps", "- Synthetic reference labels are programmatically generated for demonstration; production programs require SME dual review."]
        return "\n".join(lines) + "\n", media, filename

    if report_type == "weekly_monitoring":
        rows = fetch_all(
            """
            SELECT week_start, agent_id, agent_version_id, sampling_strategy,
                   total_weekly_conversations, evaluated_sample_size,
                   critical_failures_observed, any_failures_observed,
                   ROUND(100.0 * critical_failures_observed / NULLIF(evaluated_sample_size, 0), 2) AS crit_rate_pct,
                   scorer_agreement_rate, review_backlog_count, median_time_to_investigate_hrs, median_time_to_resolve_hrs
            FROM monitoring_samples
            ORDER BY week_start DESC, sampling_strategy
            """
        )
        if fmt == "csv":
            return _to_csv(rows), media, filename
        lines = _md_header(
            title,
            "26-week monitoring series across 5 sampling strategies (uniform random holdout kept separate)",
            "- Uniform random samples estimate population baseline; targeted strata intentionally oversample high-risk workflows.",
        )
        lines.append("## Latest 24 Weekly Monitoring Batches")
        lines.append("| Week | Version | Strategy | Vol | Sample n | Crit Fails | Crit % | Scorer Agree | Backlog |")
        lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
        for r in rows[:24]:
            lines.append(
                f"| {r['week_start']} | `{r['agent_version_id']}` | `{r['sampling_strategy']}` | {r['total_weekly_conversations']} | "
                f"{r['evaluated_sample_size']} | {r['critical_failures_observed']} | {r['crit_rate_pct']}% | {r['scorer_agreement_rate']} | {r['review_backlog_count']} |"
            )
        lines += ["", "## Limitations & Next Steps", "- Small weekly strata (n < 15) should not be over-interpreted as statistically significant trends without confidence intervals."]
        return "\n".join(lines) + "\n", media, filename

    # engineering_priorities
    rows = fetch_all(
        """
        SELECT ticket_id, agent_version_id, severity, status, priority_score,
               compliance_sensitivity_score, customer_impact_score, frequency_count,
               affected_org_count, reproducibility_score, remediation_effort_days,
               repro_conversation_id, title
        FROM engineering_tickets
        ORDER BY priority_score DESC
        """
    )
    if fmt == "csv":
        return _to_csv(rows), media, filename
    lines = _md_header(
        title,
        "All 100 engineering remediation tickets ranked by transparent multi-dimensional priority score",
        "- Priority (0–100) = 35% Compliance + 30% Customer Impact + 15% Log-Frequency + 10% Affected Org Breadth + 10% Reproducibility - Effort Tie-Breaker.",
    )
    lines.append("## Top 25 Engineering Remediation Priorities")
    lines.append("| Ticket | Version | Severity | Status | Priority | Comp | Impact | Freq | Orgs | Effort (d) | Repro Conv | Title |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|")
    for r in rows[:25]:
        lines.append(
            f"| `{r['ticket_id']}` | `{r['agent_version_id']}` | {r['severity']} | {r['status']} | **{r['priority_score']}** | "
            f"{r['compliance_sensitivity_score']} | {r['customer_impact_score']} | {r['frequency_count']} | {r['affected_org_count']} | "
            f"{r['remediation_effort_days']} | `{r['repro_conversation_id']}` | {r['title']} |"
        )
    lines += ["", "## Limitations & Next Steps", "- Re-verify blocking tickets with paired regression suites prior to clearing the release gate."]
    return "\n".join(lines) + "\n", media, filename
