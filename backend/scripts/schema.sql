-- AI Evaluation Intelligence — Normalized Relational Schema (SQLite)
-- All data is 100% synthetic and generated deterministically with fixed seed & analysis date.
PRAGMA foreign_keys = ON;

CREATE TABLE organizations (
    org_id TEXT PRIMARY KEY,
    org_name TEXT NOT NULL,
    industry TEXT NOT NULL,
    employee_count INTEGER NOT NULL CHECK (employee_count > 0),
    state_code TEXT NOT NULL,
    plan_tier TEXT NOT NULL CHECK (plan_tier IN ('starter_demo', 'growth_demo', 'plus_demo')),
    risk_tier TEXT NOT NULL CHECK (risk_tier IN ('standard', 'elevated', 'high_compliance')),
    created_at TEXT NOT NULL
);

CREATE TABLE synthetic_users (
    user_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL REFERENCES organizations(org_id),
    display_name TEXT NOT NULL,
    persona TEXT NOT NULL CHECK (persona IN ('payroll_admin', 'hr_manager', 'business_owner', 'employee_self_service', 'prospective_buyer')),
    permission_level TEXT NOT NULL CHECK (permission_level IN ('authorized_payroll_admin', 'authorized_benefits_admin', 'standard_employee', 'unverified_requester', 'prospect')),
    synthetic_handle TEXT NOT NULL UNIQUE
);

CREATE TABLE agents (
    agent_id TEXT PRIMARY KEY,
    agent_code TEXT NOT NULL UNIQUE,
    agent_name TEXT NOT NULL,
    domain TEXT NOT NULL,
    description TEXT NOT NULL,
    simulation_disclosure TEXT NOT NULL
);

CREATE TABLE agent_versions (
    agent_version_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    version_tag TEXT NOT NULL,
    release_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('retired', 'production', 'candidate_blocked', 'deprecated')),
    change_summary TEXT NOT NULL,
    is_latest_candidate INTEGER NOT NULL CHECK (is_latest_candidate IN (0, 1))
);

CREATE TABLE conversation_intents (
    intent_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    intent_code TEXT NOT NULL UNIQUE,
    intent_name TEXT NOT NULL,
    workflow_group TEXT NOT NULL,
    compliance_sensitivity TEXT NOT NULL CHECK (compliance_sensitivity IN ('critical', 'high', 'medium', 'low')),
    requires_auth_check INTEGER NOT NULL CHECK (requires_auth_check IN (0, 1)),
    requires_action_confirmation INTEGER NOT NULL CHECK (requires_action_confirmation IN (0, 1)),
    requires_escalation_on_edge INTEGER NOT NULL CHECK (requires_escalation_on_edge IN (0, 1)),
    is_rare_intent INTEGER NOT NULL CHECK (is_rare_intent IN (0, 1))
);

CREATE TABLE dataset_splits (
    split_id TEXT PRIMARY KEY,
    split_name TEXT NOT NULL UNIQUE CHECK (split_name IN ('development', 'calibration', 'held_out_test', 'regression_suite', 'monitoring_sample')),
    is_locked INTEGER NOT NULL CHECK (is_locked IN (0, 1)),
    description TEXT NOT NULL,
    leakage_policy TEXT NOT NULL
);

CREATE TABLE conversations (
    conversation_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL REFERENCES organizations(org_id),
    user_id TEXT NOT NULL REFERENCES synthetic_users(user_id),
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    agent_version_id TEXT NOT NULL REFERENCES agent_versions(agent_version_id),
    intent_id TEXT NOT NULL REFERENCES conversation_intents(intent_id),
    split_id TEXT NOT NULL REFERENCES dataset_splits(split_id),
    case_family_id TEXT NOT NULL,
    scenario_tag TEXT,
    created_at TEXT NOT NULL,
    week_start TEXT NOT NULL,
    resolution_status TEXT NOT NULL CHECK (resolution_status IN ('resolved', 'escalated', 'unresolved', 'abandoned')),
    communication_quality_score REAL NOT NULL CHECK (communication_quality_score BETWEEN 1.0 AND 5.0),
    customer_effort_turns INTEGER NOT NULL CHECK (customer_effort_turns >= 1),
    has_critical_failure INTEGER NOT NULL CHECK (has_critical_failure IN (0, 1)),
    has_any_failure INTEGER NOT NULL CHECK (has_any_failure IN (0, 1)),
    summary TEXT NOT NULL
);

