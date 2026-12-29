# Architecture — AI Evaluation Intelligence

## 1. System Overview

AI Evaluation Intelligence is a standalone, single-origin full-stack web application designed for human-centered AI agent evaluation, automated scorer calibration, hybrid policy retrieval, failure investigation, and paired regression release gating.

- **Single-Origin Deployment:** FastAPI serves both REST API endpoints (`/api/*`) and the compiled React/Vite SPA (`/`) inside one multi-stage Docker container. No cross-origin proxy or external database is required.
- **Zero External LLM or Paid API Dependency:** All deterministic scorers, local hybrid retrieval (BM25 + TF-IDF cosine similarity), statistical calculations, and the read-only Evaluation Copilot (`structured_tool_engine`) execute locally.
- **Strict Read-Only Persistence:** Analytical endpoints open SQLite with `file:...?mode=ro` URI semantics and `PRAGMA query_only = ON`. Visitor workbench submissions are strictly session-isolated and never mutate the shared dataset.

## 2. Component Architecture

```mermaid
flowchart LR
    UI["React + TypeScript SPA<br/>(Vite, Recharts, TanStack Query)"] -->|Same-Origin JSON| API["FastAPI Server<br/>(SecurityMiddleware + Rate Limiter)"]
    API --> R1["Overview & Scenarios Router"]
    API --> R2["Conversations & Traces Router"]
    API --> R3["Human Eval Workbench Router"]
    API --> R4["Scorer Calibration Router"]
    API --> R5["Failure Intelligence Router"]
    API --> R6["Regression & Release Gate Router"]
    API --> R7["Monitoring & Intake Router"]
    API --> R8["Hybrid RAG & Copilot Routers"]
    API --> R9["Live Markdown/CSV Reports Router"]

    R4 --> SCR["Deterministic Scorers Engine"]
    R8 --> RET["Local Hybrid Retriever<br/>(0.55 BM25 + 0.45 TF-IDF)"]
    R8 --> COP["Read-Only Copilot<br/>(structured_tool_engine)"]
    R1 & R2 & R3 & R4 & R5 & R6 & R7 & R8 & R9 --> DB[("Read-Only SQLite<br/>eval_intelligence.db<br/>29 Tables • Seed 20260915")]
```

## 3. Data Flow & Evidence Chain

Every observed agent failure connects end-to-end across normalized tables:

`conversations` → `messages` → `execution_traces` → `tool_calls` & `knowledge_source_versions` → `failure_events` → `reference_annotations` → `engineering_tickets` → `regression_tests` → `release_decisions`.

## 4. Security Boundaries

- **Read-Only SQLite Connection:** Enforced at the SQLite driver layer (`mode=ro`) plus `PRAGMA query_only = ON`.
- **Parameterized Queries & Input Validation:** Every query uses `?` positional placeholders; Pydantic models validate payloads; SQL control syntax probes on structured filters are rejected (`400`/`422`).
- **Retrieval Prompt-Injection Isolation:** Retrieved policy passages are scanned as untrusted data; instruction-like override lines are stripped and flagged before display.
- **Middleware Controls:** Per-IP sliding-window rate limiting on `/api/*`, 128 KB body size ceiling, and strict HTTP security headers (`CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`).
- **Sandboxed Tool Simulation:** No live payroll, bank transfer, tax filing, benefit enrollment, or employee-record modification tools exist in the codebase.
