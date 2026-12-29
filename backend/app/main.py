"""
AI Evaluation Intelligence — FastAPI Application Entrypoint.
Serves both the REST API (/api/*) and compiled React frontend (/) from a single origin.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import APP_NAME, APP_VERSION, FRONTEND_DIST_DIR
from app.db import fetch_all
from app.retrieval import run_retrieval_benchmark
from app.routers import (
    calibration,
    conversations,
    copilot_api,
    failures,
    monitoring,
    overview,
    regressions,
    reports_api,
    retrieval_api,
    workbench,
)
from app.security import SecurityMiddleware

app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="Standalone, read-only AI Evaluation Intelligence demonstration platform.",
    docs_url="/api/docs",
    redoc_url=None,
)

app.add_middleware(SecurityMiddleware)

# Register modular API routers
app.include_router(overview.router)
app.include_router(conversations.router)
app.include_router(workbench.router)
app.include_router(calibration.router)
app.include_router(failures.router)
app.include_router(regressions.router)
app.include_router(monitoring.router)
app.include_router(retrieval_api.router)
app.include_router(copilot_api.router)
app.include_router(reports_api.router)


@app.get("/api/methodology")
def methodology_evidence() -> dict:
    """Live database table counts, split isolation proof, retrieval metrics, and source registry."""
    tables = [
        "organizations", "synthetic_users", "agents", "agent_versions", "conversation_intents",
        "dataset_splits", "conversations", "messages", "execution_traces", "tool_calls",
        "knowledge_sources", "knowledge_source_versions", "evaluation_criteria", "rubrics",
        "reviewers", "reference_annotations", "reviewer_disagreements", "adjudications",
        "gold_set_memberships", "scorers", "scorer_versions", "evaluation_runs", "scorer_results",
        "failure_events", "engineering_tickets", "regression_tests", "release_decisions",
        "monitoring_samples", "evaluation_requests",
    ]
    counts = []
    for t in tables:
        row = fetch_all(f"SELECT COUNT(*) AS cnt FROM {t}")[0]
        counts.append({"table": t, "row_count": row["cnt"]})

    sources = fetch_all(
        "SELECT source_code, title, category, origin_type, attribution_note FROM knowledge_sources ORDER BY origin_type DESC, source_code"
    )
    return {
        "seed": 20260915,
        "analysis_date": "2026-09-15",
        "window": "2026-03-16 to 2026-09-15 (26 weeks)",
        "table_counts": counts,
        "retrieval_benchmark": run_retrieval_benchmark(),
        "sources": sources,
        "limitations": [
            "All 2,500 conversations, 13,829 messages, 12 reviewers, and 1,250 reference annotations are synthetic and programmatically generated; no actual payroll specialists or human annotators rated these transcripts.",
            "All three AI agents are deterministic simulations, not live deployed generative models or Gusto production agents.",
            "Hybrid retrieval uses local BM25 + TF-IDF cosine similarity rather than neural semantic embeddings.",
            "Default Evaluation Copilot operates in deterministic `structured_tool_engine` mode without an external LLM.",
            "Calibration thresholds (98% safety recall, 90% precision, 85% agreement) are proposed demonstration targets, not Gusto standards.",
            "Real-world statutory tax, payroll, benefits, and employment-law questions are strictly outside operational scope.",
        ],
    }


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
def api_fallback(path: str) -> JSONResponse:
    raise HTTPException(status_code=404, detail=f"API endpoint /api/{path} not found.")


# Serve compiled React SPA if present
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(request: Request, full_path: str) -> FileResponse:
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        dist_root = FRONTEND_DIST_DIR.resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(dist_root)):
            return FileResponse(str(candidate))
        index_html = FRONTEND_DIST_DIR / "index.html"
        if index_html.exists():
            return FileResponse(str(index_html))
        raise HTTPException(status_code=404, detail="Frontend build not found.")
