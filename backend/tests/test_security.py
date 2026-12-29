"""
Pytest Suite 5: Public Demo Security — Read-Only DB Enforcement, Input Validation,
SQL Injection Rejection, Session-Isolated Submissions, Security Headers & Rate Limiting.
"""
from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.db import get_readonly_conn
from app.main import app
from app.security import RateLimiter

client = TestClient(app)


def test_database_connection_is_strictly_read_only():
    with get_readonly_conn() as conn:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM organizations WHERE org_id = 'ORG-0001'")


def test_sql_injection_probe_rejected():
    r = client.get("/api/conversations?agent_id=AGT-PAY';DROP TABLE conversations;--")
    assert r.status_code in (400, 422)

    r2 = client.get("/api/conversations/CONV-00001;DROP TABLE messages")
    assert r2.status_code == 400


def test_invalid_inputs_and_oversized_payload_rejected():
    # Invalid report format
    r = client.get("/api/reports/executive_briefing?format=exe")
    assert r.status_code == 422

    # Invalid workbench payload (rationale too short)
    r2 = client.post(
        "/api/workbench/session-review",
        json={
            "conversation_id": "CONV-00005",
            "criterion_id": "CRT-09",
            "judgment": "fail",
            "evidence_turns": "2",
            "rationale": "short",
        },
    )
    assert r2.status_code == 422


def test_session_review_does_not_mutate_shared_database():
    before = client.get("/api/workbench/queue").json()["total_annotations"]
    res = client.post(
        "/api/workbench/session-review",
        json={
            "conversation_id": "CONV-00005",
            "criterion_id": "CRT-09",
            "judgment": "fail",
            "ordinal_score": 1,
            "severity": "critical",
            "evidence_turns": "2,4",
            "rationale": "Verified trace missing verify_payroll_permission check before sandboxed dry-run.",
        },
    )
    assert res.status_code == 200
    assert res.json()["persisted_to_shared_db"] is False
    assert res.json()["session_isolated"] is True
    after = client.get("/api/workbench/queue").json()["total_annotations"]
    assert before == after


def test_security_headers_present():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in res.headers


def test_rate_limiter_enforces_threshold():
    rl = RateLimiter(max_requests=3, window_seconds=60)
    assert rl.check("10.0.0.1")[0] is True
    assert rl.check("10.0.0.1")[0] is True
    assert rl.check("10.0.0.1")[0] is True
    assert rl.check("10.0.0.1")[0] is False