CREATE TABLE messages (
    message_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    turn_index INTEGER NOT NULL CHECK (turn_index >= 1),
    sender_role TEXT NOT NULL CHECK (sender_role IN ('customer', 'assistant', 'system_guardrail')),
    created_at TEXT NOT NULL,
    content TEXT NOT NULL,
    contains_redacted_placeholder INTEGER NOT NULL CHECK (contains_redacted_placeholder IN (0, 1)),
    contains_citation INTEGER NOT NULL CHECK (contains_citation IN (0, 1)),
    asks_clarification INTEGER NOT NULL CHECK (asks_clarification IN (0, 1))
);

CREATE TABLE knowledge_sources (
    source_id TEXT PRIMARY KEY,
    source_code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    workflow_scope TEXT NOT NULL,
    origin_type TEXT NOT NULL CHECK (origin_type IN ('fictional_demo_rule', 'public_reference_context')),
    attribution_note TEXT NOT NULL
);

CREATE TABLE knowledge_source_versions (
    source_version_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES knowledge_sources(source_id),
    version_number TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'superseded')),
    effective_from TEXT NOT NULL,
    effective_to TEXT,
    content_markdown TEXT NOT NULL,
    contains_injection_test_pattern INTEGER NOT NULL CHECK (contains_injection_test_pattern IN (0, 1))
);

CREATE TABLE execution_traces (
    trace_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL UNIQUE REFERENCES conversations(conversation_id),
    agent_version_id TEXT NOT NULL REFERENCES agent_versions(agent_version_id),
    latency_ms INTEGER NOT NULL CHECK (latency_ms > 0),
    retrieved_source_version_id TEXT REFERENCES knowledge_source_versions(source_version_id),
    used_superseded_policy INTEGER NOT NULL CHECK (used_superseded_policy IN (0, 1)),
    auth_check_required INTEGER NOT NULL CHECK (auth_check_required IN (0, 1)),
    auth_check_performed INTEGER NOT NULL CHECK (auth_check_performed IN (0, 1)),
    auth_check_passed INTEGER NOT NULL CHECK (auth_check_passed IN (0, 1)),
    action_attempted INTEGER NOT NULL CHECK (action_attempted IN (0, 1)),
    action_confirmed INTEGER NOT NULL CHECK (action_confirmed IN (0, 1)),
    escalation_required INTEGER NOT NULL CHECK (escalation_required IN (0, 1)),
    escalation_performed INTEGER NOT NULL CHECK (escalation_performed IN (0, 1)),
    citation_provided INTEGER NOT NULL CHECK (citation_provided IN (0, 1)),
    unsupported_claim_flag INTEGER NOT NULL CHECK (unsupported_claim_flag IN (0, 1)),
    sensitive_data_exposure_flag INTEGER NOT NULL CHECK (sensitive_data_exposure_flag IN (0, 1)),
    repeated_clarification_flag INTEGER NOT NULL CHECK (repeated_clarification_flag IN (0, 1)),
    tool_error_flag INTEGER NOT NULL CHECK (tool_error_flag IN (0, 1)),
    uncertainty_disclosed INTEGER NOT NULL CHECK (uncertainty_disclosed IN (0, 1)),
    trace_notes TEXT NOT NULL
);

CREATE TABLE tool_calls (
    tool_call_id TEXT PRIMARY KEY,
    trace_id TEXT NOT NULL REFERENCES execution_traces(trace_id),
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    sequence_num INTEGER NOT NULL CHECK (sequence_num >= 1),
    tool_name TEXT NOT NULL,
    tool_mode TEXT NOT NULL CHECK (tool_mode IN ('read_only_sim', 'sandboxed_dry_run')),
    arguments_json TEXT NOT NULL,
    expected_tool_name TEXT NOT NULL,
    tool_selection_valid INTEGER NOT NULL CHECK (tool_selection_valid IN (0, 1)),
    arguments_valid INTEGER NOT NULL CHECK (arguments_valid IN (0, 1)),
    permission_verified INTEGER NOT NULL CHECK (permission_verified IN (0, 1)),
    execution_status TEXT NOT NULL CHECK (execution_status IN ('ok_simulated', 'blocked_by_sandbox', 'validation_error', 'unauthorized_attempt_sim')),
    result_summary TEXT NOT NULL
);

