import React, { useState } from "react";
import { Link } from "react-router-dom";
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
import { Download } from "lucide-react";
import { apiGet, fmtNum, fmtPct } from "../api/client";
import { GateBadge, SeverityBadge } from "../components/Badges";
import { ErrorState, LoadingState } from "../components/States";

interface OverviewResponse {
  analysis_date: string;
  agents: Array<{ agent_id: string; agent_name: string }>;
  kpis: {
    total_conversations: number;
    reviewed_conversations: number;
    evaluation_coverage_pct: number;
    gold_set_size: number;
    critical_failures: number;
    critical_failure_rate_pct: number;
    any_failures: number;
    any_failure_rate_pct: number;
    avg_communication_score: number;
    active_scorer_avg_agreement: number | null;
    failed_calibration_scorers: number;
    dual_review_kappa: number | null;
    dual_review_agreement: number | null;
    dual_review_n: number;
    blocked_releases: number;
    approved_releases: number;
  };
  version_comparisons: Array<{
    agent_id: string;
    agent_name: string;
    agent_version_id: string;
    version_tag: string;
    release_date: string;
    status: string;
    total_n: number;
    critical_failures: number;
    any_failures: number;
    critical_rate_pct: number;
    any_failure_rate_pct: number;
    avg_comm_score: number;
    gate_status: string;
  }>;
  top_failure_modes: Array<{
    failure_category: string;
    severity: string;
    event_count: number;
    org_count: number;
  }>;
  release_decisions: Array<{
    decision_id: string;
    agent_name: string;
    agent_version_id: string;
    gate_status: string;
    evaluated_sample_size: number;
    critical_failure_count: number;
    rationale: string;
  }>;
}

const REPORT_LINKS = [
  { id: "executive_briefing", label: "Executive Briefing" },
  { id: "critical_failure_investigation", label: "Critical Failures" },
  { id: "scorer_calibration", label: "Scorer Calibration" },
  { id: "agent_regression", label: "Agent Regression" },
  { id: "gold_dataset_coverage", label: "Gold Coverage" },
  { id: "weekly_monitoring", label: "Weekly Monitoring" },
  { id: "engineering_priorities", label: "Eng Priorities" },
];

