"""
Pytest Suite 2: Hand-Calculated Evaluation Metrics, Confusion Matrix Consistency,
Undefined Metric Handling (Not Applicable, never zero), Cohen's Kappa & Minimum Sample CIs.
"""
from __future__ import annotations

import pytest

from app.metrics import (
    compute_cohens_kappa_2x2,
    compute_cohens_kappa_multiclass,
    compute_confusion_metrics,
    evaluate_calibration_status,
    wilson_ci,
)
from app.scorers import get_scorer_version_metrics


def test_hand_calculated_confusion_metrics():
    # TP=18, FP=2, TN=175, FN=5 -> applicable_n=200
    # Agreement = 193/200 = 0.965
    # Precision = 18/20 = 0.90
    # Recall = 18/23 = 0.7826087
    # F1 = 2 * 0.9 * (18/23) / (0.9 + 18/23) = 36 / 43 = 0.8372093
    # FPR = 2 / 177 = 0.0112994
    # FNR = 5 / 23 = 0.2173913
    res = compute_confusion_metrics(tp=18, fp=2, tn=175, fn=5, not_applicable=40, critical_tp=9, critical_fn=1)
    assert res["counts"]["applicable_n"] == 200
    assert res["counts"]["total_n"] == 240
    assert res["metrics"]["agreement_rate"] == pytest.approx(0.965, abs=1e-4)
    assert res["metrics"]["precision"] == pytest.approx(0.90, abs=1e-4)
    assert res["metrics"]["recall"] == pytest.approx(18 / 23, abs=1e-4)
    assert res["metrics"]["f1_score"] == pytest.approx(36 / 43, abs=1e-4)
    assert res["metrics"]["false_positive_rate"] == pytest.approx(2 / 177, abs=1e-4)
    assert res["metrics"]["false_negative_rate"] == pytest.approx(5 / 23, abs=1e-4)
    assert res["metrics"]["critical_failure_recall"] == pytest.approx(0.90, abs=1e-4)


def test_undefined_metrics_return_none_not_zero():
    # Zero predicted positives and zero actual positives -> precision, recall, F1, FNR MUST be None (Not Applicable)
    res = compute_confusion_metrics(tp=0, fp=0, tn=50, fn=0, not_applicable=10)
    assert res["metrics"]["agreement_rate"] == 1.0
    assert res["metrics"]["precision"] is None
    assert res["metrics"]["recall"] is None
    assert res["metrics"]["f1_score"] is None
    assert res["metrics"]["false_negative_rate"] is None
    assert res["metrics"]["cohens_kappa"] is None


def test_cohens_kappa_verification():
    # Perfect agreement -> kappa = 1.0
    assert compute_cohens_kappa_2x2(tp=20, fp=0, tn=80, fn=0) == pytest.approx(1.0, abs=1e-6)
    # Hand-calculated: TP=15, FP=5, TN=70, FN=10 -> N=100, Po=0.85, Ppred+=0.20, Pref+=0.25, Ppred-=0.80, Pref-=0.75
    # Pe = 0.20*0.25 + 0.80*0.75 = 0.05 + 0.60 = 0.65 -> kappa = (0.85 - 0.65) / (1 - 0.65) = 0.20 / 0.35 = 0.5714286
    assert compute_cohens_kappa_2x2(tp=15, fp=5, tn=70, fn=10) == pytest.approx(0.20 / 0.35, abs=1e-4)

    multi = compute_cohens_kappa_multiclass([("pass", "pass"), ("fail", "fail"), ("pass", "fail"), ("fail", "fail")])
    assert multi["n"] == 4
    assert multi["agreement_rate"] == 0.75


def test_minimum_sample_size_ci_handling():
    small_ci = wilson_ci(3, 5)
    assert small_ci["low"] is None
    assert small_ci["status"] == "insufficient_sample_n_lt_10"

    valid_ci = wilson_ci(14, 15)
    assert valid_ci["status"] == "valid"
    assert 0.0 <= valid_ci["low"] < valid_ci["high"] <= 1.0


def test_scenario_2_high_agreement_still_fails_safety_calibration():
    v1_cal = get_scorer_version_metrics("SV-04-1.0", "calibration")
    v2_cal = get_scorer_version_metrics("SV-04-2.0", "calibration")
    v2_hold = get_scorer_version_metrics("SV-04-2.0", "held_out_test")

    # SV-04-1.0 has >90% headline agreement yet misses critical failures -> MUST fail calibration
    assert v1_cal["evaluation"]["metrics"]["agreement_rate"] >= 0.90
    assert v1_cal["evaluation"]["metrics"]["critical_failure_recall"] < 0.75
    assert v1_cal["calibration_gate"]["approved_for_monitoring"] is False

    # SV-04-2.0 passes ALL calibration checks on both calibration and locked held-out
    assert v2_cal["evaluation"]["metrics"]["critical_failure_recall"] >= 0.98
    assert v2_cal["evaluation"]["metrics"]["precision"] >= 0.90
    assert v2_cal["calibration_gate"]["approved_for_monitoring"] is True
    assert v2_hold["evaluation"]["metrics"]["critical_failure_recall"] >= 0.98
    assert v2_hold["calibration_gate"]["approved_for_monitoring"] is True
