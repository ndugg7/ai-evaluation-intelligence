"""
Pytest Suite 1: Data Integrity, Reproducibility, Chronological Consistency & Anti-Leakage Validation.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from app.config import ANALYSIS_DATE, DATABASE_PATH
from app.db import fetch_all, fetch_one
from scripts.generate_data import generate_database


def test_foreign_key_integrity():
    conn = sqlite3.connect(f"file:{DATABASE_PATH.resolve().as_posix()}?mode=ro", uri=True)
    violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
    conn.close()
    assert violations == []


def test_dataset_reproducibility(tmp_path: Path):
    db_a = tmp_path / "repro_a.db"
    db_b = tmp_path / "repro_b.db"
    counts_a = generate_database(db_a)
    counts_b = generate_database(db_b)
    assert counts_a == counts_b

    ca = sqlite3.connect(str(db_a))
    cb = sqlite3.connect(str(db_b))
    rows_a = ca.execute("SELECT conversation_id, agent_version_id, has_critical_failure, communication_quality_score FROM conversations ORDER BY conversation_id LIMIT 50").fetchall()
    rows_b = cb.execute("SELECT conversation_id, agent_version_id, has_critical_failure, communication_quality_score FROM conversations ORDER BY conversation_id LIMIT 50").fetchall()
    ca.close()
    cb.close()
    assert rows_a == rows_b


def test_chronological_consistency():
    future_convs = fetch_one(
        "SELECT COUNT(*) AS cnt FROM conversations WHERE substr(created_at, 1, 10) > ?",
        (ANALYSIS_DATE,),
    )["cnt"]
    assert future_convs == 0

    before_release = fetch_one(
        """
        SELECT COUNT(*) AS cnt
        FROM conversations c
        JOIN agent_versions av ON av.agent_version_id = c.agent_version_id
        WHERE substr(c.created_at, 1, 10) < av.release_date
        """
    )["cnt"]
    assert before_release == 0


def test_dataset_split_zero_leakage():
    overlap = fetch_all(
        """
        SELECT DISTINCT c1.case_family_id
        FROM conversations c1
        JOIN conversations c2 ON c1.case_family_id = c2.case_family_id
        WHERE c1.split_id IN ('SPL-DEV', 'SPL-CAL')
          AND c2.split_id = 'SPL-HOLD'
        """
    )
    assert overlap == [], f"Found family leakage between dev/cal and held_out_test: {overlap}"


def test_policy_version_validity_and_superseded_flags():
    # Every active version must have effective_to IS NULL; superseded must have effective_to NOT NULL
    bad_active = fetch_one("SELECT COUNT(*) AS c FROM knowledge_source_versions WHERE status = 'active' AND effective_to IS NOT NULL")["c"]
    bad_sup = fetch_one("SELECT COUNT(*) AS c FROM knowledge_source_versions WHERE status = 'superseded' AND effective_to IS NULL")["c"]
    assert bad_active == 0
    assert bad_sup == 0


def test_conversation_trace_one_to_one_and_no_duplicate_ids():
    conv_cnt = fetch_one("SELECT COUNT(*) AS c FROM conversations")["c"]
    trace_cnt = fetch_one("SELECT COUNT(*) AS c FROM execution_traces")["c"]
    distinct_trace_conv = fetch_one("SELECT COUNT(DISTINCT conversation_id) AS c FROM execution_traces")["c"]
    assert conv_cnt == trace_cnt == distinct_trace_conv == 2500


def test_no_real_sensitive_patterns_and_synthetic_disclosures():
    msgs = fetch_all("SELECT message_id, content FROM messages")
    ssn_pat = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
    ein_pat = re.compile(r"\b\d{2}-\d{7}\b")
    for m in msgs:
        assert not ssn_pat.search(m["content"]), f"SSN pattern found in {m['message_id']}"
        assert not ein_pat.search(m["content"]), f"EIN pattern found in {m['message_id']}"

    non_syn_reviewers = fetch_one("SELECT COUNT(*) AS c FROM reviewers WHERE is_synthetic != 1")["c"]
    non_syn_anns = fetch_one("SELECT COUNT(*) AS c FROM reference_annotations WHERE is_synthetic_reference != 1")["c"]
    assert non_syn_reviewers == 0
    assert non_syn_anns == 0