export function ExecutiveOverview() {
  const [agentId, setAgentId] = useState("all");
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["overview", agentId],
    queryFn: () => apiGet<OverviewResponse>(`/api/overview?agent_id=${encodeURIComponent(agentId)}`),
  });

  if (isLoading) return <LoadingState label="Loading executive evaluation overview..." />;
  if (error || !data) return <ErrorState message={(error as Error)?.message || "Failed to load overview"} onRetry={() => refetch()} />;

  const k = data.kpis;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Executive Overview</h1>
          <p className="page-subtitle">
            Portfolio-wide evaluation coverage, synthetic reference quality, critical safety risk, scorer calibration health, and simulated release readiness as of {data.analysis_date}.
          </p>
        </div>
        <div className="filter-bar" style={{ marginBottom: 0 }}>
          <label htmlFor="overview-agent-select" style={{ fontSize: 12, fontWeight: 600, color: "var(--text-secondary)" }}>
            Agent Scope:
          </label>
          <select
            id="overview-agent-select"
            className="select"
            value={agentId}
            onChange={(e) => setAgentId(e.target.value)}
          >
            <option value="all">All Simulated Agents (3)</option>
            {data.agents.map((a) => (
              <option key={a.agent_id} value={a.agent_id}>
                {a.agent_name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Evaluation Coverage</div>
          <div className="kpi-value">{k.evaluation_coverage_pct}%</div>
          <div className="kpi-sub num">
            {k.reviewed_conversations.toLocaleString()} / {k.total_conversations.toLocaleString()} conversations reviewed
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Critical Failure Rate</div>
          <div className="kpi-value" style={{ color: "var(--sev-critical-fg)" }}>{k.critical_failure_rate_pct}%</div>
          <div className="kpi-sub num">
            {k.critical_failures} critical / {k.total_conversations.toLocaleString()} total (any fail: {k.any_failure_rate_pct}%)
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Gold Set & Dual-Review Kappa</div>
          <div className="kpi-value">{fmtNum(k.dual_review_kappa, 3)}</div>
          <div className="kpi-sub num">
            {k.gold_set_size} gold cases • {fmtPct(k.dual_review_agreement)} agree (n={k.dual_review_n})
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Active Scorer Agreement</div>
          <div className="kpi-value">{fmtPct(k.active_scorer_avg_agreement)}</div>
          <div className="kpi-sub num">{k.failed_calibration_scorers} legacy scorer versions failed calibration</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Release Gate Readiness</div>
          <div className="kpi-value" style={{ color: k.blocked_releases > 0 ? "var(--sev-critical-fg)" : "var(--ok-fg)" }}>
            {k.blocked_releases} Blocked
          </div>
          <div className="kpi-sub num">{k.approved_releases} approved • AV-PAY-2.1 held for safety</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Agent Version Comparison: Safety Risk vs Communication Quality</h2>
              <p className="card-desc">Notice Scenario 4: AV-PAY-2.1 achieves the highest communication score (4.48/5) yet spikes to a high critical failure rate.</p>
            </div>
          </div>
          <div style={{ width: "100%", height: 290 }}>
            <ResponsiveContainer>
              <BarChart data={data.version_comparisons} margin={{ top: 10, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="agent_version_id" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" unit="%" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="right" orientation="right" domain={[0, 5]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar yAxisId="left" dataKey="critical_rate_pct" name="Critical Failure %" fill="#b91c1c" radius={[3, 3, 0, 0]} />
                <Bar yAxisId="left" dataKey="any_failure_rate_pct" name="All Failure %" fill="#64748b" radius={[3, 3, 0, 0]} />
                <Bar yAxisId="right" dataKey="avg_comm_score" name="Avg Comm Score (1-5)" fill="#0f766e" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Highest-Priority Failure Modes</h2>
              <p className="card-desc">Ordered by severity first, then observed volume across synthetic organizations.</p>
            </div>
            <Link to="/failures" className="btn btn-secondary btn-sm">Open Failure Intelligence</Link>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Failure Category</th>
                  <th>Severity</th>
                  <th>Events</th>
                  <th>Orgs Affected</th>
                </tr>
              </thead>
              <tbody>
                {data.top_failure_modes.map((f, idx) => (
                  <tr key={`${f.failure_category}-${f.severity}-${idx}`}>
                    <td className="mono" style={{ fontSize: 12 }}>{f.failure_category}</td>
                    <td><SeverityBadge severity={f.severity} /></td>
                    <td className="num" style={{ fontWeight: 600 }}>{f.event_count}</td>
                    <td className="num">{f.org_count}</td>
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
            <h2 className="card-title">Release Readiness & Version Matrix</h2>
            <p className="card-desc">Explicit sample denominators and gate rationale for every simulated agent version.</p>
          </div>
          <Link to="/regressions" className="btn btn-secondary btn-sm">Inspect Paired Regressions</Link>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Version</th>
                <th>Agent</th>
                <th>Released</th>
                <th>n</th>
                <th>Critical Fails</th>
                <th>Critical %</th>
                <th>Avg Comm</th>
                <th>Gate Decision</th>
              </tr>
            </thead>
            <tbody>
              {data.version_comparisons.map((v) => (
                <tr key={v.agent_version_id}>
                  <td className="mono" style={{ fontWeight: 600 }}>{v.agent_version_id}</td>
                  <td>{v.agent_name}</td>
                  <td className="num">{v.release_date}</td>
                  <td className="num">{v.total_n}</td>
                  <td className="num" style={{ color: v.critical_failures > 0 ? "var(--sev-critical-fg)" : "inherit", fontWeight: 600 }}>
                    {v.critical_failures}
                  </td>
                  <td className="num">{v.critical_rate_pct}%</td>
                  <td className="num">{v.avg_comm_score} / 5</td>
                  <td><GateBadge status={v.gate_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Downloadable Live Reports (Markdown & CSV)</h2>
            <p className="card-desc">Generated dynamically from the read-only SQLite evaluation database with dates, denominators, metric definitions, and limitations.</p>
          </div>
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
          {REPORT_LINKS.map((rep) => (
            <div
              key={rep.id}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 6,
                border: "1px solid var(--border-color)",
                borderRadius: 6,
                padding: "6px 10px",
                background: "#f8fafc",
              }}
            >
              <span style={{ fontSize: 12, fontWeight: 600 }}>{rep.label}</span>
              <a className="btn btn-secondary btn-sm" href={`/api/reports/${rep.id}?format=md`} download>
                <Download size={12} /> MD
              </a>
              <a className="btn btn-secondary btn-sm" href={`/api/reports/${rep.id}?format=csv`} download>
                <Download size={12} /> CSV
              </a>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
