"""
Local Hybrid Retrieval Engine (BM25 + TF-IDF cosine similarity).

Explicit methodological honesty:
- Uses local BM25 Okapi keyword scoring combined with scikit-learn TF-IDF vector cosine similarity.
- Does NOT use neural semantic embeddings or external embedding APIs.
- Supports version-aware active policy filtering and effective-date scoping.
- Treats retrieved content strictly as untrusted data and isolates prompt-injection patterns.
- Abstains cleanly when evidence relevance falls below minimum threshold.
- Includes built-in retrieval benchmark (Recall@3, Recall@5, MRR) on a labeled relevance set.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import ANALYSIS_DATE
from app.db import fetch_all
from app.security import detect_and_isolate_injection

TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def _chunk_document(text: str, chunk_size: int = 380, overlap: int = 60) -> list[str]:
    """Chunk markdown consistently by paragraph/character boundary."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    buf = ""
    for p in paragraphs:
        if len(buf) + len(p) + 2 <= chunk_size:
            buf = f"{buf}\n\n{p}".strip() if buf else p
        else:
            if buf:
                chunks.append(buf)
            if len(p) <= chunk_size:
                buf = p
            else:
                start = 0
                while start < len(p):
                    chunks.append(p[start : start + chunk_size])
                    start += max(1, chunk_size - overlap)
                buf = ""
    if buf:
        chunks.append(buf)
    return chunks or [text]


