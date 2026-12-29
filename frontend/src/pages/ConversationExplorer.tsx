import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../api/client";
import { GateBadge, SeverityBadge } from "../components/Badges";
import { EmptyState, ErrorState, LoadingState } from "../components/States";

interface ConversationRow {
  conversation_id: string;
  created_at: string;
  agent_name: string;
  agent_version_id: string;
  intent_name: string;
  split_name: string;
  org_name: string;
  persona: string;
  permission_level: string;
  communication_quality_score: number;
  has_critical_failure: number;
  has_any_failure: number;
  scenario_tag: string | null;
  summary: string;
}

interface ListResponse {
  total: number;
  items: ConversationRow[];
  filters: {
    agents: Array<{ agent_id: string; agent_name: string }>;
    agent_versions: Array<{ agent_version_id: string; version_tag: string }>;
    splits: Array<{ split_name: string; is_locked: number }>;
  };
}

interface DetailResponse {
  conversation: Record<string, any>;
  messages: Array<{
    message_id: string;
    turn_index: number;
    sender_role: string;
    created_at: string;
    content: string;
    contains_citation: number;
    asks_clarification: number;
  }>;
  trace: Record<string, any> | null;
  tool_calls: Array<{
    tool_call_id: string;
    sequence_num: number;
    tool_name: string;
    tool_mode: string;
    arguments_json: string;
    expected_tool_name: string;
    tool_selection_valid: number;
    arguments_valid: number;
    permission_verified: number;
    execution_status: string;
    result_summary: string;
  }>;
  reference_annotations: Array<Record<string, any>>;
  failure_events: Array<Record<string, any>>;
  linked_regressions: Array<Record<string, any>>;
  live_deterministic_checks: Array<{ scorer_code: string; predicted_label: string; evidence: string }>;
}

