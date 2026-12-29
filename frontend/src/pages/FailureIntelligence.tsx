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
import { apiGet } from "../api/client";
import { GateBadge, SeverityBadge } from "../components/Badges";
import { ErrorState, LoadingState } from "../components/States";

export function FailureIntelligence() {
  const [agentId, setAgentId] = useState("all");
  const [versionId, setVersionId] = useState("all");
  const [severity, setSeverity] = useState("all");
  const [category, setCategory] = useState("all");
  const [persona, setPersona] = useState("all");
  const [tab, setTab] = useState<"taxonomy" | "tickets">("taxonomy");

  const qs = new URLSearchParams({
    agent_id: agentId,
    agent_version_id: versionId,
    severity,
    failure_category: category,
    persona,
  });

  const { data, isLoading, error } = useQuery({
    queryKey: ["failures", qs.toString()],
    queryFn: () => apiGet<any>(`/api/failures/summary?${qs.toString()}`),
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Failure Intelligence & Root-Cause Analysis</h1>
          <p className="page-subtitle">
            Structured 12-category failure taxonomy linking Conversation → Message → Execution Trace → Tool / Policy Source → Reference Judgment → Engineering Ticket.
          </p>
        </div>
      </div>

      <div className="card">
        <div className="filter-bar" style={{ marginBottom: 0 }}>
          <select className="select" value={agentId} onChange={(e) => setAgentId(e.target.value)} aria-label="Filter agent">
            <option value="all">All Agents</option>
            {data?.filter_options.agents.map((a: any) => (
              <option key={a.agent_id} value={a.agent_id}>{a.agent_name}</option>
            ))}
          </select>
          <select className="select" value={versionId} onChange={(e) => setVersionId(e.target.value)} aria-label="Filter version">
            <option value="all">All Versions</option>
            {data?.filter_options.versions.map((v: any) => (
              <option key={v.agent_version_id} value={v.agent_version_id}>{v.agent_version_id}</option>
            ))}
          </select>
          <select className="select" value={severity} onChange={(e) => setSeverity(e.target.value)} aria-label="Filter severity">
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select className="select" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Filter category">
            <option value="all">All 12 Failure Categories</option>
            {data?.filter_options.categories.map((c: string) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <select className="select" value={persona} onChange={(e) => setPersona(e.target.value)} aria-label="Filter persona">
            <option value="all">All Customer Personas</option>
            {data?.filter_options.personas.map((p: string) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
        </div>
      </div>

      {isLoading && <LoadingState label="Aggregating failure taxonomy and tickets..." />}
      {error && <ErrorState message={(error as Error).message} />}

      {data && (
        <>
          <div className="callout callout-info">
            <strong>Explicit Denominator:</strong>{" "}
            <span className="num">
              <strong>{data.matching_failure_events}</strong> failure events across{" "}
              <strong>{data.denominator_conversations_n.toLocaleString()}</strong> filtered conversations.
            </span>{" "}
            {data.causal_attribution_note}
          </div>

          <div className="tabs">
            <button className={`tab-btn ${tab === "taxonomy" ? "active" : ""}`} onClick={() => setTab("taxonomy")}>
              Failure Taxonomy & Competing Hypotheses
            </button>
            <button className={`tab-btn ${tab === "tickets" ? "active" : ""}`} onClick={() => setTab("tickets")}>
              Prioritized Engineering Issue Register ({data.tickets.length})
            </button>
          </div>

          {tab === "taxonomy" && (
            <>
              <div className="card">
                <div className="card-header">
                  <div>
                    <h2 className="card-title">Failure Volume by Category & Critical Share</h2>
                    <p className="card-desc">Denominator n={data.denominator_conversations_n.toLocaleString()} filtered conversations</p>
                  </div>
                </div>
                <div style={{ width: "100%", height: 350 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.taxonomy} margin={{ top: 10, right: 16, left: 24, bottom: 92 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis
                        dataKey="failure_category"
                        angle={-30}
                        textAnchor="end"
                        interval={0}
                        tick={{ fontSize: 10 }}
                        tickFormatter={(v: string) => v.replace(/_/g, " ")}
                        height={92}
                      />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend verticalAlign="top" height={28} wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="critical_count" name="Critical Failures" stackId="a" fill="#b91c1c" />
                      <Bar dataKey="event_count" name="Total Events" fill="#0f766e" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="card">
                <h2 className="card-title" style={{ marginBottom: 10 }}>Trace-Linked Failure Events & Competing Root-Cause Hypotheses</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Failure & Case</th>
                        <th>Category & Sev</th>
                        <th>Trace / Tool / Policy</th>
                        <th>Primary vs Competing Hypothesis</th>
                        <th>Ticket</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.events.slice(0, 35).map((e: any) => (
                        <tr key={e.failure_id}>
                          <td>
                            <Link to={`/conversations?id=${e.conversation_id}`} className="mono" style={{ fontWeight: 600, fontSize: 12 }}>
                              {e.conversation_id}
                            </Link>
                            <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{e.agent_version_id} • {e.intent_name}</div>
                          </td>
                          <td>
                            <div className="mono" style={{ fontSize: 11, marginBottom: 4 }}>{e.failure_category}</div>
                            <SeverityBadge severity={e.severity} />
                          </td>
                          <td className="mono" style={{ fontSize: 11 }}>
                            <div>{e.trace_id}</div>
                            <div>{e.tool_name || "—"}</div>
                            <div style={{ color: "var(--text-muted)" }}>{e.source_code} v{e.source_version}</div>
                          </td>
                          <td style={{ fontSize: 12, maxWidth: 340 }}>
                            <div><strong>Primary:</strong> {e.primary_hypothesis}</div>
                            <div style={{ color: "var(--text-secondary)", marginTop: 3 }}>
                              <strong>Competing ({e.causal_confidence}):</strong> {e.competing_hypothesis}
                            </div>
                          </td>
                          <td className="mono" style={{ fontSize: 12 }}>{e.ticket_id || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}

          {tab === "tickets" && (
            <div className="card">
              <div className="callout callout-info" style={{ fontSize: 12 }}>
                <strong>Priority Method:</strong> {data.priority_formula_note}
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Ticket</th>
                      <th>Priority</th>
                      <th>Status & Sev</th>
                      <th>Dimensions (Comp / Imp / Freq / Orgs / Effort)</th>
                      <th>Repro & Remediation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.tickets.map((t: any) => (
                      <tr key={t.ticket_id}>
                        <td>
                          <div className="mono" style={{ fontWeight: 700, fontSize: 12 }}>{t.ticket_id}</div>
                          <div style={{ fontWeight: 600, fontSize: 12, maxWidth: 230 }}>{t.title}</div>
                          <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{t.agent_version_id} • {t.intent_name}</div>
                        </td>
                        <td className="num" style={{ fontWeight: 700, fontSize: 15, color: t.priority_score >= 75 ? "var(--sev-critical-fg)" : "var(--text-primary)" }}>
                          {t.priority_score}
                        </td>
                        <td>
                          <div style={{ display: "flex", flexDirection: "column", gap: 4, alignItems: "flex-start" }}>
                            <SeverityBadge severity={t.severity} />
                            <GateBadge status={t.status} />
                          </div>
                        </td>
                        <td className="num" style={{ fontSize: 12, whiteSpace: "nowrap" }}>
                          <div>Comp: <strong>{t.compliance_sensitivity_score}</strong>/5 • Imp: <strong>{t.customer_impact_score}</strong>/5</div>
                          <div>Freq: <strong>{t.frequency_count}</strong> • Orgs: <strong>{t.affected_org_count}</strong></div>
                          <div>Repro: {t.reproducibility_score}/5 • Effort: {t.remediation_effort_days}d</div>
                        </td>
                        <td style={{ fontSize: 12, maxWidth: 300 }}>
                          <div>
                            Repro: <Link to={`/conversations?id=${t.repro_conversation_id}`} className="mono">{t.repro_conversation_id}</Link> • Scorer:{" "}
                            <span className="mono">{t.measuring_scorer_id}</span>
                          </div>
                          <div style={{ color: "var(--text-secondary)", marginTop: 3 }}>{t.suggested_remediation}</div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