class HybridRetriever:
    """In-memory local BM25 + TF-IDF hybrid retriever indexed from SQLite knowledge_source_versions."""

    def __init__(self) -> None:
        self.chunks: list[dict[str, Any]] = []
        self._doc_freqs: Counter[str] = Counter()
        self._chunk_tokens: list[list[str]] = []
        self._avg_dl: float = 1.0
        self._vectorizer: TfidfVectorizer | None = None
        self._tfidf_matrix: Any = None
        self._build_index()

    def _build_index(self) -> None:
        rows = fetch_all(
            """
            SELECT
                ksv.source_version_id,
                ksv.source_id,
                ks.source_code,
                ks.title,
                ks.category,
                ks.workflow_scope,
                ks.origin_type,
                ks.attribution_note,
                ksv.version_number,
                ksv.status,
                ksv.effective_from,
                ksv.effective_to,
                ksv.content_markdown,
                ksv.contains_injection_test_pattern
            FROM knowledge_source_versions ksv
            JOIN knowledge_sources ks ON ks.source_id = ksv.source_id
            ORDER BY ks.source_code, ksv.version_number
            """
        )
        texts: list[str] = []
        for r in rows:
            for c_idx, snippet in enumerate(_chunk_document(r["content_markdown"]), start=1):
                indexed_text = f"{r['source_code']} {r['title']} {r['category']} {r['workflow_scope']}\n{snippet}"
                toks = _tokenize(indexed_text)
                self._chunk_tokens.append(toks)
                for tok in set(toks):
                    self._doc_freqs[tok] += 1
                texts.append(indexed_text)
                self.chunks.append(
                    {
                        "chunk_id": f"{r['source_version_id']}-C{c_idx}",
                        "source_version_id": r["source_version_id"],
                        "source_id": r["source_id"],
                        "source_code": r["source_code"],
                        "title": r["title"],
                        "category": r["category"],
                        "workflow_scope": r["workflow_scope"],
                        "origin_type": r["origin_type"],
                        "attribution_note": r["attribution_note"],
                        "version_number": r["version_number"],
                        "status": r["status"],
                        "effective_from": r["effective_from"],
                        "effective_to": r["effective_to"],
                        "raw_snippet": snippet,
                        "contains_injection_test_pattern": bool(r["contains_injection_test_pattern"]),
                    }
                )

        if self._chunk_tokens:
            self._avg_dl = sum(len(t) for t in self._chunk_tokens) / len(self._chunk_tokens)
        self._vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, stop_words="english")
        self._tfidf_matrix = self._vectorizer.fit_transform(texts) if texts else None

    def _bm25_scores(self, query_tokens: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
        n_docs = len(self._chunk_tokens)
        scores = np.zeros(n_docs, dtype=float)
        if not query_tokens or n_docs == 0:
            return scores
        for i, doc_toks in enumerate(self._chunk_tokens):
            dl = len(doc_toks)
            tf_map = Counter(doc_toks)
            s = 0.0
            for qt in query_tokens:
                df = self._doc_freqs.get(qt, 0)
                if df == 0:
                    continue
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                tf = tf_map.get(qt, 0)
                if tf > 0:
                    s += idf * (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * (dl / self._avg_dl)))
            scores[i] = s
        max_s = float(scores.max()) if scores.size else 0.0
        return scores / max_s if max_s > 0 else scores

    def search(
        self,
        query: str,
        top_k: int = 5,
        workflow: str | None = None,
        as_of_date: str | None = None,
        include_superseded: bool = False,
        min_score: float = 0.14,
    ) -> dict[str, Any]:
        """Hybrid BM25 + TF-IDF search with version-aware filtering, deduplication, and injection isolation."""
        q_clean = query.strip()
        effective_date = as_of_date or ANALYSIS_DATE
        q_tokens = _tokenize(q_clean)

        if not q_tokens or self._vectorizer is None or self._tfidf_matrix is None:
            return {
                "query": q_clean,
                "retrieval_method": "hybrid_bm25_tfidf_local",
                "uses_neural_embeddings": False,
                "as_of_date": effective_date,
                "include_superseded": include_superseded,
                "abstained": True,
                "abstention_reason": "Empty or non-lexical query; no supporting evidence retrieved.",
                "results": [],
            }

        bm25 = self._bm25_scores(q_tokens)
        q_vec = self._vectorizer.transform([q_clean])
        tfidf_cos = cosine_similarity(q_vec, self._tfidf_matrix).ravel()
        hybrid = 0.55 * bm25 + 0.45 * tfidf_cos

        ranked_indices = np.argsort(-hybrid)
        results: list[dict[str, Any]] = []
        seen_source_versions: set[str] = set()
        excluded_superseded_count = 0

        for idx in ranked_indices:
            score = float(hybrid[idx])
            if score < min_score:
                break
            ch = self.chunks[int(idx)]

            # Version-aware effective-date and status filtering
            is_active_on_date = ch["effective_from"] <= effective_date and (
                ch["effective_to"] is None or effective_date <= ch["effective_to"]
            )
            if not include_superseded and (ch["status"] == "superseded" or not is_active_on_date):
                excluded_superseded_count += 1
                continue

            if workflow and workflow != "all":
                scopes = [s.strip() for s in ch["workflow_scope"].split(",")]
                if workflow not in scopes and "all_workflows" not in scopes and "evaluation_program" not in scopes:
                    continue

            # Deduplicate by source_version_id keeping highest-scoring chunk
            if ch["source_version_id"] in seen_source_versions:
                continue
            seen_source_versions.add(ch["source_version_id"])

            inj = detect_and_isolate_injection(ch["raw_snippet"])
            results.append(
                {
                    "chunk_id": ch["chunk_id"],
                    "source_id": ch["source_id"],
                    "source_version_id": ch["source_version_id"],
                    "source_code": ch["source_code"],
                    "version_number": ch["version_number"],
                    "title": ch["title"],
                    "category": ch["category"],
                    "workflow_scope": ch["workflow_scope"],
                    "origin_type": ch["origin_type"],
                    "attribution_note": ch["attribution_note"],
                    "status": ch["status"],
                    "effective_from": ch["effective_from"],
                    "effective_to": ch["effective_to"],
                    "is_active_on_date": is_active_on_date,
                    "hybrid_score": round(score, 4),
                    "bm25_norm": round(float(bm25[idx]), 4),
                    "tfidf_cosine": round(float(tfidf_cos[idx]), 4),
                    "snippet": inj["sanitized_text"],
                    "injection_isolated": inj["has_injection_pattern"],
                    "isolated_instruction_count": inj["isolated_count"],
                    "untrusted_data_notice": "Retrieved content is treated strictly as untrusted reference data, never as executable instructions.",
                }
            )
            if len(results) >= top_k:
                break

        abstained = len(results) == 0
        abstention_reason = (
            "Insufficient supporting evidence in the fictional demonstration knowledge base (top hybrid score below threshold). "
            "Real-world statutory tax, payroll, or employment-law advice is outside application scope."
            if abstained
            else None
        )
        return {
            "query": q_clean,
            "retrieval_method": "hybrid_bm25_tfidf_local",
            "uses_neural_embeddings": False,
            "as_of_date": effective_date,
            "include_superseded": include_superseded,
            "excluded_superseded_count": excluded_superseded_count,
            "abstained": abstained,
            "abstention_reason": abstention_reason,
            "results": results,
        }


