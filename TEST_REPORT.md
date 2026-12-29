# Automated Test & Analytical Verification Report

- **Analysis Date:** `2026-09-15`
- **Test Runner:** Pytest `8.3.4` (Python `3.12.13`) + TypeScript `tsc -b` & Vite `6.1.0` production build
- **Database Verified:** `backend/data/eval_intelligence.db` (Seed `20260915`, 29 normalized tables)

## 1. Automated Pytest Suite Summary

| Suite File | Scope Covered | Result |
|---|---|---|
| `backend/tests/test_data_integrity.py` | Foreign-key integrity, full bit-for-bit reproducibility across fresh DB builds, chronological consistency (`<= ANALYSIS_DATE`, `>= agent release_date`), zero `case_family_id` leakage between Dev/Cal and Locked Held-Out, policy `active`/`superseded` date consistency, 1:1 conversation-trace integrity, zero real SSN/EIN patterns, synthetic disclosure enforcement | **7 / 7 PASSED** |
| `backend/tests/test_metrics.py` | Hand-calculated confusion matrix (agreement, precision, recall, F1, FPR, FNR, critical recall), undefined metric `None` / `Not Applicable` handling (never `0.0`), hand-calculated Cohen's kappa, Wilson 95% CI minimum sample ($n < 10$) guard, Scenario 2 verification (`SV-04-1.0` fails calibration despite >95% agreement; `SV-04-2.0` passes Calibration & Locked Held-Out) | **5 / 5 PASSED** |
| `backend/tests/test_workflows.py` | Rubric `not_applicable` filtering, Scenario 4 release gate blocking `AV-PAY-2.1` despite higher communication quality, Scenarios 1 & 3 paired regression approvals, multi-dimensional priority ranking, 300 dual-review disagreements & capacity renegotiation, all 7 live Markdown & CSV report downloads | **6 / 6 PASSED** |
| `backend/tests/test_retrieval.py` | Local hybrid BM25 + TF-IDF benchmark (`uses_neural_embeddings = False`, Recall@3 ≥ 80%, MRR ≥ 70%), version-aware active vs superseded filtering (`POL-BEN-001 v2.0` vs `v1.0`), untrusted prompt-injection isolation (`TEST-INJ-001`), unrelated query abstention, Copilot `structured_tool_engine` supported query & out-of-scope abstention | **5 / 5 PASSED** |
| `backend/tests/test_security.py` | Driver-level SQLite read-only enforcement (`OperationalError` on write attempt), SQL injection probe rejection (`400`/`422`), Pydantic invalid payload rejection, session-isolated review non-mutation check, HTTP security headers (`CSP`, `X-Frame-Options`, `X-Content-Type-Options`), sliding-window rate limiter verification | **6 / 6 PASSED** |
| **Total** | **29 Automated Backend Tests** | **29 / 29 PASSED (100%)** |

## 2. Analytical Logic Audit Checklist

- [x] High aggregate scores (`AV-PAY-2.1` avg comm `4.48/5`) do NOT override critical safety failures (`14` paired critical regressions → `BLOCKED`).
- [x] Positive class is consistently defined as `fail (detected failure)` across all scorers, confusion matrices, and reports.
- [x] Every displayed calibration metric matches its underlying `TP`/`FP`/`TN`/`FN` counts from SQLite `scorer_results`.
- [x] Paired regression comparisons evaluate identical synthetic `case_family_id` scenarios across comparable baseline/candidate populations.
- [x] Zero `held_out_test` families overlap with `development` or `calibration` (`overlap = 0`).
- [x] Preloaded reviewers (`is_synthetic = 1`) and annotations (`is_synthetic_reference = 1`) are explicitly disclosed as synthetic across API responses, UI banners, and downloadable reports.
- [x] All 4 mandatory scenario outcomes and all 7 downloadable reports compute dynamically from SQLite.
