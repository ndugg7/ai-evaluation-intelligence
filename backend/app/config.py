from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "eval_intelligence.db"

DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(DEFAULT_DB_PATH)))
if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = BASE_DIR / DATABASE_PATH

ANALYSIS_DATE = os.getenv("ANALYSIS_DATE", "2026-09-15")
APP_ENV = os.getenv("APP_ENV", "development")
PORT = int(os.getenv("PORT", "8791"))
HOST = os.getenv("HOST", "0.0.0.0")
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "240"))
MAX_REQUEST_BODY_BYTES = int(os.getenv("MAX_REQUEST_BODY_BYTES", "131072"))
ENABLE_EXTERNAL_LLM = os.getenv("ENABLE_EXTERNAL_LLM", "false").lower() == "true"

APP_NAME = "AI Evaluation Intelligence"
APP_VERSION = "1.0.0"
CREATOR_NAME = "Nandlal Duggirala"
GITHUB_REPO_URL = "https://github.com/ndugg7/ai-evaluation-intelligence"

SYNTHETIC_DISCLOSURE = (
    "Independent portfolio demonstration by Nandlal Duggirala. All organizations, conversations, "
    "policies, traces, reviewers, and reference labels are synthetic and programmatically generated "
    "with a deterministic seed. Not affiliated with Gusto; does not represent Gusto's proprietary "
    "systems, internal data, or actual AI agents."
)
