import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { apiGet, fmtNum, fmtPct } from "../api/client";
import { GateBadge } from "../components/Badges";
import { ConfusionMatrix } from "../components/ConfusionMatrix";
import { ErrorState, LoadingState } from "../components/States";

export function ScorerCalibration() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [splitName, setSplitName] = useState<"calibration" | "held_out_test">("calibration");
  const [selectedId, setSelectedId] = useState<string>(searchParams.get("scorer") || "SV-04-1.0");
  const [bucketFilter, setBucketFilter] = useState<string>("all");

  const listQ = useQuery({
    queryKey: ["calibration-list", splitName],
    queryFn: () => apiGet<any>(`/api/calibration/scorers?split_name=${splitName}`),
  });

  const detailQ = useQuery({
    queryKey: ["calibration-detail", selectedId, splitName, bucketFilter],
    queryFn: () =>
      apiGet<any>(
        `/api/calibration/scorers/${encodeURIComponent(selectedId)}?split_name=${splitName}&bucket=${bucketFilter}&limit=30`
      ),
    enabled: Boolean(selectedId),
  });

  useEffect(() => {
    const param = searchParams.get("scorer");
    if (param && param !== selectedId) setSelectedId(param);
  }, [searchParams]);

  const chooseScorer = (svId: string) => {
    setSelectedId(svId);
    setBucketFilter("all");
    setSearchParams({ scorer: svId });
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Automated Scorer Calibration</h1>
          <p className="page-subtitle">
            Compare executable deterministic scorers against synthetic adjudicated reference labels across Calibration and Locked Held-Out splits. Positive class = <strong>detected failure</strong>.
          </p>
        </div>
        <div className="filter-bar" style={{ marginBottom: 0 }}>
          <button
            className={`btn btn-sm ${splitName === "calibration" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setSplitName("calibration")}
          >
            Calibration Split
          </button>
          <button
            className={`btn btn-sm ${splitName === "held_out_test" ? "btn-navy" : "btn-secondary"}`}
            onClick={() => setSplitName("held_out_test")}
          >
            Locked Held-Out Test (Read-Only)
          </button>
        </div>
      </div>

      {listQ.data && (
        <div className={`callout ${splitName === "held_out_test" ? "callout-warn" : "callout-info"}`}>
          <div><strong>{listQ.data.split_warning}</strong></div>
          <div style={{ marginTop: 4, fontSize: 12 }}>
            {listQ.data.threshold_disclosure} — <em>{listQ.data.scorer_vs_agent_note}</em>
          </div>
        </div>
      )}

      {listQ.isLoading && <LoadingState label="Computing live confusion matrices and calibration metrics..." />}
      {listQ.error && <ErrorState message={(listQ.error as Error).message} />}

      {listQ.data && (
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Scorer Inventory ({listQ.data.items.length} Versions)</h2>
              <p className="card-desc">
                Scenario 2 highlight: compare <code>SV-04-1.0</code> (high headline agreement, failed safety recall) against calibrated <code>SV-04-2.0</code>.
              </p>
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              <button className="btn btn-secondary btn-sm" onClick={() => chooseScorer("SV-04-1.0")}>Inspect SV-04-1.0 (Failed)</button>
              <button className="btn btn-primary btn-sm" onClick={() => chooseScorer("SV-04-2.0")}>Inspect SV-04-2.0 (Calibrated)</button>
            </div>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Scorer Version</th>
                  <th>Criterion</th>
                  <th>n (App)</th>
                  <th>Agreement</th>
                  <th>Precision</th>
                  <th>Recall / Crit Recall</th>
                  <th>F1 / Kappa</th>
                  <th>FN</th>
                  <th>Calibration Gate</th>
                </tr>
              </thead>
              <tbody>
                {listQ.data.items.map((item: any) => {
                  const sv = item.scorer_version;
                  const ev = item.evaluation;
                  const gate = item.calibration_gate;
                  return (
                    <tr
                      key={sv.scorer_version_id}
                      className={`clickable-row ${selectedId === sv.scorer_version_id ? "selected-row" : ""}`}
                      onClick={() => chooseScorer(sv.scorer_version_id)}
                    >
                      <td>
                        <div className="mono" style={{ fontWeight: 600, fontSize: 12 }}>{sv.scorer_version_id}</div>
                        <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>{sv.scorer_name}</div>
                      </td>
                      <td style={{ fontSize: 12 }}>
                        {sv.criterion_id} {sv.is_critical_safety ? <span className="badge badge-critical" style={{ marginLeft: 4 }}>Safety</span> : null}
                      </td>
                      <td className="num">{ev ? ev.counts.applicable_n : "N/A"}</td>
                      <td className="num">{ev ? fmtPct(ev.metrics.agreement_rate) : "Not Executed"}</td>
                      <td className="num">{ev ? fmtPct(ev.metrics.precision) : "—"}</td>
                      <td className="num" style={{ fontWeight: 600 }}>
                        {ev
                          ? sv.is_critical_safety
                            ? fmtPct(ev.metrics.critical_failure_recall)
                            : fmtPct(ev.metrics.recall)
                          : "—"}
                      </td>
                      <td className="num">
                        {ev ? `${fmtNum(ev.metrics.f1_score, 2)} / ${fmtNum(ev.metrics.cohens_kappa, 2)}` : "—"}
                      </td>
                      <td className="num" style={{ color: ev && ev.counts.fn > 0 ? "var(--sev-critical-fg)" : "inherit", fontWeight: 600 }}>
                        {ev ? ev.counts.fn : "—"}
                      </td>
                      <td>
                        {gate ? <GateBadge status={gate.status} /> : <span className="badge badge-neutral">Template Only</span>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {detailQ.data && (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <div className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title mono">{detailQ.data.scorer_version.scorer_version_id} — {detailQ.data.scorer_version.scorer_name}</h2>
                <p className="card-desc">{detailQ.data.scorer_version.change_notes}</p>
              </div>
              {detailQ.data.calibration_gate && <GateBadge status={detailQ.data.calibration_gate.status} />}
            </div>

            {!detailQ.data.executed ? (
              <div>
                <div className="callout callout-warn">
                  <strong>NOT EXECUTED IN DEFAULT MODE:</strong> This entry is an illustrative LLM-as-judge prompt template for nuanced criteria. No external LLM API is called.
                </div>
                <pre style={{ background: "#0f172a", color: "#e2e8f0", padding: 14, borderRadius: 6, fontSize: 12, overflowX: "auto", whiteSpace: "pre-wrap" }}>
                  {detailQ.data.scorer_version.prompt_template}
                </pre>
              </div>
            ) : (
              <>
                <ConfusionMatrix
                  tp={detailQ.data.evaluation.counts.tp}
                  fp={detailQ.data.evaluation.counts.fp}
                  tn={detailQ.data.evaluation.counts.tn}
                  fn={detailQ.data.evaluation.counts.fn}
                  onSelectBucket={(b) => setBucketFilter(b)}
                />

                <div style={{ marginTop: 16 }}>
                  <h3 style={{ fontSize: 13, fontWeight: 700, marginBottom: 8 }}>Proposed Calibration Threshold Checks ({splitName})</h3>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Check</th>
                          <th>Target</th>
                          <th>Observed</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detailQ.data.calibration_gate.checks.map((ch: any) => (
                          <tr key={ch.check}>
                            <td className="mono" style={{ fontSize: 12 }}>{ch.check}</td>
                            <td className="num">{ch.target <= 1 ? fmtPct(ch.target) : ch.target}</td>
                            <td className="num" style={{ fontWeight: 600 }}>
                              {ch.observed === null ? "Not Applicable" : ch.target <= 1 ? fmtPct(ch.observed) : ch.observed}
                            </td>
                            <td><GateBadge status={ch.passed ? "pass" : "fail"} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                {detailQ.data.held_out_comparison && (
                  <div className="callout callout-info" style={{ marginTop: 14, marginBottom: 0, fontSize: 12 }}>
                    <strong>Locked Held-Out Read-Only Verification:</strong>{" "}
                    Agreement = <strong>{fmtPct(detailQ.data.held_out_comparison.evaluation.metrics.agreement_rate)}</strong> •{" "}
                    Recall = <strong>{fmtPct(detailQ.data.held_out_comparison.evaluation.metrics.recall)}</strong> •{" "}
                    Precision = <strong>{fmtPct(detailQ.data.held_out_comparison.evaluation.metrics.precision)}</strong> •{" "}
                    FN = <strong>{detailQ.data.held_out_comparison.evaluation.counts.fn}</strong> (n={detailQ.data.held_out_comparison.evaluation.counts.applicable_n}).
                  </div>
                )}
              </>
            )}
          </div>

          {detailQ.data.executed && (
            <div className="card">
              <div className="card-header">
                <div>
                  <h2 className="card-title">Case-Level Error Inspection ({bucketFilter.toUpperCase()})</h2>
                  <p className="card-desc">Inspect False Negatives (missed failures) and False Positives directly against trace evidence.</p>
                </div>
                <div style={{ display: "flex", gap: 4 }}>
                  {["all", "FN", "FP", "TP", "TN"].map((b) => (
                    <button
                      key={b}
                      className={`btn btn-sm ${bucketFilter === b ? "btn-primary" : "btn-secondary"}`}
                      onClick={() => setBucketFilter(b)}
                    >
                      {b}
                    </button>
                  ))}
                </div>
              </div>

              <div className="table-wrap" style={{ maxHeight: 500, overflowY: "auto" }}>
                <table>
                  <thead>
                    <tr>
                      <th>Conversation</th>
                      <th>Bucket</th>
                      <th>Pred / Ref</th>
                      <th>Scorer Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detailQ.data.cases.map((c: any) => (
                      <tr key={c.result_id}>
                        <td>
                          <Link to={`/conversations?id=${c.conversation_id}`} className="mono" style={{ fontWeight: 600, fontSize: 12 }}>
                            {c.conversation_id}
                          </Link>
                          <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{c.agent_version_id} • {c.intent_name}</div>
                        </td>
                        <td>
                          <span className={`badge ${c.confusion_bucket === "FN" ? "badge-critical" : c.confusion_bucket === "FP" ? "badge-warn" : c.confusion_bucket === "TP" ? "badge-ok" : "badge-neutral"}`}>
                            {c.confusion_bucket}
                          </span>
                        </td>
                        <td className="mono" style={{ fontSize: 12 }}>{c.predicted_label} / {c.reference_label}</td>
                        <td style={{ fontSize: 12 }}>{c.evidence_summary}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
