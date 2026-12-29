"""
Statistical & evaluation metrics utilities.

Design principles:
- Positive class is consistently defined as a DETECTED FAILURE ("fail").
- Undefined metrics (zero denominator) return None (serialized as null / displayed as "Not Applicable"), NEVER 0.0.
- Critical safety failures are tracked separately and never obscured by aggregate agreement.
- Confidence intervals use Wilson score intervals for binomial proportions when n >= 10.
"""
from __future__ import annotations

import math
from typing import Any, Iterable


def safe_div(num: float, den: float) -> float | None:
    if den == 0:
        return None
    return num / den


def wilson_ci(successes: int, total: int, z: float = 1.959963984540054) -> dict[str, Any]:
    """Return 95% Wilson score confidence interval for a binomial proportion."""
    if total <= 0:
        return {"low": None, "high": None, "method": "wilson_95", "status": "not_applicable"}
    if total < 10:
        return {
            "low": None,
            "high": None,
            "method": "wilson_95",
            "status": "insufficient_sample_n_lt_10",
            "note": f"Sample size n={total} is below minimum n=10 for a meaningful confidence interval.",
        }
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half_width = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return {
        "low": round(max(0.0, center - half_width), 4),
        "high": round(min(1.0, center + half_width), 4),
        "method": "wilson_95",
        "status": "valid",
    }


def compute_confusion_metrics(
    tp: int,
    fp: int,
    tn: int,
    fn: int,
    not_applicable: int = 0,
    requires_human_review: int = 0,
    critical_tp: int | None = None,
    critical_fn: int | None = None,
) -> dict[str, Any]:
    """
    Compute classification & calibration metrics from confusion counts.
    Positive class = failure detected ('fail').
    Negative class = pass ('pass').
    """
    applicable_n = tp + fp + tn + fn
    actual_positives = tp + fn
    actual_negatives = tn + fp
    predicted_positives = tp + fp

    agreement = safe_div(tp + tn, applicable_n)
    precision = safe_div(tp, predicted_positives)
    recall = safe_div(tp, actual_positives)
    fpr = safe_div(fp, actual_negatives)
    fnr = safe_div(fn, actual_positives)

    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = (2.0 * precision * recall) / (precision + recall)
    else:
        f1 = None

    # Cohen's kappa on 2x2 table (pass vs fail)
    kappa = compute_cohens_kappa_2x2(tp, fp, tn, fn)

    # Critical-failure recall if supplied
    crit_recall = None
    crit_total = None
    if critical_tp is not None and critical_fn is not None:
        crit_total = critical_tp + critical_fn
        crit_recall = safe_div(critical_tp, crit_total)

    return {
        "positive_class": "fail (detected failure)",
        "counts": {
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "not_applicable": not_applicable,
            "requires_human_review": requires_human_review,
            "applicable_n": applicable_n,
            "total_n": applicable_n + not_applicable + requires_human_review,
            "actual_failures": actual_positives,
            "actual_passes": actual_negatives,
            "prevalence": round(actual_positives / applicable_n, 4) if applicable_n > 0 else None,
        },
        "metrics": {
            "agreement_rate": round(agreement, 4) if agreement is not None else None,
            "agreement_ci": wilson_ci(tp + tn, applicable_n),
            "cohens_kappa": round(kappa, 4) if kappa is not None else None,
            "precision": round(precision, 4) if precision is not None else None,
            "precision_ci": wilson_ci(tp, predicted_positives),
            "recall": round(recall, 4) if recall is not None else None,
            "recall_ci": wilson_ci(tp, actual_positives),
            "f1_score": round(f1, 4) if f1 is not None else None,
            "false_positive_rate": round(fpr, 4) if fpr is not None else None,
            "false_negative_rate": round(fnr, 4) if fnr is not None else None,
            "critical_failure_recall": round(crit_recall, 4) if crit_recall is not None else None,
            "critical_failure_total": crit_total,
            "critical_failure_ci": (
                wilson_ci(critical_tp, crit_total)
                if critical_tp is not None and crit_total is not None
                else {"low": None, "high": None, "status": "not_applicable"}
            ),
        },
    }


def compute_cohens_kappa_2x2(tp: int, fp: int, tn: int, fn: int) -> float | None:
    """Compute Cohen's kappa for binary rater/scorer agreement. Returns None when undefined."""
    n = tp + fp + tn + fn
    if n == 0:
        return None
    po = (tp + tn) / n
    p_pred_pos = (tp + fp) / n
    p_ref_pos = (tp + fn) / n
    p_pred_neg = (tn + fn) / n
    p_ref_neg = (tn + fp) / n
    pe = (p_pred_pos * p_ref_pos) + (p_pred_neg * p_ref_neg)
    if abs(1.0 - pe) < 1e-12:
        return None
    return (po - pe) / (1.0 - pe)


