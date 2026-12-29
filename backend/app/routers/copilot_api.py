from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.copilot import VERIFIED_ANALYSES, run_copilot_analysis
from app.security import reject_sql_injection_probe, validate_safe_query_text

router = APIRouter(prefix="/api/copilot", tags=["copilot"])


class CopilotRequest(BaseModel):
    query: str = Field(default="", max_length=300)
    analysis_id: str | None = Field(default=None, max_length=60)
    conversation_id: str | None = Field(default=None, max_length=25)


@router.get("/capabilities")
def copilot_capabilities() -> dict:
    return {
        "engine_mode": "structured_tool_engine",
        "uses_live_llm": False,
        "read_only": True,
        "disclosure": (
            "Read-only structured evaluation assistant (`structured_tool_engine`). Does not invoke a live external LLM, "
            "cannot alter synthetic reference judgments, and abstains on unsupported or real-world legal/tax questions."
        ),
        "verified_analyses": VERIFIED_ANALYSES,
    }


@router.post("/analyze")
def analyze_copilot(payload: CopilotRequest) -> dict:
    q = validate_safe_query_text(payload.query, max_len=300, field_name="query") or ""
    reject_sql_injection_probe(payload.analysis_id, "analysis_id")
    reject_sql_injection_probe(payload.conversation_id, "conversation_id")
    return run_copilot_analysis(
        query=q,
        analysis_id=payload.analysis_id,
        conversation_id=payload.conversation_id,
    )
