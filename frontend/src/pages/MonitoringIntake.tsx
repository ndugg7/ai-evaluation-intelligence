import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiGet } from "../api/client";
import { GateBadge } from "../components/Badges";
import { ErrorState, LoadingState } from "../components/States";

export function MonitoringIntake() {
  const [agentId, setAgentId] = useState("all");
  const [tab, setTab] = useState<"monitoring" | "intake" | "handoff">("monitoring");

  const monQ = useQuery({
    queryKey: ["monitoring", agentId],
    queryFn: () => apiGet<any>(`/api/monitoring/trends?agent_id=${encodeURIComponent(agentId)}`),
  });
  const intakeQ = useQuery({
    queryKey: ["intake"],
    queryFn: () => apiGet<any>("/api/monitoring/intake"),
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Continuous Monitoring, Sampling & Evaluation Intake</h1>
          <p className="page-subtitle">
            26-week monitoring trends separating unbiased uniform random holdouts from risk-targeted sampling, paired with evaluator capacity planning and steady-state handoff governance.
          </p>
        </div>
        {tab === "monitoring" && (
          <select className="select" value={agentId} onChange={(e) => setAgentId(e.target.value)} aria-label="Monitoring agent filter">
            <option value="all">All Simulated Agents</option>
            <option value="AGT-PAY">Payroll Support Assistant</option>
            <option value="AGT-BEN">Benefits & HR Assistant</option>
            <option value="AGT-GRW">Small Business Growth Assistant</option>
          </select>
        )}
      </div>

      <div className="tabs">
        <button className={`tab-btn ${tab === "monitoring" ? "active" : ""}`} onClick={() => setTab("monitoring")}>
          Weekly Monitoring & Sampling Strata
        </button>
        <button className={`tab-btn ${tab === "intake" ? "active" : ""}`} onClick={() => setTab("intake")}>
          Evaluation Intake & Capacity Planning
        </button>
        <button className={`tab-btn ${tab === "handoff" ? "active" : ""}`} onClick={() => setTab("handoff")}>
          Steady-State Monitoring Handoff Checklist
        </button>
      </div>

      {tab === "monitoring" && (
        <>
          {monQ.isLoading && <LoadingState label="Loading 26-week monitoring series..." />}
          {monQ.error && <ErrorState message={(monQ.error as Error).message} />}
          {monQ.data && (
            <>
              <div className="callout callout-warn">
                <strong>Sampling Bias Warning:</strong> {monQ.data.sampling_methodology_warning}
              </div>

              <div className="card">
                <div className="card-header">
                  <div>
                    <h2 className="card-title">Uniform Random Baseline vs Risk-Targeted Critical Failure Rate (%)</h2>
                    <p className="card-desc">Notice how targeted strata surface 3–4× more critical issues while random baseline tracks unbiased population health.</p>
                  </div>
                </div>
                <div style={{ width: "100%", height: 290 }}>
                  <ResponsiveContainer>
                    <LineChart data={monQ.data.weekly_series} margin={{ top: 10, right: 20, left: 0, bottom: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="week_start" tick={{ fontSize: 10 }} interval={3} />
                      <YAxis unit="%" tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Line type="monotone" dataKey="random_crit_rate_pct" name="Uniform Random Baseline (%)" stroke="#0f766e" strokeWidth={2.5} dot={{ r: 2 }} />
                      <Line type="monotone" dataKey="targeted_crit_rate_pct" name="Targeted Risk-Stratified (%)" stroke="#b91c1c" strokeWidth={2} strokeDasharray="4 3" dot={{ r: 2 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="grid-2">
                <div className="card">
                  <h2 className="card-title" style={{ marginBottom: 10 }}>Sampling Strategy Breakdown (with 95% Wilson CIs)</h2>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Strategy</th>
                          <th>Sample n</th>
                          <th>Crit Fails</th>
                          <th>Rate % (95% CI)</th>
                          <th>Scorer Agree</th>
                        </tr>
                      </thead>
                      <tbody>
                        {monQ.data.strata_summary.map((s: any) => (
                          <tr key={s.sampling_strategy}>
                            <td className="mono" style={{ fontSize: 12 }}>{s.sampling_strategy}</td>
                            <td className="num">{s.total_n}</td>
                            <td className="num" style={{ fontWeight: 600 }}>{s.total_crit}</td>
                            <td className="num">
                              {s.crit_rate_pct}%{" "}
                              {s.ci_95?.status === "valid" ? (
                                <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
                                  [{(s.ci_95.low * 100).toFixed(1)}–{(s.ci_95.high * 100).toFixed(1)}%]
                                </span>
                              ) : null}
                            </td>
                            <td className="num">{s.avg_scorer_agreement ? `${(s.avg_scorer_agreement * 100).toFixed(1)}%` : "N/A"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="card">
                  <h2 className="card-title" style={{ marginBottom: 10 }}>Triggered Monitoring Incidents & Scorer Drift Events</h2>
                  <div className="table-wrap" style={{ maxHeight: 310, overflowY: "auto" }}>
                    <table>
                      <thead>
                        <tr>
                          <th>Week & Version</th>
                          <th>Sample</th>
                          <th>Incident / Drift Note</th>
                        </tr>
                      </thead>
                      <tbody>
                        {monQ.data.incidents.map((inc: any) => (
                          <tr key={inc.sample_id}>
                            <td style={{ whiteSpace: "nowrap" }}>
                              <div className="num" style={{ fontWeight: 600, fontSize: 12 }}>{inc.week_start}</div>
                              <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>{inc.agent_version_id}</div>
                            </td>
                            <td className="num" style={{ fontSize: 12 }}>
                              {inc.critical_failures_observed}/{inc.evaluated_sample_size}
                            </td>
                            <td style={{ fontSize: 12 }}>{inc.incident_note}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </>
          )}
        </>
      )}

      {tab === "intake" && intakeQ.data && (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Team Weekly Capacity</div>
              <div className="kpi-value">{intakeQ.data.capacity_summary.total_team_weekly_hours}h</div>
              <div className="kpi-sub">Across 12 synthetic evaluator personas</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Active & Next Queue Effort</div>
              <div className="kpi-value">{intakeQ.data.capacity_summary.active_and_next_effort_hours}h</div>
              <div className="kpi-sub">{intakeQ.data.capacity_summary.utilization_pct}% capacity allocated</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Deadlines Renegotiated</div>
              <div className="kpi-value" style={{ color: "var(--warn-fg)" }}>{intakeQ.data.capacity_summary.renegotiated_requests_count}</div>
              <div className="kpi-sub">Transparently deferred for critical safety work</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Total Intake Requests</div>
              <div className="kpi-value">{intakeQ.data.capacity_summary.total_requests}</div>
              <div className="kpi-sub">Full 6-month synthetic intake log</div>
            </div>
          </div>

          <div className="card">
            <h2 className="card-title" style={{ marginBottom: 10 }}>Evaluation Intake Queue & Capacity Trade-Off Decisions</h2>
            <div className="table-wrap" style={{ maxHeight: 540, overflowY: "auto" }}>
              <table>
                <thead>
                  <tr>
                    <th>Rank & Request</th>
                    <th>Impact & Status</th>
                    <th>Effort vs Cap</th>
                    <th>Deadlines</th>
                    <th>Prioritization & Capacity Renegotiation Note</th>
                  </tr>
                </thead>
                <tbody>
                  {intakeQ.data.requests.slice(0, 30).map((r: any) => (
                    <tr key={r.request_id}>
                      <td>
                        <div className="mono" style={{ fontWeight: 700, fontSize: 12 }}>#{r.prioritization_rank} • {r.request_id}</div>
                        <div style={{ fontWeight: 600, fontSize: 12 }}>{r.title}</div>
                        <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{r.requesting_team} • {r.agent_name}</div>
                      </td>
                      <td>
                        <div style={{ display: "flex", flexDirection: "column", gap: 4, alignItems: "flex-start" }}>
                          <span className={`badge ${r.business_impact === "critical_safety" ? "badge-critical" : r.business_impact === "high_customer_trust" ? "badge-high" : "badge-neutral"}`}>
                            {r.business_impact}
                          </span>
                          <GateBadge status={r.status} />
                        </div>
                      </td>
                      <td className="num" style={{ whiteSpace: "nowrap", fontSize: 12 }}>
                        <strong>{r.estimated_effort_hours}h</strong> / {r.available_capacity_hours}h
                      </td>
                      <td className="num" style={{ whiteSpace: "nowrap", fontSize: 12 }}>
                        <div>Req: {r.requested_deadline}</div>
                        {r.negotiated_deadline && r.negotiated_deadline !== r.requested_deadline && (
                          <div style={{ color: "var(--warn-fg)", fontWeight: 600 }}>Neg: {r.negotiated_deadline}</div>
                        )}
                      </td>
                      <td style={{ fontSize: 12, maxWidth: 320 }}>
                        <div>{r.prioritization_rationale}</div>
                        <div style={{ color: "var(--text-secondary)", marginTop: 3 }}>{r.capacity_decision_note}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {tab === "handoff" && intakeQ.data && (
        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 4 }}>Steady-State Monitoring Handoff & Roll-Back Checklist</h2>
          <p className="card-desc" style={{ marginBottom: 14 }}>
            Demonstrates rolling a mature agent (Growth v1.0) off intensive evaluation while keeping Payroll v2.1-rc blocked in active safety remediation.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Check</th>
                  <th>Requirement</th>
                  <th>Growth v1.0 (Handoff Ready)</th>
                  <th>Payroll v2.1-rc (Blocked)</th>
                  <th>Evidence & Roll-Back Trigger</th>
                </tr>
              </thead>
              <tbody>
                {intakeQ.data.handoff_checklist.map((h: any) => (
                  <tr key={h.item_id}>
                    <td className="mono" style={{ fontWeight: 600 }}>{h.item_id}</td>
                    <td style={{ fontWeight: 500 }}>{h.requirement}</td>
                    <td><GateBadge status={h.growth_v1_status} /></td>
                    <td><GateBadge status={h.payroll_v2_1_status} /></td>
                    <td style={{ fontSize: 12 }}>{h.evidence}</td>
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
