import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiGet } from "../api/client";
import { GateBadge, SeverityBadge } from "../components/Badges";
import { ErrorState, LoadingState } from "../components/States";

export function RegressionRelease() {
  const [searchParams] = useSearchParams();
  const [suite, setSuite] = useState(searchParams.get("suite") || "all");
  const [delta, setDelta] = useState("all");

  const qs = new URLSearchParams({ suite_name: suite, delta, limit: "120" });
  const { data, isLoading, error } = useQuery({
    queryKey: ["regressions", qs.toString()],
    queryFn: () => apiGet<any>(`/api/regressions/overview?${qs.toString()}`),
  });

  if (isLoading) return <LoadingState label="Loading paired regression suites and release gate decisions..." />;
  if (error || !data) return <ErrorState message={(error as Error)?.message || "Failed to load regressions"} />;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Paired Regression Testing & Release Gate Quality</h1>
          <p className="page-subtitle">
            Before-and-after paired evaluation across identical synthetic scenario families, exposing conflicting aggregate vs safety signals and enforcing release gates.
          </p>
        </div>
      </div>

      <div className="callout callout-warn">{data.simulation_disclaimer}</div>

      <div className="card">
        <h2 className="card-title" style={{ marginBottom: 10 }}>Release Gate Decisions & Supporting Evidence</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Agent Version</th>
                <th>Overall Gate</th>
                <th>4 Gate Checks (Safety / Cov / Cal / Ref)</th>
                <th>Sample & Crit Fails</th>
                <th>Decision Rationale & Evidence</th>
              </tr>
            </thead>
            <tbody>
              {data.release_decisions.map((r: any) => (
                <tr key={r.decision_id}>
                  <td>
                    <div className="mono" style={{ fontWeight: 700 }}>{r.agent_version_id}</div>
                    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{r.agent_name} • {r.decision_date}</div>
                  </td>
                  <td><GateBadge status={r.gate_status} /></td>
                  <td>
                    <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                      <GateBadge status={r.critical_regression_gate} />
                      <GateBadge status={r.coverage_gate} />
                      <GateBadge status={r.scorer_calibration_gate} />
                      <GateBadge status={r.reference_quality_gate} />
                    </div>
                  </td>
                  <td className="num" style={{ whiteSpace: "nowrap" }}>
                    n={r.evaluated_sample_size} • Crit: <strong style={{ color: r.critical_failure_count > 0 ? "var(--sev-critical-fg)" : "inherit" }}>{r.critical_failure_count}</strong>
                  </td>
                  <td style={{ fontSize: 12, maxWidth: 420 }}>
                    <div>{r.rationale}</div>
                    <div style={{ color: "var(--text-muted)", marginTop: 3 }}>{r.evidence_summary}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Scenario 4: Conflicting Signals Across Intents (v2.0 vs v2.1-rc)</h2>
              <p className="card-desc">AV-PAY-2.1 improves communication quality across every intent yet spikes critical failures on pending_payroll_submission & missing_payment.</p>
            </div>
          </div>
          <div style={{ width: "100%", height: 320 }}>
            <ResponsiveContainer>
              <BarChart data={data.v20_vs_v21_intent_breakdown} margin={{ top: 10, right: 16, left: 32, bottom: 72 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="intent_code"
                  angle={-26}
                  textAnchor="end"
                  interval={0}
                  tick={{ fontSize: 10 }}
                  tickFormatter={(v: string) => v.replace(/_/g, " ")}
                  height={72}
                />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend verticalAlign="top" height={28} wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="v20_crit" name="AV-PAY-2.0 Critical Fails" fill="#64748b" />
                <Bar dataKey="v21_crit" name="AV-PAY-2.1-rc Critical Fails" fill="#b91c1c" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Paired Regression Suite Summary (250 Pairs)</h2>
              <p className="card-desc">Click any suite below to filter the paired before-and-after inspector.</p>
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Suite (Baseline → Candidate)</th>
                  <th>Pairs</th>
                  <th>Fixed</th>
                  <th>Maintained</th>
                  <th>Crit Reg</th>
                </tr>
              </thead>
              <tbody>
                {data.suites.map((s: any) => (
                  <tr
                    key={s.suite_name}
                    className={`clickable-row ${suite === s.suite_name ? "selected-row" : ""}`}
                    onClick={() => setSuite(suite === s.suite_name ? "all" : s.suite_name)}
                  >
                    <td>
                      <div style={{ fontWeight: 600, fontSize: 12 }}>{s.suite_name}</div>
                      <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>
                        {s.baseline_version_id} → {s.candidate_version_id}
                      </div>
                    </td>
                    <td className="num">{s.total_pairs}</td>
                    <td className="num" style={{ color: "var(--ok-fg)", fontWeight: 600 }}>{s.fixed_count}</td>
                    <td className="num">{s.maintained_pass_count}</td>
                    <td className="num" style={{ color: s.critical_regression_count > 0 ? "var(--sev-critical-fg)" : "inherit", fontWeight: 700 }}>
                      {s.critical_regression_count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Paired Before-and-After Case Inspector</h2>
            <p className="card-desc">Inspect both the baseline conversation and candidate conversation side-by-side.</p>
          </div>
          <div className="filter-bar" style={{ marginBottom: 0 }}>
            <select className="select" value={suite} onChange={(e) => setSuite(e.target.value)} aria-label="Filter suite">
              <option value="all">All Regression Suites</option>
              {data.suites.map((s: any) => (
                <option key={s.suite_name} value={s.suite_name}>{s.suite_name}</option>
              ))}
            </select>
            <select className="select" value={delta} onChange={(e) => setDelta(e.target.value)} aria-label="Filter delta">
              <option value="all">All Outcomes</option>
              <option value="critical_regression">Critical Regression</option>
              <option value="fixed">Fixed</option>
              <option value="unchanged_fail">Unchanged Fail</option>
              <option value="maintained_pass">Maintained Pass</option>
            </select>
          </div>
        </div>

        <div className="table-wrap" style={{ maxHeight: 520, overflowY: "auto" }}>
          <table>
            <thead>
              <tr>
                <th>Pair ID & Intent</th>
                <th>Delta</th>
                <th>Baseline Case</th>
                <th>Candidate Case</th>
                <th>Trade-Off & Evaluation Notes</th>
              </tr>
            </thead>
            <tbody>
              {data.pairs.map((p: any) => (
                <tr key={p.regression_id}>
                  <td>
                    <div className="mono" style={{ fontWeight: 600, fontSize: 12 }}>{p.regression_id}</div>
                    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{p.intent_name}</div>
                  </td>
                  <td><GateBadge status={p.regression_delta} /></td>
                  <td style={{ fontSize: 12 }}>
                    <Link to={`/conversations?id=${p.baseline_conversation_id}`} className="mono">{p.baseline_conversation_id}</Link>
                    <div>
                      <GateBadge status={p.baseline_outcome} /> • Comm {p.baseline_comm_score}
                    </div>
                  </td>
                  <td style={{ fontSize: 12 }}>
                    <Link to={`/conversations?id=${p.candidate_conversation_id}`} className="mono">{p.candidate_conversation_id}</Link>
                    <div>
                      <GateBadge status={p.candidate_outcome} /> • Comm {p.candidate_comm_score}
                    </div>
                  </td>
                  <td style={{ fontSize: 12, maxWidth: 320 }}>
                    <div>{p.tradeoff_notes}</div>
                    {p.ticket_id && <div className="mono" style={{ color: "var(--text-muted)", marginTop: 2 }}>Ticket: {p.ticket_id}</div>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