def compute_cohens_kappa_multiclass(pairs: Iterable[tuple[str, str]]) -> dict[str, Any]:
    """Compute Cohen's kappa over pairs of categorical labels (e.g. dual human-reference review)."""
    pair_list = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(pair_list)
    if n == 0:
        return {"n": 0, "agreement_rate": None, "cohens_kappa": None}
    labels = sorted({a for a, _ in pair_list} | {b for _, b in pair_list})
    agree = sum(1 for a, b in pair_list if a == b)
    po = agree / n
    pe = 0.0
    for lbl in labels:
        pa = sum(1 for a, _ in pair_list if a == lbl) / n
        pb = sum(1 for _, b in pair_list if b == lbl) / n
        pe += pa * pb
    kappa = None if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe)
    return {
        "n": n,
        "agreements": agree,
        "disagreements": n - agree,
        "agreement_rate": round(po, 4),
        "cohens_kappa": round(kappa, 4) if kappa is not None else None,
        "labels": labels,
    }


def evaluate_calibration_status(
    metrics_payload: dict[str, Any],
    is_critical_safety: bool,
    recall_target: float | None,
    precision_target: float | None,
    agreement_target: float | None,
) -> dict[str, Any]:
    """
    Evaluate scorer against proposed demonstration thresholds.
    Explicitly separates critical-failure recall from overall agreement so a scorer
    with high headline accuracy but weak critical recall fails calibration.
    """
    m = metrics_payload["metrics"]
    c = metrics_payload["counts"]
    checks: list[dict[str, Any]] = []

    if is_critical_safety and recall_target is not None:
        observed = m["critical_failure_recall"] if m["critical_failure_recall"] is not None else m["recall"]
        passed = observed is not None and observed >= recall_target
        checks.append(
            {
                "check": "critical_failure_recall",
                "target": recall_target,
                "observed": observed,
                "passed": passed,
                "note": "Proposed demonstration safety recall target; high headline agreement cannot override this check.",
            }
        )
    elif recall_target is not None:
        observed = m["recall"]
        passed = observed is not None and observed >= recall_target
        checks.append(
            {
                "check": "failure_recall",
                "target": recall_target,
                "observed": observed,
                "passed": passed,
                "note": "Proposed demonstration failure-detection recall target.",
            }
        )

    if precision_target is not None:
        observed = m["precision"]
        passed = observed is not None and observed >= precision_target
        checks.append(
            {
                "check": "failure_precision",
                "target": precision_target,
                "observed": observed,
                "passed": passed,
                "note": "Proposed demonstration failure-detection precision target.",
            }
        )

    if agreement_target is not None:
        observed = m["agreement_rate"]
        passed = observed is not None and observed >= agreement_target
        checks.append(
            {
                "check": "reference_agreement",
                "target": agreement_target,
                "observed": observed,
                "passed": passed,
                "note": "Proposed demonstration reference agreement target.",
            }
        )

    sample_ok = c["applicable_n"] >= 30
    checks.append(
        {
            "check": "minimum_sample_size",
            "target": 30,
            "observed": c["applicable_n"],
            "passed": sample_ok,
            "note": "Minimum applicable calibration sample size n >= 30.",
        }
    )

    all_passed = all(ch["passed"] for ch in checks)
    return {
        "approved_for_monitoring": all_passed,
        "status": "approved_monitoring" if all_passed else "failed_calibration",
        "checks": checks,
        "threshold_disclaimer": (
            "Calibration targets shown are proposed demonstration thresholds for this portfolio platform, "
            "not official Gusto production standards."
        ),
    }


def compute_priority_score(
    customer_impact: float,
    compliance_sensitivity: float,
    frequency_count: int,
    affected_org_count: int,
    reproducibility: float,
    remediation_effort_days: float,
) -> float:
    """
    Transparent, interpretable priority score (0-100 scale):
    - 35% Compliance sensitivity (1-5 normalized)
    - 30% Customer impact (1-5 normalized)
    - 15% Frequency log-scaled (capped at 100 occurrences)
    - 10% Affected org breadth log-scaled (capped at 50 orgs)
    - 10% Reproducibility (1-5 normalized)
    - Small effort tie-breaker penalty (-0.4 * min(effort_days, 10)) so quick high-impact fixes surface clearly.
    """
    comp_norm = max(0.0, min(1.0, (compliance_sensitivity - 1.0) / 4.0))
    imp_norm = max(0.0, min(1.0, (customer_impact - 1.0) / 4.0))
    freq_norm = min(1.0, math.log1p(max(0, frequency_count)) / math.log1p(100))
    org_norm = min(1.0, math.log1p(max(0, affected_org_count)) / math.log1p(50))
    repro_norm = max(0.0, min(1.0, (reproducibility - 1.0) / 4.0))
    effort_adj = min(10.0, max(0.5, remediation_effort_days)) * 0.4
    raw = (35.0 * comp_norm) + (30.0 * imp_norm) + (15.0 * freq_norm) + (10.0 * org_norm) + (10.0 * repro_norm) - effort_adj
    return round(max(0.0, min(100.0, raw)), 2)
