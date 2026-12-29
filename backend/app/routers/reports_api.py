from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.reports import REPORT_CATALOG, generate_report
from app.security import reject_sql_injection_probe

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("")
def list_reports() -> dict:
    return {
        "reports": [
            {"report_type": k, "title": v, "formats": ["md", "csv"]}
            for k, v in REPORT_CATALOG.items()
        ]
    }


@router.get("/{report_type}")
def download_report(
    report_type: str,
    format: str = Query(default="md", pattern="^(md|csv)$"),
    agent_id: str | None = Query(default=None, max_length=20),
) -> Response:
    reject_sql_injection_probe(report_type, "report_type")
    reject_sql_injection_probe(agent_id, "agent_id")
    try:
        content, media_type, filename = generate_report(report_type=report_type, fmt=format, agent_id=agent_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