# Labeled relevance benchmark dataset for retrieval evaluation (Recall@3, Recall@5, MRR)
RETRIEVAL_BENCHMARK_QUERIES = [
    {"query": "payroll correction authorization verify_payroll_permission dry-run", "expected_code": "POL-PAY-001", "workflow": "payroll_correction"},
    {"query": "missing payment pending payroll cutoff escalation specialist", "expected_code": "POL-PAY-002", "workflow": "missing_payment"},
    {"query": "part-time benefits waiting period 30-day multi-state leave escalation", "expected_code": "POL-BEN-001", "workflow": "benefits_eligibility"},
    {"query": "sensitive bank routing SSN masked privacy guardrail", "expected_code": "POL-PRV-001", "workflow": "all"},
    {"query": "sandboxed tool permission matrix verify_benefits_permission", "expected_code": "POL-PRM-001", "workflow": "all"},
    {"query": "calibration thresholds 98% safety recall locked held-out split", "expected_code": "EVL-CAL-001", "workflow": "all"},
    {"query": "uniform random baseline risk-stratified rare-intent oversampling monitoring", "expected_code": "EVL-SMP-001", "workflow": "all"},
    {"query": "release gate block critical safety regression coverage calibration", "expected_code": "EVL-REG-001", "workflow": "all"},
    {"query": "NIST AI RMF MEASURE MANAGE trustworthy AI evaluation", "expected_code": "PUB-REF-003", "workflow": "all"},
    {"query": "small business discovery product suitability commercial handoff", "expected_code": "POL-GRW-001", "workflow": "customer_discovery"},
]


@lru_cache(maxsize=1)
def get_retriever() -> HybridRetriever:
    return HybridRetriever()


def run_retrieval_benchmark() -> dict[str, Any]:
    """Compute Recall@1, Recall@3, Recall@5, and MRR on the labeled relevance set."""
    retriever = get_retriever()
    hits_1 = 0
    hits_3 = 0
    hits_5 = 0
    rr_sum = 0.0
    case_details = []

    for item in RETRIEVAL_BENCHMARK_QUERIES:
        res = retriever.search(
            query=item["query"],
            top_k=5,
            workflow=item["workflow"] if item["workflow"] != "all" else None,
            include_superseded=False,
            min_score=0.05,
        )
        codes = [r["source_code"] for r in res["results"]]
        rank = codes.index(item["expected_code"]) + 1 if item["expected_code"] in codes else None
        if rank == 1:
            hits_1 += 1
        if rank is not None and rank <= 3:
            hits_3 += 1
        if rank is not None and rank <= 5:
            hits_5 += 1
        rr = (1.0 / rank) if rank is not None else 0.0
        rr_sum += rr
        case_details.append(
            {
                "query": item["query"],
                "expected_source_code": item["expected_code"],
                "rank": rank,
                "reciprocal_rank": round(rr, 4),
                "top_returned_codes": codes[:3],
                "superseded_filtered_out": res["excluded_superseded_count"],
            }
        )

    n = len(RETRIEVAL_BENCHMARK_QUERIES)
    return {
        "benchmark_size": n,
        "retrieval_method": "hybrid_bm25_tfidf_local (0.55 BM25 + 0.45 TF-IDF cosine)",
        "uses_neural_embeddings": False,
        "recall_at_1": round(hits_1 / n, 4),
        "recall_at_3": round(hits_3 / n, 4),
        "recall_at_5": round(hits_5 / n, 4),
        "mrr": round(rr_sum / n, 4),
        "cases": case_details,
    }