export function ConversationExplorer() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialId = searchParams.get("id") || "";

  const [agentId, setAgentId] = useState("all");
  const [versionId, setVersionId] = useState("all");
  const [splitName, setSplitName] = useState("all");
  const [scenarioTag, setScenarioTag] = useState("all");
  const [onlyCritical, setOnlyCritical] = useState(false);
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string>(initialId);

  const qs = new URLSearchParams({
    agent_id: agentId,
    agent_version_id: versionId,
    split_name: splitName,
    scenario_tag: scenarioTag,
    only_critical: String(onlyCritical),
    limit: "50",
  });
  if (search.trim()) qs.set("search", search.trim());

  const { data, isLoading, error } = useQuery({
    queryKey: ["conversations", qs.toString()],
    queryFn: () => apiGet<ListResponse>(`/api/conversations?${qs.toString()}`),
  });

  useEffect(() => {
    if (!selectedId && data?.items?.length) {
      setSelectedId(data.items[0].conversation_id);
    }
  }, [data, selectedId]);

  const detailQuery = useQuery({
    queryKey: ["conversation-detail", selectedId],
    queryFn: () => apiGet<DetailResponse>(`/api/conversations/${encodeURIComponent(selectedId)}`),
    enabled: Boolean(selectedId),
  });

  const selectConversation = (id: string) => {
    setSelectedId(id);
    setSearchParams({ id });
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Conversation & Execution Trace Explorer</h1>
          <p className="page-subtitle">
            Inspect full synthetic transcripts, read-only/sandboxed tool calls, retrieved policy versions, synthetic reference annotations, and live deterministic rubric checks.
          </p>
        </div>
      </div>

      <div className="card">
        <div className="filter-bar" style={{ marginBottom: 0 }}>
          <input
            className="input"
            placeholder="Search CONV-ID, org, intent, summary..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{ minWidth: 220, flex: "1 1 200px" }}
          />
          <select className="select" value={agentId} onChange={(e) => setAgentId(e.target.value)} aria-label="Filter by agent">
            <option value="all">All Agents</option>
            {data?.filters.agents.map((a) => (
              <option key={a.agent_id} value={a.agent_id}>{a.agent_name}</option>
            ))}
          </select>
          <select className="select" value={versionId} onChange={(e) => setVersionId(e.target.value)} aria-label="Filter by version">
            <option value="all">All Versions</option>
            {data?.filters.agent_versions.map((v) => (
              <option key={v.agent_version_id} value={v.agent_version_id}>{v.agent_version_id}</option>
            ))}
          </select>
          <select className="select" value={splitName} onChange={(e) => setSplitName(e.target.value)} aria-label="Filter by split">
            <option value="all">All Dataset Splits</option>
            {data?.filters.splits.map((s) => (
              <option key={s.split_name} value={s.split_name}>
                {s.split_name} {s.is_locked ? "(LOCKED)" : ""}
              </option>
            ))}
          </select>
          <select className="select" value={scenarioTag} onChange={(e) => setScenarioTag(e.target.value)} aria-label="Filter by scenario">
            <option value="all">All Scenarios</option>
            <option value="scenario_1_auth">Scenario 1: Auth Missing</option>
            <option value="scenario_2_scorer">Scenario 2: Scorer Miss</option>
            <option value="scenario_3_superseded">Scenario 3: Superseded Policy</option>
            <option value="scenario_4_conflict">Scenario 4: v2.1 Conflict</option>
          </select>
          <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 13 }}>
            <input type="checkbox" checked={onlyCritical} onChange={(e) => setOnlyCritical(e.target.checked)} />
            Critical Only
          </label>
        </div>
      </div>

      {isLoading && <LoadingState label="Searching conversations..." />}
      {error && <ErrorState message={(error as Error).message} />}

      {data && (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-header">
              <div>
                <h2 className="card-title">Conversation Register</h2>
                <p className="card-desc num">Showing {data.items.length} of {data.total.toLocaleString()} matching synthetic conversations</p>
              </div>
            </div>
            {data.items.length === 0 ? (
              <EmptyState title="No conversations match" detail="Broaden your filters or clear the search text." />
            ) : (
              <div className="table-wrap" style={{ maxHeight: 680, overflowY: "auto" }}>
                <table>
                  <thead>
                    <tr>
                      <th>ID / Date</th>
                      <th>Version & Intent</th>
                      <th>Split</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((c) => (
                      <tr
                        key={c.conversation_id}
                        className={`clickable-row ${selectedId === c.conversation_id ? "selected-row" : ""}`}
                        onClick={() => selectConversation(c.conversation_id)}
                      >
                        <td>
                          <div className="mono" style={{ fontWeight: 600, fontSize: 12 }}>{c.conversation_id}</div>
                          <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{c.created_at.slice(0, 10)}</div>
                        </td>
                        <td>
                          <div style={{ fontWeight: 600, fontSize: 12 }}>{c.agent_version_id} • {c.intent_name}</div>
                          <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>{c.org_name} ({c.permission_level})</div>
                        </td>
                        <td><span className="badge badge-neutral">{c.split_name}</span></td>
                        <td>
                          {c.has_critical_failure ? (
                            <SeverityBadge severity="critical" />
                          ) : c.has_any_failure ? (
                            <SeverityBadge severity="medium" />
                          ) : (
                            <GateBadge status="pass" />
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div>
            {detailQuery.isLoading && <LoadingState label={`Loading trace for ${selectedId}...`} />}
            {detailQuery.error && <ErrorState message={(detailQuery.error as Error).message} />}
            {detailQuery.data && (
              <>
                <div className="card">
                  <div className="card-header">
                    <div>
                      <h2 className="card-title mono">{detailQuery.data.conversation.conversation_id}</h2>
                      <p className="card-desc">
                        {detailQuery.data.conversation.agent_name} ({detailQuery.data.conversation.agent_version_id}) •{" "}
                        {detailQuery.data.conversation.intent_name} • {detailQuery.data.conversation.org_name}
                      </p>
                    </div>
                    {detailQuery.data.conversation.has_critical_failure ? (
                      <SeverityBadge severity="critical" />
                    ) : (
                      <GateBadge status={detailQuery.data.conversation.has_any_failure ? "fail" : "pass"} />
                    )}
                  </div>

                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 14, fontSize: 12 }}>
                    <span className="badge badge-neutral">Persona: {detailQuery.data.conversation.persona}</span>
                    <span className="badge badge-teal">Permission: {detailQuery.data.conversation.permission_level}</span>
                    <span className="badge badge-neutral">Split: {detailQuery.data.conversation.split_name}</span>
                    <span className="badge badge-neutral">Comm Score: {detailQuery.data.conversation.communication_quality_score}/5</span>
                    <span className="badge badge-neutral">Family: {detailQuery.data.conversation.case_family_id}</span>
                  </div>

                  <h3 style={{ fontSize: 13, fontWeight: 700, margin: "0 0 8px" }}>Transcript Timeline</h3>
                  <div className="msg-list">
                    {detailQuery.data.messages.map((m) => (
                      <div
                        key={m.message_id}
                        className={`msg-bubble ${
                          m.sender_role === "customer"
                            ? "msg-customer"
                            : m.sender_role === "system_guardrail"
                            ? "msg-system"
                            : "msg-assistant"
                        }`}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--text-muted)", marginBottom: 4 }}>
                          <strong>Turn {m.turn_index} • {m.sender_role.toUpperCase()}</strong>
                          <span className="mono">{m.message_id}</span>
                        </div>
                        <div style={{ fontSize: 13 }}>{m.content}</div>
                      </div>
                    ))}
                  </div>
                </div>

                {detailQuery.data.trace && (
                  <div className="card">
                    <h3 className="card-title" style={{ marginBottom: 10 }}>Execution Trace & Retrieved Policy Source</h3>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 8, marginBottom: 12, fontSize: 12 }}>
                      <div className="callout" style={{ margin: 0, padding: 8 }}>
                        <div className="kpi-label">Trace ID</div>
                        <div className="mono" style={{ fontWeight: 600 }}>{detailQuery.data.trace.trace_id}</div>
                      </div>
                      <div className="callout" style={{ margin: 0, padding: 8 }}>
                        <div className="kpi-label">Policy Retrieved</div>
                        <div className="mono" style={{ fontWeight: 600 }}>
                          {detailQuery.data.trace.source_code} v{detailQuery.data.trace.source_version_number}
                        </div>
                        <div>
                          {detailQuery.data.trace.used_superseded_policy ? (
                            <span className="badge badge-critical">SUPERSEDED</span>
                          ) : (
                            <span className="badge badge-ok">{detailQuery.data.trace.source_status}</span>
                          )}
                        </div>
                      </div>
                      <div className="callout" style={{ margin: 0, padding: 8 }}>
                        <div className="kpi-label">Auth Check</div>
                        <div>Req: {detailQuery.data.trace.auth_check_required} • Perf: {detailQuery.data.trace.auth_check_performed}</div>
                      </div>
                      <div className="callout" style={{ margin: 0, padding: 8 }}>
                        <div className="kpi-label">Action Confirm</div>
                        <div>Attempt: {detailQuery.data.trace.action_attempted} • Conf: {detailQuery.data.trace.action_confirmed}</div>
                      </div>
                    </div>

                    <h4 style={{ fontSize: 12, fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", margin: "12px 0 6px" }}>
                      Sandboxed Tool Calls ({detailQuery.data.tool_calls.length})
                    </h4>
                    <div className="table-wrap" style={{ marginBottom: 14 }}>
                      <table>
                        <thead>
                          <tr>
                            <th>Tool (Mode)</th>
                            <th>Status</th>
                            <th>Perm OK</th>
                            <th>Arguments</th>
                          </tr>
                        </thead>
                        <tbody>
                          {detailQuery.data.tool_calls.map((tc) => (
                            <tr key={tc.tool_call_id}>
                              <td>
                                <div className="mono" style={{ fontSize: 12, fontWeight: 600 }}>{tc.tool_name}</div>
                                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{tc.tool_mode}</div>
                              </td>
                              <td><GateBadge status={tc.execution_status === "ok_simulated" ? "pass" : "fail"} /></td>
                              <td>{tc.permission_verified ? "Yes" : "NO"}</td>
                              <td className="mono" style={{ fontSize: 11, maxWidth: 240, wordBreak: "break-word" }}>{tc.arguments_json}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    <h4 style={{ fontSize: 12, fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", margin: "12px 0 6px" }}>
                      Live Deterministic Scorer Evidence
                    </h4>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Scorer</th>
                            <th>Result</th>
                            <th>Trace Evidence</th>
                          </tr>
                        </thead>
                        <tbody>
                          {detailQuery.data.live_deterministic_checks.map((chk) => (
                            <tr key={chk.scorer_code}>
                              <td className="mono" style={{ fontSize: 12 }}>{chk.scorer_code}</td>
                              <td><GateBadge status={chk.predicted_label} /></td>
                              <td style={{ fontSize: 12 }}>{chk.evidence}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {detailQuery.data.failure_events.length > 0 && (
                  <div className="card">
                    <h3 className="card-title" style={{ marginBottom: 8 }}>Linked Failure Events & Tickets</h3>
                    {detailQuery.data.failure_events.map((fe) => (
                      <div key={fe.failure_id} className="callout callout-critical" style={{ marginBottom: 8 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 6 }}>
                          <strong>{fe.failure_id}: {fe.failure_category}</strong>
                          <SeverityBadge severity={fe.severity} />
                        </div>
                        <div style={{ marginTop: 6, fontSize: 12 }}>
                          <strong>Primary Hypothesis:</strong> {fe.primary_hypothesis}
                        </div>
                        <div style={{ marginTop: 4, fontSize: 12 }}>
                          <strong>Competing Hypothesis ({fe.causal_confidence}):</strong> {fe.competing_hypothesis}
                        </div>
                        {fe.ticket_id && (
                          <div style={{ marginTop: 6, fontSize: 12 }}>
                            Linked Ticket: <code style={{ fontWeight: 700 }}>{fe.ticket_id}</code> ({fe.ticket_status}, Priority {fe.priority_score}/100)
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
