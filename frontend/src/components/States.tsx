import React from "react";

export function LoadingState({ label = "Loading evaluation data..." }: { label?: string }) {
  return (
    <div className="card" style={{ textAlign: "center", padding: "36px 20px", color: "var(--text-secondary)" }}>
      <div style={{ fontWeight: 600, marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Querying read-only synthetic evaluation SQLite store</div>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="callout callout-critical">
      <strong>Unable to load data:</strong> {message}
      {onRetry && (
        <div style={{ marginTop: 8 }}>
          <button className="btn btn-secondary btn-sm" onClick={onRetry}>
            Retry
          </button>
        </div>
      )}
    </div>
  );
}

export function EmptyState({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="card" style={{ textAlign: "center", padding: "32px 20px" }}>
      <div style={{ fontWeight: 600, color: "var(--text-primary)" }}>{title}</div>
      <div style={{ fontSize: 13, color: "var(--text-muted)", marginTop: 4 }}>{detail}</div>
    </div>
  );
}