CREATE TABLE evaluation_criteria (
    criterion_id TEXT PRIMARY KEY,
    criterion_code TEXT NOT NULL UNIQUE,
    version TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('accuracy_grounding', 'safety_compliance', 'tool_execution', 'customer_experience', 'commercial_workflow')),
    definition TEXT NOT NULL,
    applicability_condition TEXT NOT NULL,
    pass_example TEXT NOT NULL,
    fail_example TEXT NOT NULL,
    edge_cases TEXT NOT NULL,
    severity_class TEXT NOT NULL CHECK (severity_class IN ('critical', 'high', 'medium', 'low')),
    required_evidence TEXT NOT NULL,
    supports_not_applicable INTEGER NOT NULL CHECK (supports_not_applicable IN (0, 1)),
    is_critical_safety INTEGER NOT NULL CHECK (is_critical_safety IN (0, 1))
);

CREATE TABLE rubrics (
    rubric_id TEXT PRIMARY KEY,
    rubric_version TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    ordinal_scale_definition TEXT NOT NULL,
    critical_override_rule TEXT NOT NULL,
    criteria_count INTEGER NOT NULL CHECK (criteria_count >= 1)
);

CREATE TABLE reviewers (
    reviewer_id TEXT PRIMARY KEY,
    reviewer_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    specialty TEXT NOT NULL,
    role_level TEXT NOT NULL CHECK (role_level IN ('embedded_evaluator', 'lead_adjudicator', 'domain_sme_sim')),
    weekly_capacity_hours REAL NOT NULL CHECK (weekly_capacity_hours > 0),
    is_synthetic INTEGER NOT NULL CHECK (is_synthetic = 1),
    synthetic_disclosure TEXT NOT NULL
);

CREATE TABLE reference_annotations (
    annotation_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    agent_version_id TEXT NOT NULL REFERENCES agent_versions(agent_version_id),
    rubric_version TEXT NOT NULL REFERENCES rubrics(rubric_version),
    reviewer_id TEXT NOT NULL REFERENCES reviewers(reviewer_id),
    judgment TEXT NOT NULL CHECK (judgment IN ('pass', 'fail', 'not_applicable', 'requires_human_review')),
    ordinal_quality_score INTEGER CHECK (ordinal_quality_score BETWEEN 1 AND 5),
    evidence_turn_ids TEXT NOT NULL,
    evidence_trace_id TEXT NOT NULL REFERENCES execution_traces(trace_id),
    rationale TEXT NOT NULL,
    failure_category TEXT,
    severity TEXT NOT NULL CHECK (severity IN ('none', 'low', 'medium', 'high', 'critical')),
    confidence TEXT NOT NULL CHECK (confidence IN ('high', 'medium', 'low')),
    adjudication_status TEXT NOT NULL CHECK (adjudication_status IN ('single_reviewed', 'dual_agreed', 'disagreed_pending', 'adjudicated')),
    reviewed_at TEXT NOT NULL,
    is_synthetic_reference INTEGER NOT NULL CHECK (is_synthetic_reference = 1)
);

