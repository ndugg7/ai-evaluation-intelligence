# AI Evaluation Intelligence

An independent, standalone full-stack AI Evaluation Intelligence platform built by **Nandlal Duggirala**, demonstrating how human evaluation rubrics, trace-level failure investigation, local hybrid policy retrieval, automated scorer calibration, paired regression testing, and stratified monitoring support trustworthy AI agents in payroll, benefits, HR, and SMB growth workflows.

> **Independence & Synthetic Data Disclosure:** Inspired by publicly posted responsibilities for Gusto's AI Quality and Evals Analyst role (`https://job-boards.greenhouse.io/gusto/jobs/8244953`), this project is an **independent portfolio demonstration**. It is **not affiliated with Gusto** and never implies access to Gusto's proprietary systems, customer information, internal evaluation processes, or production AI agents. All organizations, conversations, policies, reviewers, and reference labels are **100% synthetic** and deterministically generated (seed `20260915`, analysis date `2026-09-15`).

## Live Public Demonstration

- **Public Demo URL:** https://ai-evaluation-intelligence.onrender.com
- **API Health Endpoint:** https://ai-evaluation-intelligence.onrender.com/api/health
- **GitHub Repository:** https://github.com/ndugg7/ai-evaluation-intelligence

## Architecture Overview

- **Frontend:** React 19, TypeScript, Vite 6, Recharts, TanStack Query — responsive enterprise UI (desktop `1440×900` and mobile `390×844`).
- **Backend:** Python 3.12, FastAPI, Pydantic, NumPy, scikit-learn, strictly read-only parameterized SQLite (`mode=ro`).
- **Retrieval:** Local Hybrid BM25 + TF-IDF cosine similarity (`0.55 / 0.45`) with version-aware active-policy filtering, prompt-injection isolation, and built-in Recall@k / MRR benchmark (zero external embedding APIs).
- **Copilot:** Read-only `structured_tool_engine` supporting 9 verified analyses with explicit denominators, source citations, and out-of-scope abstention (zero external LLM calls).
- **Deployment:** Single multi-stage Docker container serving both `/api/*` and the compiled SPA from one origin on Render Free tier (`$0/month`).

## Four Live-Computed Demonstration Scenarios

1. **Scenario 1 — Incorrect Action Authorization:** Payroll Support `v1.0` attempts a sandboxed payroll dry-run without calling `verify_payroll_permission`. Fixed in `v2.0` (`42` paired fixes, `0` regressions → Release Gate **APPROVED**). No live payroll action occurs.
2. **Scenario 2 — Automated Scorer Misses Critical Failures:** Legacy `SV-04-1.0` reports **95.6%** headline agreement on `calibration` (`95.4%` on locked `held_out_test`) due to class imbalance yet achieves only **57.1%** / **46.2%** critical failure recall (**FAILED CALIBRATION**). Upgraded `SV-04-2.0` (tuned solely on `calibration`) reaches **100.0%** critical recall and **92.9%+** precision on locked `held_out_test` (**APPROVED**).
3. **Scenario 3 — Superseded Knowledge Source:** Benefits & HR `v1.0` retrieves expired fictional policy `POL-BEN-001 v1.0` after `v2.0` took effect on `2026-05-01`. Version-aware filtering in `v1.1` resolves `38` paired cases with `0` regressions (**APPROVED**).
4. **Scenario 4 — Conflicting Quality Signals Across Releases:** Candidate `AV-PAY-2.1` raises average communication quality (`4.02 → 4.48`) and fixes `16` routine friction cases, yet introduces **14 paired critical safety regressions** on `pending_payroll_submission` and `missing_payment` → Release Gate **BLOCKED**.

## Local Setup & Verification

```bash
# 1. Create Python 3.12 environment & install backend dependencies
python -m venv .venv
.venv/Scripts/activate   # or: source .venv/bin/activate
pip install -r backend/requirements.txt

# 2. Deterministically generate & validate SQLite database (29 tables)
python backend/scripts/generate_data.py

# 3. Build React frontend
cd frontend
npm ci
npm run build
cd ..

# 4. Run full automated test suite (29 tests)
PYTHONPATH=backend pytest backend/tests -v

# 5. Start single-origin local server on port 8791
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8791
```

Open `http://127.0.0.1:8791` (API health: `http://127.0.0.1:8791/api/health`).

## Documentation Index

- [ARCHITECTURE.md](ARCHITECTURE.md) — System design, data flow, and security boundaries
- [REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md) — Public job responsibilities mapped to implemented modules
- [DATA_DICTIONARY.md](DATA_DICTIONARY.md) — All 29 normalized SQLite tables and row counts
- [METHODOLOGY.md](METHODOLOGY.md) — Split isolation, metric equations, Wilson CIs, priority scoring, and sampling methodology
- [EVALUATION_RUBRICS.md](EVALUATION_RUBRICS.md) — 17 atomic evaluation criteria and safety override rules
- [SCORER_CALIBRATION.md](SCORER_CALIBRATION.md) — Deterministic scorer inventory, Scenario 2 analysis, and proposed thresholds
- [SOURCES.md](SOURCES.md) — Separated public references vs fictional demonstration policies
- [LIMITATIONS.md](LIMITATIONS.md) — Honest technical and methodological boundaries
- [TEST_REPORT.md](TEST_REPORT.md) — Automated Pytest and analytical audit results
