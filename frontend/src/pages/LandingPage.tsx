import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, ExternalLink, ShieldCheck } from "lucide-react";
import { apiGet, fmtPct } from "../api/client";
import { GateBadge } from "../components/Badges";

interface ScenariosResponse {
  analysis_date: string;
  scenarios: Array<{
    id: string;
    title: string;
    subtitle: string;
    route: string;
    takeaway: string;
    metrics: Record<string, unknown>;
  }>;
}

export function LandingPage() {
  const { data } = useQuery({
    queryKey: ["scenarios"],
    queryFn: () => apiGet<ScenariosResponse>("/api/scenarios"),
  });

  return (
    <div className="landing-wrapper">
      <header className="landing-hero">
        <div className="landing-inner">
          <div style={{ display: "flex", alignItems: "center", gap: 8, color: "#5eead4", fontSize: 12, fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 10 }}>
            <ShieldCheck size={16} />
            <span>Human-Centered AI Quality & Evaluation Platform</span>
          </div>
          <h1 style={{ margin: 0, fontSize: 34, lineHeight: 1.18, fontWeight: 700, maxWidth: 820 }}>
            AI Evaluation Intelligence
          </h1>
          <p style={{ margin: "14px 0 22px", fontSize: 15, color: "#cbd5e1", maxWidth: 800, lineHeight: 1.6 }}>
            An independent, full-stack portfolio platform by <strong style={{ color: "#ffffff" }}>Nandlal Duggirala</strong> demonstrating how human evaluation rubrics, trace-level failure investigation, hybrid policy retrieval, automated scorer calibration, and paired regression gates support trustworthy AI agents in payroll, benefits, HR, and SMB growth workflows.
          </p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center" }}>
            <Link to="/overview" className="btn btn-primary" style={{ padding: "10px 20px", fontSize: 14 }}>
              <span>Enter Evaluation Platform</span>
              <ArrowRight size={16} />
            </Link>
            <Link to="/copilot" className="btn btn-secondary" style={{ padding: "10px 16px", background: "rgba(255,255,255,0.08)", color: "#ffffff", borderColor: "#334155" }}>
              Open Read-Only Copilot
            </Link>
            <a
              href="https://github.com/ndugg7/ai-evaluation-intelligence"
              target="_blank"
              rel="noreferrer"
              className="btn btn-secondary"
              style={{ padding: "10px 16px", background: "transparent", color: "#cbd5e1", borderColor: "#334155" }}
            >
              <span>GitHub Repository</span>
              <ExternalLink size={14} />
            </a>
          </div>
        </div>
      </header>

      <div className="landing-body">
        <div className="callout callout-warn" style={{ marginBottom: 24 }}>
          <strong>Independence & Synthetic Data Disclosure:</strong> This platform is an independent portfolio demonstration by{" "}
          <strong>Nandlal Duggirala</strong> inspired by public responsibilities of the AI Quality and Evals Analyst role. It is{" "}
          <strong>not affiliated with Gusto</strong> and does not represent Gusto's proprietary systems, internal customer data, evaluation processes, or actual AI agents. All 200 organizations, 2,500 conversations, 13,829 messages, 48 policy documents, 12 reviewers, and 1,250 reference labels are synthetic and deterministically generated (seed <code>20260915</code>, analysis date <code>2026-09-15</code>). No external LLMs or live payroll/financial actions exist in this application.
        </div>

        <section className="grid-3" style={{ marginBottom: 24 }}>
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="kpi-label" style={{ color: "var(--accent-teal)" }}>Situation</div>
            <h2 className="card-title" style={{ marginTop: 6 }}>High-Stakes Business Workflows</h2>
            <p style={{ margin: "8px 0 0", color: "var(--text-secondary)", fontSize: 13 }}>
              AI agents increasingly answer payroll, benefits, HR, and onboarding questions and draft operational actions. In these domains, accurate guidance, policy freshness, and strict authorization checks are essential to small-business trust.
            </p>
          </div>
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="kpi-label" style={{ color: "var(--sev-high-fg)" }}>Complication</div>
            <h2 className="card-title" style={{ marginTop: 6 }}>Headline Averages Hide Critical Risk</h2>
            <p style={{ margin: "8px 0 0", color: "var(--text-secondary)", fontSize: 13 }}>
              Agents can cite superseded policies, omit permission verification, or skip action confirmation while sounding polite and helpful. Automated scorers can also report 95%+ agreement while missing rare, high-severity failures.
            </p>
          </div>
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="kpi-label" style={{ color: "var(--ok-fg)" }}>Resolution</div>
            <h2 className="card-title" style={{ marginTop: 6 }}>Trace-Backed Human-in-the-Loop Evals</h2>
            <p style={{ margin: "8px 0 0", color: "var(--text-secondary)", fontSize: 13 }}>
              Combine versioned rubrics, leakage-free gold datasets, calibrated deterministic scorers, root-cause failure taxonomy, paired before-and-after regression gates, and continuous stratified monitoring—keeping human authority over final decisions.
            </p>
          </div>
        </section>

        <section>
          <div className="card-header" style={{ marginBottom: 12 }}>
            <div>
              <h2 className="page-title" style={{ fontSize: 19 }}>Four Live-Computed Demonstration Scenarios</h2>
              <p className="page-subtitle">Every metric below is calculated dynamically from the read-only SQLite evaluation database.</p>
            </div>
          </div>

          <div className="grid-2">
            {(data?.scenarios || []).map((sc) => (
              <div className="card" key={sc.id} style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", marginBottom: 0 }}>
                <div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                    <h3 className="card-title" style={{ fontSize: 15 }}>{sc.title}</h3>
                    {sc.id === "scenario_4" ? (
                      <GateBadge status="blocked" />
                    ) : sc.id === "scenario_2" ? (
                      <GateBadge status="failed_calibration" />
                    ) : (
                      <GateBadge status="approved" />
                    )}
                  </div>
                  <p style={{ margin: "6px 0 10px", fontSize: 13, color: "var(--text-secondary)" }}>{sc.subtitle}</p>

                  {sc.id === "scenario_1" && (
                    <div style={{ fontSize: 12, color: "var(--text-primary)", background: "var(--bg-subtle)", padding: "8px 10px", borderRadius: 6, marginBottom: 10 }}>
                      Paired Tests: <strong className="num">{String(sc.metrics.paired_tests)}</strong> • Fixed in v2.0:{" "}
                      <strong className="num">{String(sc.metrics.fixed_in_v2)}</strong> • Regressions:{" "}
                      <strong className="num">{String(sc.metrics.regressions_in_v2)}</strong>
                    </div>
                  )}
                  {sc.id === "scenario_2" && (
                    <div style={{ fontSize: 12, color: "var(--text-primary)", background: "var(--bg-subtle)", padding: "8px 10px", borderRadius: 6, marginBottom: 10 }}>
                      SV-04-1.0 Agreement: <strong className="num">{fmtPct(sc.metrics.v1_cal_agreement as number)}</strong> vs Crit Recall:{" "}
                      <strong className="num" style={{ color: "var(--sev-critical-fg)" }}>{fmtPct(sc.metrics.v1_cal_critical_recall as number)}</strong> → SV-04-2.0 Held-Out Recall:{" "}
                      <strong className="num" style={{ color: "var(--ok-fg)" }}>{fmtPct(sc.metrics.v2_holdout_critical_recall as number)}</strong>
                    </div>
                  )}
                  {sc.id === "scenario_3" && (
                    <div style={{ fontSize: 12, color: "var(--text-primary)", background: "var(--bg-subtle)", padding: "8px 10px", borderRadius: 6, marginBottom: 10 }}>
                      Superseded: <code>{String(sc.metrics.superseded_policy)}</code> (expired {String(sc.metrics.expired_on)}) • Fixed in v1.1:{" "}
                      <strong className="num">{String(sc.metrics.fixed_in_v1_1)}/{String(sc.metrics.paired_tests)}</strong>
                    </div>
                  )}
                  {sc.id === "scenario_4" && (
                    <div style={{ fontSize: 12, color: "var(--text-primary)", background: "var(--bg-subtle)", padding: "8px 10px", borderRadius: 6, marginBottom: 10 }}>
                      Routine Friction Fixed: <strong className="num">{String(sc.metrics.routine_friction_fixed)}</strong> •{" "}
                      <span style={{ color: "var(--sev-critical-fg)" }}>
                        Critical Regressions: <strong className="num">{String(sc.metrics.critical_regressions)}</strong>
                      </span>{" "}
                      • Gate: <strong>{String(sc.metrics.release_gate_v2_1).toUpperCase()}</strong>
                    </div>
                  )}

                  <p style={{ margin: "0 0 12px", fontSize: 12, color: "var(--text-muted)" }}>{sc.takeaway}</p>
                </div>
                <div>
                  <Link to={sc.route} className="btn btn-secondary btn-sm">
                    Inspect Live Evidence <ArrowRight size={13} />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