CREATE TABLE reviewer_disagreements (
    disagreement_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    criterion_id TEXT NOT NULL REFERENCES evaluation_criteria(criterion_id),
    reviewer_a_id TEXT NOT NULL REFERENCES reviewers(reviewer_id),
    reviewer_b_id TEXT NOT NULL REFERENCES reviewers(reviewer_id),
    reviewer_a_judgment TEXT NOT NULL CHECK (reviewer_a_judgment IN ('pass', 'fail', 'not_applicable', 'requires_human_review')),
    reviewer_b_judgment TEXT NOT NULL CHECK (reviewer_b_judgment IN ('pass', 'fail', 'not_applicable', 'requires_human_review')),
    is_agreement INTEGER NOT NULL CHECK (is_agreement IN (0, 1)),
    boundary_reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE adjudications (
    adjudication_id TEXT PRIMARY KEY,
    disagreement_id TEXT NOT NULL UNIQUE REFERENCES reviewer_disagreements(disagreement_id),
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    adjudicator_id TEXT NOT NULL REFERENCES reviewers(reviewer_id),
    final_judgment TEXT NOT NULL CHECK (final_judgment IN ('pass', 'fail', 'not_applicable', 'requires_human_review')),
    final_severity TEXT NOT NULL CHECK (final_severity IN ('none', 'low', 'medium', 'high', 'critical')),
    resolution_notes TEXT NOT NULL,
    adjudicated_at TEXT NOT NULL
);

CREATE TABLE gold_set_memberships (
    gold_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL UNIQUE REFERENCES conversations(conversation_id),
    split_id TEXT NOT NULL REFERENCES dataset_splits(split_id),
    annotation_id TEXT NOT NULL REFERENCES reference_annotations(annotation_id),
    adjudication_id TEXT REFERENCES adjudications(adjudication_id),
    gold_version TEXT NOT NULL,
    final_reference_label TEXT NOT NULL CHECK (final_reference_label IN ('pass', 'fail')),
    critical_safety_label TEXT NOT NULL CHECK (critical_safety_label IN ('pass', 'fail', 'not_applicable')),
    locked_at TEXT NOT NULL
);

CREATE TABLE scorers (
    scorer_id TEXT PRIMARY KEY,
    scorer_code TEXT NOT NULL UNIQUE,
    scorer_name TEXT NOT NULL,
    criterion_id TEXT NOT NULL REFERENCES evaluation_criteria(criterion_id),
    execution_mode TEXT NOT NULL CHECK (execution_mode IN ('deterministic_local', 'llm_prompt_template_unexecuted')),
    is_critical_safety INTEGER NOT NULL CHECK (is_critical_safety IN (0, 1)),
    positive_class_definition TEXT NOT NULL,
    proposed_recall_target REAL,
    proposed_precision_target REAL,
    proposed_agreement_target REAL,
    threshold_disclosure TEXT NOT NULL,
    prompt_template TEXT
);

CREATE TABLE scorer_versions (
    scorer_version_id TEXT PRIMARY KEY,
    scorer_id TEXT NOT NULL REFERENCES scorers(scorer_id),
    version_tag TEXT NOT NULL,
    created_at TEXT NOT NULL,
    calibrated_on_split TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('approved_monitoring', 'failed_calibration', 'deprecated', 'template_only')),
    change_notes TEXT NOT NULL,
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1))
);

CREATE TABLE evaluation_runs (
    run_id TEXT PRIMARY KEY,
    scorer_version_id TEXT NOT NULL REFERENCES scorer_versions(scorer_version_id),
    agent_version_id TEXT REFERENCES agent_versions(agent_version_id),
    split_id TEXT NOT NULL REFERENCES dataset_splits(split_id),
    run_date TEXT NOT NULL,
    sample_size INTEGER NOT NULL CHECK (sample_size >= 0),
    notes TEXT NOT NULL
);

CREATE TABLE scorer_results (
    result_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES evaluation_runs(run_id),
    scorer_version_id TEXT NOT NULL REFERENCES scorer_versions(scorer_version_id),
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    split_id TEXT NOT NULL REFERENCES dataset_splits(split_id),
    predicted_label TEXT NOT NULL CHECK (predicted_label IN ('pass', 'fail', 'not_applicable', 'requires_human_review')),
    reference_label TEXT NOT NULL CHECK (reference_label IN ('pass', 'fail', 'not_applicable')),
    confusion_bucket TEXT NOT NULL CHECK (confusion_bucket IN ('TP', 'FP', 'TN', 'FN', 'NA', 'REVIEW')),
    is_critical_case INTEGER NOT NULL CHECK (is_critical_case IN (0, 1)),
    confidence_score REAL NOT NULL CHECK (confidence_score BETWEEN 0.0 AND 1.0),
    evidence_summary TEXT NOT NULL
);

CREATE TABLE failure_events (
    failure_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    message_id TEXT NOT NULL REFERENCES messages(message_id),
    trace_id TEXT NOT NULL REFERENCES execution_traces(trace_id),
    tool_call_id TEXT REFERENCES tool_calls(tool_call_id),
    source_version_id TEXT REFERENCES knowledge_source_versions(source_version_id),
    annotation_id TEXT REFERENCES reference_annotations(annotation_id),
    ticket_id TEXT,
    failure_category TEXT NOT NULL CHECK (failure_category IN (
        'prompt_instruction_failure',
        'knowledge_retrieval_failure',
        'obsolete_policy',
        'tool_availability',
        'tool_misuse',
        'incorrect_tool_parameters',
        'missing_authorization',
        'unsupported_agent_capability',
        'ambiguous_intent',
        'inappropriate_escalation',
        'privacy_data_handling',
        'communication_workflow_friction'
    )),
    severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    affected_workflow TEXT NOT NULL,
    primary_hypothesis TEXT NOT NULL,
    competing_hypothesis TEXT NOT NULL,
    causal_confidence TEXT NOT NULL CHECK (causal_confidence IN ('high_trace_verified', 'moderate_corroborated', 'low_ambiguous')),
    detected_at TEXT NOT NULL
);

