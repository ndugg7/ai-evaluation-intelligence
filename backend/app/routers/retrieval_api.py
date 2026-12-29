from __future__ import annotations

from fastapi import APIRouter, Query

from app.db import fetch_all
from app.retrieval import get_retriever, run_retrieval_benchmark
from app.security import reject_sql_injection_probe, validate_safe_query_text

router = APIRouter(prefix="/api/retrieval", tags=["retrieval"])


@router.get("/search")
def search_knowledge(
    q: str = Query(..., min_length=2, max_length=200),
    top_k: int = Query(default=5, ge=1, le=15),
    workflow: str | None = Query(default=None, max_length=50),
    as_of_date: str | None = Query(default=None, max_length=15),
    include_superseded: bool = False,
) -> dict:
    q_clean = validate_safe_query_text(q, max_len=200, field_name="q")
    reject_sql_injection_probe(workflow, "workflow")
    reject_sql_injection_probe(as_of_date, "as_of_date")
    retriever = get_retriever()
    return retriever.search(
        query=q_clean or "",
        top_k=top_k,
        workflow=workflow,
        as_of_date=as_of_date,
        include_superseded=include_superseded,
    )


@router.get("/documents")
def list_documents(origin_type: str | None = Query(default=None, max_length=40)) -> dict:
    reject_sql_injection_probe(origin_type, "origin_type")
    clauses = ["1=1"]
    params: list = []
    if origin_type and origin_type != "all":
        clauses.append("ks.origin_type = ?")
        params.append(origin_type)
    docs = fetch_all(
        f"""
        SELECT ks.source_id, ks.source_code, ks.title, ks.category, ks.workflow_scope,
               ks.origin_type, ks.attribution_note,
               ksv.source_version_id, ksv.version_number, ksv.status,
               ksv.effective_from, ksv.effective_to, ksv.contains_injection_test_pattern
        FROM knowledge_sources ks
        JOIN knowledge_source_versions ksv ON ksv.source_id = ks.source_id
        WHERE {' AND '.join(clauses)}
        ORDER BY ks.origin_type, ks.source_code, ksv.version_number
        """,
        params,
    )
    return {
        "total_versions": len(docs),
        "scope_boundary_notice": (
            "Fictional demonstration rules (`fictional_demo_rule`) are strictly separated from public contextual "
            "references (`public_reference_context`). Real-world legal, tax, payroll, and benefits questions are outside scope."
        ),
        "documents": docs,
    }


@router.get("/benchmark")
def retrieval_benchmark() -> dict:
    return run_retrieval_benchmark()
