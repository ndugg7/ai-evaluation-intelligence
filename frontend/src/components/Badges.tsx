import React from "react";

export function SeverityBadge({ severity }: { severity: string }) {
  const s = (severity || "low").toLowerCase();
  const cls =
    s === "critical"
      ? "badge-critical"
      : s === "high"
      ? "badge-high"
      : s === "medium"
      ? "badge-medium"
      : s === "none"
      ? "badge-ok"
      : "badge-low";
  return <span className={`badge ${cls}`}>{severity}</span>;
}

export function GateBadge({ status }: { status: string }) {
  const s = (status || "").toLowerCase();
  if (s === "approved" || s === "approved_monitoring" || s === "pass" || s === "passed" || s === "fixed") {
    return <span className="badge badge-ok">{status.replace(/_/g, " ")}</span>;
  }
  if (s === "blocked" || s === "failed_calibration" || s === "fail" || s === "failed_blocked" || s === "critical_regression" || s === "blocked_release") {
    return <span className="badge badge-critical">{status.replace(/_/g, " ")}</span>;
  }
  if (s === "conditional_monitoring" || s === "deadline_renegotiated" || s === "new_regression" || s === "unchanged_fail" || s === "requires_human_review") {
    return <span className="badge badge-warn">{status.replace(/_/g, " ")}</span>;
  }
  return <span className="badge badge-neutral">{status.replace(/_/g, " ")}</span>;
}