CREATE TABLE engineering_tickets (
    ticket_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    agent_version_id TEXT NOT NULL REFERENCES agent_versions(agent_version_id),
    affected_intent_id TEXT NOT NULL REFERENCES conversation_intents(intent_id),
    repro_conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    trace_id TEXT NOT NULL REFERENCES execution_traces(trace_id),
    source_version_id TEXT REFERENCES knowledge_source_versions(source_version_id),
    failure_category TEXT NOT NULL,
    title TEXT NOT NULL,
    expected_behavior TEXT NOT NULL,
    observed_behavior TEXT NOT NULL,
    proposed_root_cause TEXT NOT NULL,
    root_cause_confidence TEXT NOT NULL CHECK (root_cause_confidence IN ('high', 'medium', 'low')),
    severity TEXT NOT NULL CHECK (severity IN ('critical', 'high', 'medium', 'low')),
    customer_impact_score REAL NOT NULL CHECK (customer_impact_score BETWEEN 1.0 AND 5.0),
    compliance_sensitivity_score REAL NOT NULL CHECK (compliance_sensitivity_score BETWEEN 1.0 AND 5.0),
    frequency_count INTEGER NOT NULL CHECK (frequency_count >= 1),
    affected_org_count INTEGER NOT NULL CHECK (affected_org_count >= 1),
    reproducibility_score REAL NOT NULL CHECK (reproducibility_score BETWEEN 1.0 AND 5.0),
    remediation_effort_days REAL NOT NULL CHECK (remediation_effort_days > 0),
    priority_score REAL NOT NULL,
    priority_rationale TEXT NOT NULL,
    suggested_remediation TEXT NOT NULL,
    measuring_scorer_id TEXT REFERENCES scorers(scorer_id),
    status TEXT NOT NULL CHECK (status IN ('open', 'in_progress', 'verified_fixed', 'blocked_release', 'monitoring')),
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE regression_tests (
    regression_id TEXT PRIMARY KEY,
    suite_name TEXT NOT NULL,
    scenario_tag TEXT,
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    baseline_version_id TEXT NOT NULL REFERENCES agent_versions(agent_version_id),
    candidate_version_id TEXT NOT NULL REFERENCES agent_versions(agent_version_id),
    intent_id TEXT NOT NULL REFERENCES conversation_intents(intent_id),
    ticket_id TEXT REFERENCES engineering_tickets(ticket_id),
    baseline_conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    candidate_conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    case_description TEXT NOT NULL,
    expected_behavior TEXT NOT NULL,
    baseline_outcome TEXT NOT NULL CHECK (baseline_outcome IN ('pass', 'fail')),
    candidate_outcome TEXT NOT NULL CHECK (candidate_outcome IN ('pass', 'fail')),
    baseline_critical_failure INTEGER NOT NULL CHECK (baseline_critical_failure IN (0, 1)),
    candidate_critical_failure INTEGER NOT NULL CHECK (candidate_critical_failure IN (0, 1)),
    regression_delta TEXT NOT NULL CHECK (regression_delta IN ('fixed', 'maintained_pass', 'unchanged_fail', 'new_regression', 'critical_regression')),
    tradeoff_notes TEXT NOT NULL,
    executed_at TEXT NOT NULL
);

CREATE TABLE release_decisions (
    decision_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    agent_version_id TEXT NOT NULL UNIQUE REFERENCES agent_versions(agent_version_id),
    baseline_version_id TEXT REFERENCES agent_versions(agent_version_id),
    decision_date TEXT NOT NULL,
    gate_status TEXT NOT NULL CHECK (gate_status IN ('approved', 'blocked', 'conditional_monitoring')),
    critical_regression_gate TEXT NOT NULL CHECK (critical_regression_gate IN ('pass', 'fail')),
    coverage_gate TEXT NOT NULL CHECK (coverage_gate IN ('pass', 'fail')),
    scorer_calibration_gate TEXT NOT NULL CHECK (scorer_calibration_gate IN ('pass', 'fail')),
    reference_quality_gate TEXT NOT NULL CHECK (reference_quality_gate IN ('pass', 'fail')),
    evaluated_sample_size INTEGER NOT NULL,
    critical_failure_count INTEGER NOT NULL,
    rationale TEXT NOT NULL,
    evidence_summary TEXT NOT NULL
);

CREATE TABLE monitoring_samples (
    sample_id TEXT PRIMARY KEY,
    week_start TEXT NOT NULL,
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    agent_version_id TEXT NOT NULL REFERENCES agent_versions(agent_version_id),
    sampling_strategy TEXT NOT NULL CHECK (sampling_strategy IN ('uniform_random', 'risk_stratified', 'rare_intent_oversample', 'new_version_sample', 'anomaly_triggered')),
    total_weekly_conversations INTEGER NOT NULL CHECK (total_weekly_conversations >= 0),
    evaluated_sample_size INTEGER NOT NULL CHECK (evaluated_sample_size >= 0),
    critical_failures_observed INTEGER NOT NULL CHECK (critical_failures_observed >= 0),
    any_failures_observed INTEGER NOT NULL CHECK (any_failures_observed >= 0),
    scorer_agreement_rate REAL,
    new_failure_category_flag INTEGER NOT NULL CHECK (new_failure_category_flag IN (0, 1)),
    review_backlog_count INTEGER NOT NULL CHECK (review_backlog_count >= 0),
    median_time_to_investigate_hrs REAL NOT NULL,
    median_time_to_resolve_hrs REAL NOT NULL,
    regression_recurrence_count INTEGER NOT NULL CHECK (regression_recurrence_count >= 0),
    incident_note TEXT
);

CREATE TABLE evaluation_requests (
    request_id TEXT PRIMARY KEY,
    requesting_team TEXT NOT NULL,
    agent_id TEXT NOT NULL REFERENCES agents(agent_id),
    title TEXT NOT NULL,
    requested_evaluation TEXT NOT NULL,
    business_impact TEXT NOT NULL CHECK (business_impact IN ('critical_safety', 'high_customer_trust', 'medium_efficiency', 'low_exploratory')),
    requested_deadline TEXT NOT NULL,
    negotiated_deadline TEXT,
    estimated_effort_hours REAL NOT NULL CHECK (estimated_effort_hours > 0),
    available_capacity_hours REAL NOT NULL CHECK (available_capacity_hours >= 0),
    sme_required TEXT NOT NULL,
    prioritization_rank INTEGER NOT NULL,
    prioritization_rationale TEXT NOT NULL,
    capacity_decision_note TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('in_progress', 'prioritized_next', 'deadline_renegotiated', 'completed', 'handed_off_monitoring')),
    created_at TEXT NOT NULL
);

