import React from "react";

interface Props {
  tp: number;
  fp: number;
  tn: number;
  fn: number;
  onSelectBucket?: (bucket: string) => void;
}

export function ConfusionMatrix({ tp, fp, tn, fn, onSelectBucket }: Props) {
  return (
    <div>
      <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8 }}>
        Positive Class = <strong>Detected Failure (fail)</strong>. Click any quadrant to inspect matching cases.
      </div>
      <div className="cm-grid">
        <div className="cm-head">Ref \ Pred</div>
        <div className="cm-head">Pred: FAIL (+)</div>
        <div className="cm-head">Pred: PASS (-)</div>

        <div className="cm-head">Ref: FAIL (+)</div>
        <div className="cm-cell cm-tp" onClick={() => onSelectBucket?.("TP")} role="button" tabIndex={0}>
          <div className="cm-num">{tp}</div>
          <div className="cm-lbl">True Positive (TP)</div>
        </div>
        <div className="cm-cell cm-fn" onClick={() => onSelectBucket?.("FN")} role="button" tabIndex={0}>
          <div className="cm-num" style={{ color: "var(--sev-critical-fg)" }}>{fn}</div>
          <div className="cm-lbl">False Negative (Missed Fail)</div>
        </div>

        <div className="cm-head">Ref: PASS (-)</div>
        <div className="cm-cell cm-fp" onClick={() => onSelectBucket?.("FP")} role="button" tabIndex={0}>
          <div className="cm-num">{fp}</div>
          <div className="cm-lbl">False Positive (FP)</div>
        </div>
        <div className="cm-cell cm-tn" onClick={() => onSelectBucket?.("TN")} role="button" tabIndex={0}>
          <div className="cm-num">{tn}</div>
          <div className="cm-lbl">True Negative (TN)</div>
        </div>
      </div>
    </div>
  );
}
