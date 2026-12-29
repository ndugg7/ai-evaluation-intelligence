import React from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet, fmtNum, fmtPct } from "../api/client";
import { ErrorState, LoadingState } from "../components/States";

export function MethodologyEvidence() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["methodology"],
    queryFn: () => apiGet<any>("/api/methodology"),
  });

  if (isLoading) return <LoadingState label="Loading methodology, table counts, and retrieval benchmark..." />;
  if (error || !data) return <ErrorState message={(error as Error)?.message || "Failed to load methodology"} />;

  const rb = data.retrieval_benchmark;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Methodology, Data Dictionary & Evidence Registry</h1>
          <p className="page-subtitle">
            Complete transparency into synthetic dataset generation (seed {data.seed}), metric formulas, hybrid retrieval benchmark, public vs fictional source separation, and documented limitations.
          </p>
        </div>
      </div>

      <div className="card">
        <h2 className="card-title" style={{ marginBottom: 8 }}>Known Technical & Methodological Limitations</h2>
        <ul style={{ margin: 0, paddingLeft: 20, color: "var(--text-secondary)", fontSize: 13, lineHeight: 1.7 }}>
          {data.limitations.map((lim: string, i: number) => (
            <li key={i}>{lim}</li>
          ))}
        </ul>
      </div>

      <div className="grid-2">
        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 8 }}>Core Metric Formulas & Positive Class Standard</h2>
          <div style={{ fontSize: 13, color: "var(--text-secondary)", lineHeight: 1.7 }}>
            <p style={{ marginTop: 0 }}>
              <strong>Positive Class:</strong> Consistently defined as a <em>detected failure</em> (<code>fail</code>). Undefined denominators return <code>Not Applicable</code>, never <code>0.0</code>.
            </p>
            <ul style={{ paddingLeft: 18 }}>
              <li><code>Precision = TP / (TP + FP)</code></li>
              <li><code>Recall (Failure Detection) = TP / (TP + FN)</code></li>
              <li><code>Critical Failure Recall = Critical_TP / (Critical_TP + Critical_FN)</code></li>
              <li><code>F1 = 2 × Precision × Recall / (Precision + Recall)</code></li>
              <li><code>Agreement = (TP + TN) / (TP + FP + TN + FN)</code></li>
              <li><code>Cohen's Kappa = (P_o - P_e) / (1 - P_e)</code></li>
              <li><code>Confidence Intervals = 95% Wilson Score Interval (computed only for n ≥ 10)</code></li>
              <li><code>Priority Score = 35% Compliance + 30% Impact + 15% Log(Freq) + 10% Log(Orgs) + 10% Repro - Effort Adj</code></li>
            </ul>
          </div>
        </div>

        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 8 }}>Local Hybrid Retrieval Benchmark (BM25 + TF-IDF)</h2>
          <p className="card-desc" style={{ marginBottom: 12 }}>
            Method: <code>{rb.retrieval_method}</code> • Neural Semantic Embeddings: <strong>No</strong> (n={rb.benchmark_size} labeled queries)
          </p>
          <div className="kpi-grid" style={{ gridTemplateColumns: "repeat(2, 1fr)", marginBottom: 12 }}>
            <div className="kpi-card">
              <div className="kpi-label">Recall@1 / Recall@3</div>
              <div className="kpi-value" style={{ fontSize: 19 }}>{fmtPct(rb.recall_at_1)} / {fmtPct(rb.recall_at_3)}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Recall@5 / MRR</div>
              <div className="kpi-value" style={{ fontSize: 19 }}>{fmtPct(rb.recall_at_5)} / {fmtNum(rb.mrr, 3)}</div>
            </div>
          </div>
          <div className="table-wrap" style={{ maxHeight: 200, overflowY: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Expected Source</th>
                  <th>Rank</th>
                  <th>Top Returned</th>
                </tr>
              </thead>
              <tbody>
                {rb.cases.map((c: any, idx: number) => (
                  <tr key={idx}>
                    <td className="mono" style={{ fontSize: 12 }}>{c.expected_source_code}</td>
                    <td className="num">{c.rank ?? "Miss"}</td>
                    <td className="mono" style={{ fontSize: 11 }}>{c.top_returned_codes.join(", ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 8 }}>Relational SQLite Dataset Counts (29 Tables)</h2>
          <p className="card-desc" style={{ marginBottom: 10 }}>Window: {data.window} • Fixed Seed: {data.seed}</p>
          <div className="table-wrap" style={{ maxHeight: 380, overflowY: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Table Name</th>
                  <th>Row Count</th>
                </tr>
              </thead>
              <tbody>
                {data.table_counts.map((t: any) => (
                  <tr key={t.table}>
                    <td className="mono" style={{ fontSize: 12 }}>{t.table}</td>
                    <td className="num" style={{ fontWeight: 600 }}>{t.row_count.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 8 }}>Source Registry (Public Context vs Fictional Demo Rules)</h2>
          <p className="card-desc" style={{ marginBottom: 10 }}>Public reference context is explicitly separated from fictional demonstration rules.</p>
          <div className="table-wrap" style={{ maxHeight: 380, overflowY: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Origin</th>
                  <th>Title & Attribution</th>
                </tr>
              </thead>
              <tbody>
                {data.sources.map((s: any) => (
                  <tr key={s.source_code}>
                    <td className="mono" style={{ fontSize: 12, whiteSpace: "nowrap" }}>{s.source_code}</td>
                    <td>
                      <span className={`badge ${s.origin_type === "public_reference_context" ? "badge-teal" : "badge-neutral"}`}>
                        {s.origin_type === "public_reference_context" ? "Public Ref" : "Fictional Demo"}
                      </span>
                    </td>
                    <td style={{ fontSize: 12 }}>
                      <div style={{ fontWeight: 600 }}>{s.title}</div>
                      <div style={{ color: "var(--text-muted)" }}>{s.attribution_note}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
