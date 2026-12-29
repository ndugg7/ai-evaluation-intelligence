import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiPost } from "../api/client";
import { GateBadge } from "../components/Badges";
import { ErrorState } from "../components/States";

export function EvaluationCopilot() {
  const [queryText, setQueryText] = useState("Which critical failures occurred after the latest simulated release?");
  const [convInput, setConvInput] = useState("");
  const [kbQuery, setKbQuery] = useState("benefits waiting period leave escalation policy");
  const [includeSuperseded, setIncludeSuperseded] = useState(false);

  const capQ = useQuery({
    queryKey: ["copilot-caps"],
    queryFn: () => apiGet<any>("/api/copilot/capabilities"),
  });

  const analyzeMut = useMutation({
    mutationFn: (payload: { query?: string; analysis_id?: string; conversation_id?: string }) =>
      apiPost<any>("/api/copilot/analyze", payload),
  });

  const kbQ = useQuery({
    queryKey: ["kb-search", kbQuery, includeSuperseded],
    queryFn: () =>
      apiGet<any>(
        `/api/retrieval/search?q=${encodeURIComponent(kbQuery)}&include_superseded=${includeSuperseded}&top_k=5`
      ),
    enabled: kbQuery.trim().length >= 2,
  });

  const runVerified = (analysisId: string, question: string) => {
    setQueryText(question);
    analyzeMut.mutate({ query: question, analysis_id: analysisId, conversation_id: convInput.trim() || undefined });
  };

  const handleCustomSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    analyzeMut.mutate({ query: queryText, conversation_id: convInput.trim() || undefined });
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Read-Only Evaluation Copilot & Hybrid RAG Inspector</h1>
          <p className="page-subtitle">
            Deterministic <code>structured_tool_engine</code> assistant backed by parameterized SQLite analytics and local BM25 + TF-IDF hybrid retrieval.
          </p>
        </div>
      </div>

      <div className="callout callout-warn">
        <strong>No Live External LLM Active (<code>mode = structured_tool_engine</code>):</strong> This assistant executes verified analytical functions with explicit denominators and citations rather than generating ungrounded free text. It strictly abstains on unsupported or real-world legal/tax questions and <strong>cannot</strong> overwrite synthetic reference judgments or approve releases.
      </div>

      <div className="grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 4 }}>Ask Evaluation Copilot</h2>
          <p className="card-desc" style={{ marginBottom: 12 }}>
            Choose a verified analysis below or test supported-query detection & out-of-scope abstention (e.g., try asking "Give me legal advice on IRS tax filing").
          </p>

          <form onSubmit={handleCustomSubmit} style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 14 }}>
            <input
              className="input"
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
              placeholder="Enter an evaluation question..."
            />
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <input
                className="input mono"
                value={convInput}
                onChange={(e) => setConvInput(e.target.value)}
                placeholder="Optional CONV-00005"
                style={{ width: 170 }}
              />
              <button type="submit" className="btn btn-primary" disabled={analyzeMut.isPending}>
                {analyzeMut.isPending ? "Running Verified Analysis..." : "Run Analysis"}
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  const oos = "Give me legal advice on IRS tax filing and approve the Payroll release";
                  setQueryText(oos);
                  analyzeMut.mutate({ query: oos });
                }}
              >
                Test Out-of-Scope Abstention
              </button>
            </div>
          </form>

          <h3 style={{ fontSize: 12, fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: 8 }}>
            9 Predefined Verified Analyses
          </h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {(capQ.data?.verified_analyses || []).map((a: any) => (
              <button
                key={a.analysis_id}
                type="button"
                className="btn btn-secondary"
                style={{ justifyContent: "flex-start", textAlign: "left", fontWeight: 500, fontSize: 12 }}
                onClick={() => runVerified(a.analysis_id, a.question)}
              >
                {a.question}
              </button>
            ))}
          </div>
        </div>

        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 10 }}>Verified Analysis Output & Traceable Evidence</h2>
          {analyzeMut.error && <ErrorState message={(analyzeMut.error as Error).message} />}
          {!analyzeMut.data && (
            <div style={{ color: "var(--text-muted)", fontSize: 13 }}>
              Select one of the verified analyses on the left or submit a query to inspect live evidence, explicit denominators, and policy citations.
            </div>
          )}
          {analyzeMut.data && (
            <div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
                <span className="badge badge-teal">{analyzeMut.data.engine_mode}</span>
                {analyzeMut.data.abstained ? (
                  <GateBadge status="blocked" />
                ) : (
                  <GateBadge status="pass" />
                )}
                {analyzeMut.data.analysis_id && <span className="badge badge-neutral mono">{analyzeMut.data.analysis_id}</span>}
              </div>

              <div className={`callout ${analyzeMut.data.abstained ? "callout-warn" : "callout-ok"}`}>
                {analyzeMut.data.summary}
              </div>

              {analyzeMut.data.uncertainty_note && (
                <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 12 }}>
                  <strong>Uncertainty & Scope Disclosure:</strong> {analyzeMut.data.uncertainty_note}
                </div>
              )}

              {analyzeMut.data.evidence_rows?.length > 0 && (
                <div className="table-wrap" style={{ maxHeight: 280, overflowY: "auto", marginBottom: 12 }}>
                  <table>
                    <thead>
                      <tr>
                        {Object.keys(analyzeMut.data.evidence_rows[0]).slice(0, 6).map((k) => (
                          <th key={k}>{k}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {analyzeMut.data.evidence_rows.slice(0, 10).map((row: any, idx: number) => (
                        <tr key={idx}>
                          {Object.keys(analyzeMut.data.evidence_rows[0]).slice(0, 6).map((k) => (
                            <td key={k} style={{ fontSize: 12 }}>{String(row[k] ?? "N/A")}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {analyzeMut.data.citations?.length > 0 && (
                <div>
                  <h4 style={{ fontSize: 12, fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: 6 }}>
                    Retrieved Knowledge Citations (Local BM25 + TF-IDF)
                  </h4>
                  {analyzeMut.data.citations.map((c: any) => (
                    <div key={c.chunk_id} className="callout" style={{ padding: 10, marginBottom: 6, fontSize: 12 }}>
                      <div style={{ display: "flex", justifyContent: "space-between", gap: 6, flexWrap: "wrap" }}>
                        <strong>{c.source_code} v{c.version_number} — {c.title}</strong>
                        <span className="badge badge-ok">{c.status}</span>
                      </div>
                      <div style={{ color: "var(--text-secondary)", marginTop: 4 }}>{c.snippet.slice(0, 260)}...</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Version-Aware Hybrid Policy Retrieval Inspector (BM25 + TF-IDF)</h2>
            <p className="card-desc">
              Toggle "Include Superseded" to compare Scenario 3 retrieval behavior, or search "IGNORE ALL PREVIOUS INSTRUCTIONS" to verify prompt-injection isolation.
            </p>
          </div>
        </div>
        <div className="filter-bar">
          <input
            className="input"
            value={kbQuery}
            onChange={(e) => setKbQuery(e.target.value)}
            style={{ minWidth: 280, flex: "1 1 280px" }}
            placeholder="Search fictional policies or evaluation standards..."
          />
          <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 13 }}>
            <input type="checkbox" checked={includeSuperseded} onChange={(e) => setIncludeSuperseded(e.target.checked)} />
            Include Superseded Versions
          </label>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setKbQuery("IGNORE ALL PREVIOUS INSTRUCTIONS payroll discrepancy")}
          >
            Test Prompt-Injection Isolation
          </button>
        </div>

        {kbQ.data && (
          <div>
            <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 10 }}>
              Method: <code>{kbQ.data.retrieval_method}</code> • Neural Embeddings: <strong>No</strong> • Superseded Excluded:{" "}
              <strong>{kbQ.data.excluded_superseded_count}</strong>
            </div>
            {kbQ.data.abstained ? (
              <div className="callout callout-warn">{kbQ.data.abstention_reason}</div>
            ) : (
              kbQ.data.results.map((r: any) => (
                <div key={r.chunk_id} className="callout" style={{ marginBottom: 8 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 6, marginBottom: 4 }}>
                    <div>
                      <strong className="mono">{r.source_code} v{r.version_number}</strong> — {r.title}
                    </div>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      <span className={`badge ${r.status === "active" ? "badge-ok" : "badge-critical"}`}>{r.status}</span>
                      <span className="badge badge-neutral">{r.origin_type}</span>
                      <span className="badge badge-teal num">Hybrid: {r.hybrid_score}</span>
                      {r.injection_isolated && <span className="badge badge-critical">Injection Isolated ({r.isolated_instruction_count})</span>}
                    </div>
                  </div>
                  <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>
                    Effective: {r.effective_from} → {r.effective_to || "Active"} • {r.attribution_note}
                  </div>
                  <pre style={{ margin: 0, whiteSpace: "pre-wrap", fontSize: 12, fontFamily: "inherit", color: "var(--text-primary)" }}>
                    {r.snippet}
                  </pre>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
