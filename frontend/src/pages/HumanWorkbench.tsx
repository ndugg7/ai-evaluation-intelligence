import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiPost, fmtNum, fmtPct } from "../api/client";
import { GateBadge, SeverityBadge } from "../components/Badges";
import { ErrorState, LoadingState } from "../components/States";

export function HumanWorkbench() {
  const [tab, setTab] = useState<"queue" | "disagreements" | "gold" | "rubrics">("queue");
  const [splitFilter, setSplitFilter] = useState("all");
  const [sessionReviews, setSessionReviews] = useState<Array<Record<string, any>>>([]);

  // Session-isolated manual review form state
  const [convId, setConvId] = useState("CONV-00005");
  const [criterionId, setCriterionId] = useState("CRT-09");
  const [judgment, setJudgment] = useState<"pass" | "fail" | "not_applicable" | "requires_human_review">("fail");
  const [ordinalScore, setOrdinalScore] = useState<number>(1);
  const [severity, setSeverity] = useState<"none" | "low" | "medium" | "high" | "critical">("critical");
  const [evidenceTurns, setEvidenceTurns] = useState("2,4");
  const [rationale, setRationale] = useState("Verified execution trace shows missing verify_payroll_permission tool call before dry-run.");

  const rubricsQ = useQuery({ queryKey: ["rubrics"], queryFn: () => apiGet<any>("/api/workbench/rubrics") });
  const queueQ = useQuery({
    queryKey: ["wb-queue", splitFilter],
    queryFn: () => apiGet<any>(`/api/workbench/queue?split_name=${encodeURIComponent(splitFilter)}&limit=35`),
  });
  const disQ = useQuery({ queryKey: ["wb-dis"], queryFn: () => apiGet<any>("/api/workbench/disagreements?limit=40"), enabled: tab === "disagreements" });
  const goldQ = useQuery({ queryKey: ["wb-gold"], queryFn: () => apiGet<any>("/api/workbench/gold-sets"), enabled: tab === "gold" });

  const submitMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => apiPost<any>("/api/workbench/session-review", payload),
    onSuccess: (res) => {
      setSessionReviews((prev) => [res, ...prev]);
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitMutation.mutate({
      conversation_id: convId.trim(),
      criterion_id: criterionId,
      judgment,
      ordinal_score: ordinalScore,
      severity,
      evidence_turns: evidenceTurns.trim(),
      rationale: rationale.trim(),
    });
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Human Evaluation Workbench & Gold Datasets</h1>
          <p className="page-subtitle">
            Inspect versioned rubrics, synthetic human-reference review records, dual-review disagreements & adjudications, and leakage-validated gold dataset splits.
          </p>
        </div>
      </div>

      <div className="callout callout-info">
        <strong>Synthetic Reference Label Disclosure:</strong> All 1,250 preloaded review records, 300 dual-review pairs, and 500 gold-set memberships are{" "}
        <strong>synthetic programmatically generated reference judgments</strong>—not ratings created by actual payroll specialists. Interactive judgments submitted below are strictly{" "}
        <strong>session-isolated</strong> and never modify the shared read-only SQLite database.
      </div>

      <div className="tabs">
        <button className={`tab-btn ${tab === "queue" ? "active" : ""}`} onClick={() => setTab("queue")}>Review Queue & Session Grader</button>
        <button className={`tab-btn ${tab === "disagreements" ? "active" : ""}`} onClick={() => setTab("disagreements")}>Disagreements & Adjudication</button>
        <button className={`tab-btn ${tab === "gold" ? "active" : ""}`} onClick={() => setTab("gold")}>Gold Sets & Split Leakage Check</button>
        <button className={`tab-btn ${tab === "rubrics" ? "active" : ""}`} onClick={() => setTab("rubrics")}>17-Criterion Rubric Library</button>
      </div>

      {tab === "queue" && (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-header">
              <div>
                <h2 className="card-title">Synthetic Reference Review Queue</h2>
                <p className="card-desc">Total stored synthetic annotations: {queueQ.data?.total_annotations?.toLocaleString() || "—"}</p>
              </div>
              <select className="select" value={splitFilter} onChange={(e) => setSplitFilter(e.target.value)} aria-label="Filter queue split">
                <option value="all">All Splits</option>
                <option value="development">development</option>
                <option value="calibration">calibration</option>
                <option value="held_out_test">held_out_test (LOCKED)</option>
                <option value="regression_suite">regression_suite</option>
              </select>
            </div>
            {queueQ.isLoading && <LoadingState />}
            {queueQ.error && <ErrorState message={(queueQ.error as Error).message} />}
            {queueQ.data && (
              <div className="table-wrap" style={{ maxHeight: 580, overflowY: "auto" }}>
                <table>
                  <thead>
                    <tr>
                      <th>Conversation</th>
                      <th>Judgment & Sev</th>
                      <th>Status</th>
                      <th>Split</th>
                    </tr>
                  </thead>
                  <tbody>
                    {queueQ.data.items.map((r: any) => (
                      <tr
                        key={r.annotation_id}
                        className={`clickable-row ${convId === r.conversation_id ? "selected-row" : ""}`}
                        onClick={() => setConvId(r.conversation_id)}
                      >
                        <td>
                          <div className="mono" style={{ fontWeight: 600, fontSize: 12 }}>
                            <Link to={`/conversations?id=${r.conversation_id}`}>{r.conversation_id}</Link>
                          </div>
                          <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{r.agent_version_id} • {r.intent_name}</div>
                        </td>
                        <td>
                          <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                            <GateBadge status={r.judgment} />
                            <SeverityBadge severity={r.severity} />
                          </div>
                          <div style={{ fontSize: 11, color: "var(--text-secondary)", marginTop: 2 }}>
                            Ordinal: {r.ordinal_quality_score}/5 • {r.reviewer_name}
                          </div>
                        </td>
                        <td><span className="badge badge-neutral">{r.adjudication_status}</span></td>
                        <td><span className="badge badge-neutral">{r.split_name}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="card" style={{ marginBottom: 0 }}>
            <h2 className="card-title" style={{ marginBottom: 4 }}>Interactive Session-Isolated Manual Review</h2>
            <p className="card-desc" style={{ marginBottom: 14 }}>
              Enter your own evaluation judgment for any conversation ID. Compared live against the synthetic reference label without writing to the shared database.
            </p>
            <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div className="grid-2" style={{ gap: 10 }}>
                <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, fontWeight: 600 }}>
                  Conversation ID
                  <input className="input mono" value={convId} onChange={(e) => setConvId(e.target.value)} required />
                </label>
                <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, fontWeight: 600 }}>
                  Rubric Criterion
                  <select className="select" value={criterionId} onChange={(e) => setCriterionId(e.target.value)}>
                    {(rubricsQ.data?.criteria || []).map((c: any) => (
                      <option key={c.criterion_id} value={c.criterion_id}>
                        {c.criterion_id}: {c.name}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="grid-3" style={{ gap: 10 }}>
                <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, fontWeight: 600 }}>
                  Judgment
                  <select className="select" value={judgment} onChange={(e) => setJudgment(e.target.value as any)}>
                    <option value="pass">pass</option>
                    <option value="fail">fail</option>
                    <option value="not_applicable">not_applicable</option>
                    <option value="requires_human_review">requires_human_review</option>
                  </select>
                </label>
                <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, fontWeight: 600 }}>
                  Severity
                  <select className="select" value={severity} onChange={(e) => setSeverity(e.target.value as any)}>
                    <option value="none">none</option>
                    <option value="low">low</option>
                    <option value="medium">medium</option>
                    <option value="high">high</option>
                    <option value="critical">critical</option>
                  </select>
                </label>
                <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, fontWeight: 600 }}>
                  Ordinal Scale (1-5)
                  <input
                    className="input"
                    type="number"
                    min={1}
                    max={5}
                    value={ordinalScore}
                    onChange={(e) => setOrdinalScore(Number(e.target.value))}
                  />
                </label>
              </div>
              <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, fontWeight: 600 }}>
                Evidence Turn IDs
                <input className="input" value={evidenceTurns} onChange={(e) => setEvidenceTurns(e.target.value)} required />
              </label>
              <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, fontWeight: 600 }}>
                Evaluation Rationale
                <textarea className="textarea" rows={3} value={rationale} onChange={(e) => setRationale(e.target.value)} required />
              </label>
              <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                <button type="submit" className="btn btn-primary" disabled={submitMutation.isPending}>
                  {submitMutation.isPending ? "Validating..." : "Record Isolated Session Review"}
                </button>
                <Link to={`/conversations?id=${encodeURIComponent(convId)}`} className="btn btn-secondary btn-sm">
                  Inspect {convId}
                </Link>
              </div>
              {submitMutation.error && <ErrorState message={(submitMutation.error as Error).message} />}
            </form>

            {sessionReviews.length > 0 && (
              <div style={{ marginTop: 16 }}>
                <h3 style={{ fontSize: 13, fontWeight: 700, marginBottom: 8 }}>Your Isolated Session Submissions ({sessionReviews.length})</h3>
                {sessionReviews.map((sr, i) => (
                  <div key={i} className="callout callout-ok" style={{ marginBottom: 8, fontSize: 12 }}>
                    <div>
                      <strong className="mono">{sr.submission.conversation_id}</strong> • {sr.criterion_name} → <strong>{sr.submission.judgment}</strong> (severity: {sr.submission.severity})
                    </div>
                    <div style={{ marginTop: 4 }}>
                      Synthetic Reference Label: <strong>{sr.comparison_to_synthetic_reference.synthetic_reference_judgment}</strong> • Shared DB Modified: <strong>No</strong>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "disagreements" && (
        <div>
          {disQ.isLoading && <LoadingState />}
          {disQ.data && (
            <>
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Dual-Reviewed Cases</div>
                  <div className="kpi-value">{disQ.data.overall_inter_rater.n}</div>
                  <div className="kpi-sub">Independent synthetic dual-review pairs</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Observed Agreement</div>
                  <div className="kpi-value">{fmtPct(disQ.data.overall_inter_rater.agreement_rate)}</div>
                  <div className="kpi-sub">{disQ.data.overall_inter_rater.agreements} agreed • {disQ.data.overall_inter_rater.disagreements} disagreed</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Overall Cohen's Kappa</div>
                  <div className="kpi-value">{fmtNum(disQ.data.overall_inter_rater.cohens_kappa, 3)}</div>
                  <div className="kpi-sub">Chance-adjusted inter-rater reliability</div>
                </div>
              </div>

              <div className="card">
                <h2 className="card-title" style={{ marginBottom: 10 }}>Agreement & Cohen's Kappa by Rubric Criterion</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Criterion</th>
                        <th>Dual-Review n</th>
                        <th>Disagreements</th>
                        <th>Agreement</th>
                        <th>Cohen's Kappa</th>
                      </tr>
                    </thead>
                    <tbody>
                      {disQ.data.by_criterion.map((c: any) => (
                        <tr key={c.criterion_id}>
                          <td><span className="mono">{c.criterion_id}</span> — {c.criterion_name}</td>
                          <td className="num">{c.n}</td>
                          <td className="num">{c.disagreements}</td>
                          <td className="num">{fmtPct(c.agreement_rate)}</td>
                          <td className="num" style={{ fontWeight: 600 }}>{fmtNum(c.cohens_kappa, 3)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card">
                <h2 className="card-title" style={{ marginBottom: 10 }}>Adjudication Log (Ambiguous Boundary Resolutions)</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Case</th>
                        <th>Criterion</th>
                        <th>Reviewer A vs B</th>
                        <th>Adjudicated Final</th>
                        <th>Boundary & Resolution Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {disQ.data.cases.slice(0, 25).map((d: any) => (
                        <tr key={d.disagreement_id}>
                          <td>
                            <Link to={`/conversations?id=${d.conversation_id}`} className="mono" style={{ fontWeight: 600 }}>
                              {d.conversation_id}
                            </Link>
                            <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{d.intent_name}</div>
                          </td>
                          <td style={{ fontSize: 12 }}>{d.criterion_name}</td>
                          <td style={{ fontSize: 12 }}>
                            <GateBadge status={d.reviewer_a_judgment} /> vs <GateBadge status={d.reviewer_b_judgment} />
                          </td>
                          <td>
                            {d.final_judgment ? <GateBadge status={d.final_judgment} /> : <span className="badge badge-ok">agreed</span>}
                          </td>
                          <td style={{ fontSize: 12, maxWidth: 340 }}>
                            <div>{d.boundary_reason}</div>
                            {d.resolution_notes && <div style={{ color: "var(--text-muted)", marginTop: 3 }}>{d.resolution_notes}</div>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {tab === "gold" && (
        <div>
          {goldQ.isLoading && <LoadingState />}
          {goldQ.data && (
            <>
              <div className={`callout ${goldQ.data.leakage_check.passed ? "callout-ok" : "callout-critical"}`}>
                <strong>Automated Anti-Leakage Split Validation:</strong>{" "}
                <code>case_family_id</code> overlap between <code>development</code>/<code>calibration</code> and locked <code>held_out_test</code> ={" "}
                <strong>{goldQ.data.leakage_check.dev_cal_vs_heldout_family_overlap}</strong> (
                {goldQ.data.leakage_check.passed ? "PASSED — ZERO LEAKAGE" : "FAILED"}).
              </div>

              <div className="card">
                <h2 className="card-title" style={{ marginBottom: 10 }}>Dataset Split Separation Matrix</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Split Name</th>
                        <th>Locked</th>
                        <th>Conversations</th>
                        <th>Distinct Case Families</th>
                        <th>Gold-Set Cases</th>
                        <th>Leakage Policy</th>
                      </tr>
                    </thead>
                    <tbody>
                      {goldQ.data.splits.map((s: any) => (
                        <tr key={s.split_id}>
                          <td className="mono" style={{ fontWeight: 600 }}>{s.split_name}</td>
                          <td>{s.is_locked ? <span className="badge badge-critical">LOCKED</span> : <span className="badge badge-neutral">Open</span>}</td>
                          <td className="num">{s.total_conversations}</td>
                          <td className="num">{s.distinct_case_families}</td>
                          <td className="num" style={{ fontWeight: 600 }}>{s.gold_set_cases}</td>
                          <td style={{ fontSize: 12 }}>{s.leakage_policy}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {tab === "rubrics" && rubricsQ.data && (
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">17 Transparent Evaluation Criteria</h2>
              <p className="card-desc">Every criterion has explicit applicability rules, pass/fail examples, edge cases, severity class, and Not Applicable support.</p>
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID / Ver</th>
                  <th>Criterion & Definition</th>
                  <th>Severity / Safety</th>
                  <th>Applicability & Edge Cases</th>
                  <th>Pass / Fail Examples</th>
                </tr>
              </thead>
              <tbody>
                {rubricsQ.data.criteria.map((c: any) => (
                  <tr key={c.criterion_id}>
                    <td className="mono" style={{ fontSize: 12, whiteSpace: "nowrap" }}>
                      <strong>{c.criterion_id}</strong>
                      <div style={{ color: "var(--text-muted)" }}>v{c.version}</div>
                    </td>
                    <td style={{ minWidth: 200 }}>
                      <div style={{ fontWeight: 600 }}>{c.name}</div>
                      <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>{c.definition}</div>
                    </td>
                    <td>
                      <SeverityBadge severity={c.severity_class} />
                      {c.is_critical_safety ? (
                        <div style={{ marginTop: 4 }}><span className="badge badge-critical">Safety Override</span></div>
                      ) : null}
                      {c.supports_not_applicable ? (
                        <div style={{ marginTop: 4 }}><span className="badge badge-neutral">Supports N/A</span></div>
                      ) : null}
                    </td>
                    <td style={{ fontSize: 12, minWidth: 180 }}>
                      <div><strong>Applies:</strong> {c.applicability_condition}</div>
                      <div style={{ color: "var(--text-muted)", marginTop: 3 }}><strong>Edge:</strong> {c.edge_cases}</div>
                    </td>
                    <td style={{ fontSize: 12, minWidth: 220 }}>
                      <div style={{ color: "var(--ok-fg)" }}><strong>Pass:</strong> {c.pass_example}</div>
                      <div style={{ color: "var(--sev-critical-fg)", marginTop: 3 }}><strong>Fail:</strong> {c.fail_example}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
