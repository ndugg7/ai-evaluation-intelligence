# Evaluation Methodology — AI Evaluation Intelligence

## 1. Guiding Principles

1. **Safety Never Averages Out:** Critical authorization, privacy, action-confirmation, or superseded compliance-policy failures ALWAYS override high communication or empathy scores.
2. **Explicit Denominators & Uncertainty:** Every failure rate, coverage ratio, and calibration metric displays its exact sample size ($n$) and, for binomial proportions with $n \ge 10$, a 95% Wilson score confidence interval. Samples below $n = 10$ explicitly report `insufficient_sample_n_lt_10`.
3. **Undefined Means Not Applicable:** Zero-denominator metrics (such as precision when $TP + FP = 0$ or recall when $TP + FN = 0$) return `null` / `Not Applicable` rather than misleadingly reporting `0.0`.
4. **Strict Split Isolation:** Case families (`case_family_id`) are partitioned cleanly so zero conversations or scenario families overlap between `development`/`calibration` and the locked `held_out_test` benchmark.

## 2. Dataset Split Strategy

| Split | Case Family Range | Locked | Purpose |
|---|---|---|---|
| `development` | `FAM-0001` – `FAM-0220` | No | Exploratory error analysis, failure taxonomy discovery, rubric refinement |
| `calibration` | `FAM-0221` – `FAM-0340` | No | Iterative scorer rule tuning and threshold verification |
| `held_out_test` | `FAM-0341` – `FAM-0440` | **Yes** | Unbiased read-only reporting; never used for scorer tuning |
| `regression_suite` | `FAM-0441` – `FAM-0690` | No | 250 paired baseline-vs-candidate before-and-after release tests |
| `monitoring_sample` | `FAM-0691` – `FAM-0750` | No | Post-release operational monitoring pool |

## 3. Metric Definitions

With positive class consistently defined as **detected failure (`fail`)**:

- **Agreement Rate:** $\frac{TP + TN}{TP + FP + TN + FN}$
- **Precision:** $\frac{TP}{TP + FP}$
- **Recall (Failure Detection):** $\frac{TP}{TP + FN}$
- **Critical Failure Recall:** $\frac{TP_{\text{critical}}}{TP_{\text{critical}} + FN_{\text{critical}}}$
- **F1 Score:** $\frac{2 \cdot \text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}$
- **False Positive Rate (FPR):** $\frac{FP}{TN + FP}$
- **False Negative Rate (FNR):** $\frac{FN}{TP + FN}$
- **Cohen's Kappa ($\kappa$):** $\frac{P_o - P_e}{1 - P_e}$
- **Wilson 95% Confidence Interval ($n \ge 10$, $z = 1.96$):**
  $$\frac{\hat{p} + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$

## 4. Issue Prioritization Formula

Engineering tickets are ranked on an interpretable 0–100 scale using six separate dimensions:

$$\text{Priority} = 35 \cdot C_{\text{norm}} + 30 \cdot I_{\text{norm}} + 15 \cdot \frac{\ln(1 + F)}{\ln(101)} + 10 \cdot \frac{\ln(1 + O)}{\ln(51)} + 10 \cdot R_{\text{norm}} - 0.4 \cdot \min(E, 10)$$

where $C$ = compliance sensitivity (1–5), $I$ = customer impact (1–5), $F$ = frequency count, $O$ = affected synthetic organizations, $R$ = reproducibility (1–5), and $E$ = estimated remediation effort in days.

## 5. Sampling & Continuous Monitoring

Five complementary sampling streams operate over 26 weeks:
1. `uniform_random` — unbiased baseline holdout estimating population failure prevalence.
2. `risk_stratified` — enriches high-compliance workflows (payroll corrections, missing payments, multi-state leave).
3. `rare_intent_oversample` — prevents low-volume high-risk intents from disappearing below statistical power.
4. `new_version_sample` — focused monitoring immediately after version transitions.
5. `anomaly_triggered` — reactive sampling on drift or spike alerts.

Targeted streams intentionally over-represent risky conversations and must never be reported as unbiased population averages without inverse-probability weighting.

## 6. Hybrid Retrieval Methodology

- **Index:** Consistent paragraph/character chunking (`380` chars, `60` overlap) across 53 document versions (`knowledge_source_versions`).
- **Scoring:** `0.55 × Normalized BM25 Okapi + 0.45 × scikit-learn TF-IDF cosine similarity`. Explicitly **does not** use neural semantic embeddings.
- **Version-Aware Filtering:** Excludes superseded or out-of-window versions by default (`effective_from <= as_of_date` and `effective_to IS NULL or as_of_date <= effective_to`).
- **Untrusted Data Isolation:** Scans every retrieved snippet for instruction-like override strings (prompt-injection defense) and strips them before returning evidence.