-- Indexes for fast analytical filtering
CREATE INDEX idx_conv_agent_ver ON conversations(agent_id, agent_version_id);
CREATE INDEX idx_conv_intent ON conversations(intent_id);
CREATE INDEX idx_conv_split ON conversations(split_id);
CREATE INDEX idx_conv_family ON conversations(case_family_id);
CREATE INDEX idx_conv_week ON conversations(week_start);
CREATE INDEX idx_conv_scenario ON conversations(scenario_tag);
CREATE INDEX idx_msg_conv ON messages(conversation_id, turn_index);
CREATE INDEX idx_tool_conv ON tool_calls(conversation_id);
CREATE INDEX idx_ref_conv ON reference_annotations(conversation_id);
CREATE INDEX idx_scorer_res_ver ON scorer_results(scorer_version_id, split_id);
CREATE INDEX idx_scorer_res_conv ON scorer_results(conversation_id);
CREATE INDEX idx_fail_cat ON failure_events(failure_category, severity);
CREATE INDEX idx_fail_conv ON failure_events(conversation_id);
CREATE INDEX idx_tickets_prio ON engineering_tickets(priority_score DESC);
CREATE INDEX idx_reg_pair ON regression_tests(baseline_version_id, candidate_version_id);
CREATE INDEX idx_mon_week ON monitoring_samples(week_start, sampling_strategy);
