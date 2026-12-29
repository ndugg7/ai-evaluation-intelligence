# Data Dictionary — AI Evaluation Intelligence

- **Database Engine:** SQLite (read-only at runtime via `mode=ro` URI + `PRAGMA query_only = ON`)
- **Generation Script:** `backend/scripts/generate_data.py`
- **Deterministic Seed:** `20260915`
- **Fixed Analysis Date:** `2026-09-15` (26-week window: `2026-03-16` to `2026-09-15`)
- **Synthetic Guarantee:** Zero real organizations, zero real people, zero SSN/EIN/bank numbers, zero proprietary Gusto data.

| # | Table Name | Row Count | Primary Key | Key Foreign Keys & Analytical Purpose |
|---:|---|---:|---|---|
| 1 | `organizations` | 200 | `org_id` | Fictional small businesses with industry, headcount, state, demo plan tier, and compliance risk tier. |
| 2 | `synthetic_users` | 400 | `user_id` | FK `org_id`. Fictional user personas (`payroll_admin`, `hr_manager`, `business_owner`, `employee_self_service`, `prospective_buyer`) and permission levels. |
| 3 | `agents` | 3 | `agent_id` | Three simulated assistants: `AGT-PAY`, `AGT-BEN`, `AGT-GRW` with explicit simulation disclosure. |
| 4 | `agent_versions` | 6 | `agent_version_id` | FK `agent_id`. Tracks baseline, production, and blocked release candidates (`AV-PAY-1.0`, `AV-PAY-2.0`, `AV-PAY-2.1`, `AV-BEN-1.0`, `AV-BEN-1.1`, `AV-GRW-1.0`). |
| 5 | `conversation_intents` | 18 | `intent_id` | FK `agent_id`. Workflow taxonomy with compliance sensitivity, auth/confirmation/escalation requirements, and rare-intent flags. |
| 6 | `dataset_splits` | 5 | `split_id` | `development`, `calibration`, `held_out_test` (`is_locked=1`), `regression_suite`, `monitoring_sample`. |
| 7 | `conversations` | 2,500 | `conversation_id` | FKs `org_id`, `user_id`, `agent_id`, `agent_version_id`, `intent_id`, `split_id`. Includes `case_family_id` for anti-leakage separation, communication score, and critical/any failure flags. |
| 8 | `messages` | 13,829 | `message_id` | FK `conversation_id`. Turn-by-turn customer, assistant, and system guardrail messages (all redacted/masked placeholders). |
| 9 | `execution_traces` | 2,500 | `trace_id` | 1:1 FK `conversation_id`, FK `retrieved_source_version_id`. Stores latency, policy freshness, auth/confirmation/escalation flags, and defect signals. |
| 10 | `tool_calls` | 3,725 | `tool_call_id` | FKs `trace_id`, `conversation_id`. Read-only (`read_only_sim`) and dry-run (`sandboxed_dry_run`) tool invocations with JSON arguments and permission verification status. |
| 11 | `knowledge_sources` | 48 | `source_id` | Separates `fictional_demo_rule` documents from `public_reference_context` sources. |
| 12 | `knowledge_source_versions` | 53 | `source_version_id` | FK `source_id`. Active and superseded policy versions with `effective_from`, `effective_to`, markdown text, and prompt-injection test fixture flags. |
| 13 | `evaluation_criteria` | 17 | `criterion_id` | All 17 rubric dimensions with applicability conditions, pass/fail examples, edge cases, severity class, and safety override flags. |
| 14 | `rubrics` | 2 | `rubric_id` | Versioned rubric specifications (`rubric-v1.0`, `rubric-v1.1`) defining the 1–5 ordinal scale and hard critical-safety override rule. |
| 15 | `reviewers` | 12 | `reviewer_id` | Synthetic reviewer personas (`is_synthetic = 1` enforced by CHECK constraint) with specialties and weekly capacity hours. |
| 16 | `reference_annotations` | 1,250 | `annotation_id` | FKs `conversation_id`, `reviewer_id`, `evidence_trace_id`. Synthetic reference judgments (`is_synthetic_reference = 1`), evidence turns, rationale, severity, and adjudication status. |
| 17 | `reviewer_disagreements` | 300 | `disagreement_id` | FKs `conversation_id`, `criterion_id`, `reviewer_a_id`, `reviewer_b_id`. Independent dual-review pairs supporting Cohen's kappa analysis. |
| 18 | `adjudications` | 76 | `adjudication_id` | FKs `disagreement_id`, `conversation_id`, `adjudicator_id`. Final resolved labels and rationale for boundary disagreements. |
| 19 | `gold_set_memberships` | 500 | `gold_id` | FKs `conversation_id`, `split_id`, `annotation_id`, `adjudication_id`. Disjoint across `development` (150), `calibration` (175), and locked `held_out_test` (175). |
| 20 | `scorers` | 10 | `scorer_id` | FK `criterion_id`. 9 deterministic local scorers + 1 unexecuted illustrative LLM judge prompt template. |
| 21 | `scorer_versions` | 14 | `scorer_version_id` | FK `scorer_id`. Tracks legacy failed calibration versions (`SV-03-1.0`, `SV-04-1.0`, `SV-06-1.0`) vs upgraded calibrated versions. |
| 22 | `evaluation_runs` | 30 | `run_id` | FKs `scorer_version_id`, `split_id`. Run metadata and sample sizes across calibration, held-out, and regression splits. |
| 23 | `scorer_results` | 13,440 | `result_id` | FKs `run_id`, `scorer_version_id`, `conversation_id`, `split_id`. Per-case predicted vs reference labels and confusion bucket (`TP`/`FP`/`TN`/`FN`/`NA`). |
| 24 | `failure_events` | 349 | `failure_id` | Links `conversation_id` -> `message_id` -> `trace_id` -> `tool_call_id` -> `source_version_id` -> `annotation_id` -> `ticket_id` with primary & competing root-cause hypotheses. |
| 25 | `engineering_tickets` | 100 | `ticket_id` | Actionable remediation records with 6 separate priority dimensions, reproduction conversation, suggested remediation, and measuring scorer. |
| 26 | `regression_tests` | 250 | `regression_id` | Paired baseline vs candidate conversations across 3 release suites with outcome delta (`fixed`, `maintained_pass`, `unchanged_fail`, `critical_regression`). |
| 27 | `release_decisions` | 6 | `decision_id` | FK `agent_version_id`. Four-gate evaluation (`critical_regression`, `coverage`, `scorer_calibration`, `reference_quality`) with full evidence rationale. |
| 28 | `monitoring_samples` | 156 | `sample_id` | 26 weeks × 6 sampling tracks separating `uniform_random` baseline from targeted/stratified/anomaly review streams. |
| 29 | `evaluation_requests` | 80 | `request_id` | Evaluation intake backlog, effort vs weekly capacity hours, prioritization rank, and transparent deadline renegotiations. |
