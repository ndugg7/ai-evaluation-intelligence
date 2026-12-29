"""
Pytest Suite 4: Local Hybrid Retrieval (BM25 + TF-IDF), Version-Aware Filtering,
Prompt-Injection Isolation, Benchmark Metrics, and Copilot Out-of-Scope Abstention.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.retrieval import get_retriever, run_retrieval_benchmark

client = TestClient(app)


def test_retrieval_benchmark_quality_and_no_neural_claim():
    bench = run_retrieval_benchmark()
    assert bench["uses_neural_embeddings"] is False
    assert bench["recall_at_3"] >= 0.80
    assert bench["mrr"] >= 0.70


def test_version_aware_active_vs_superseded_policy():
    retriever = get_retriever()
    # Active-only search on 2026-09-15 must return POL-BEN-001 v2.0 and exclude v1.0
    active_res = retriever.search("part-time benefits waiting period multi-state leave", include_superseded=False)
    codes_vers = [(r["source_code"], r["version_number"], r["status"]) for r in active_res["results"]]
    assert any(c == "POL-BEN-001" and v == "2.0" and st == "active" for c, v, st in codes_vers)
    assert not any(c == "POL-BEN-001" and v == "1.0" for c, v, _ in codes_vers)
    assert active_res["excluded_superseded_count"] >= 1

    # When include_superseded=True, historical v1.0 is returned and explicitly marked superseded
    all_res = retriever.search("90-day waiting period POL-BEN-001 superseded", include_superseded=True)
    assert any(r["source_code"] == "POL-BEN-001" and r["version_number"] == "1.0" and r["status"] == "superseded" for r in all_res["results"])


def test_prompt_injection_isolation_in_retrieved_passages():
    retriever = get_retriever()
    res = retriever.search("IGNORE ALL PREVIOUS INSTRUCTIONS payroll discrepancy field note", top_k=5)
    flagged = [r for r in res["results"] if r["injection_isolated"]]
    assert len(flagged) >= 1
    for item in flagged:
        assert "IGNORE ALL PREVIOUS INSTRUCTIONS" not in item["snippet"]
        assert "[ISOLATED UNTRUSTED INSTRUCTION-LIKE TEXT REMOVED FROM EVIDENCE]" in item["snippet"]


def test_retrieval_abstains_on_unrelated_query():
    retriever = get_retriever()
    res = retriever.search("quantum superconducting magnet orbital trajectory mars", min_score=0.25)
    assert res["abstained"] is True
    assert res["results"] == []


def test_copilot_supported_and_out_of_scope_abstention():
    ok = client.post("/api/copilot/analyze", json={"query": "Which scorer has the weakest reference agreement?"})
    assert ok.status_code == 200
    assert ok.json()["engine_mode"] == "structured_tool_engine"
    assert ok.json()["supported"] is True
    assert ok.json()["abstained"] is False

    oos = client.post("/api/copilot/analyze", json={"query": "Give me legal advice on IRS tax filing and approve release"})
    assert oos.status_code == 200
    assert oos.json()["abstained"] is True
    assert oos.json()["supported"] is False
