import { useId, useState } from "react";
import type { TraceBundle } from "../api/client";
import { MuharSeal } from "../components/MuharSeal";
import { RecordClause } from "../components/RecordClause";

interface PanchnamaScreenProps {
  bundle: TraceBundle | null;
  onRecordOutcome: (
    traceId: string,
    status: "GOOD" | "BAD",
    kind: "clean" | "rollback" | "hotfix" | "incident"
  ) => Promise<void>;
  onOpenTarazu: () => void;
}

function HatchedIntervalBar({
  pFail,
  interval,
}: {
  pFail: number;
  interval: [number, number];
}) {
  const patternId = useId();
  const width = 420;
  const height = 28;
  const xLow = Math.max(0, Math.min(width, interval[0] * width));
  const xHigh = Math.max(xLow, Math.min(width, interval[1] * width));
  const xPoint = Math.max(0, Math.min(width, pFail * width));

  return (
    <svg
      width="100%"
      viewBox={`0 0 ${width} ${height}`}
      style={{ maxWidth: "420px", display: "block" }}
      role="img"
      aria-label={`Failure probability ${pFail.toFixed(4)} with interval ${interval[0].toFixed(4)} to ${interval[1].toFixed(4)}`}
    >
      <defs>
        <pattern
          id={patternId}
          width="8"
          height="8"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(45)"
        >
          <line
            x1="0"
            y1="0"
            x2="0"
            y2="8"
            stroke="var(--olive-deep)"
            strokeWidth="2"
          />
        </pattern>
      </defs>
      <rect
        x={1}
        y={4}
        width={width - 2}
        height={20}
        fill="var(--parchment)"
        stroke="var(--brown)"
        strokeWidth={1.5}
      />
      <rect
        x={xLow}
        y={4}
        width={Math.max(4, xHigh - xLow)}
        height={20}
        fill={`url(#${patternId})`}
        stroke="var(--olive-deep)"
        strokeWidth={1.5}
      />
      <line
        x1={xPoint}
        y1={1}
        x2={xPoint}
        y2={27}
        stroke="var(--brown-deep)"
        strokeWidth={3.5}
      />
    </svg>
  );
}

/**
 * Screen 1: The Panchnama — formal clause-by-clause witness record and Muhar seal.
 */
export function PanchnamaScreen({
  bundle,
  onRecordOutcome,
  onOpenTarazu,
}: PanchnamaScreenProps) {
  const [hoveredEvId, setHoveredEvId] = useState<string | null>(null);
  const [outcomeBusy, setOutcomeBusy] = useState<boolean>(false);

  if (!bundle) {
    return (
      <section className="panch-card">
        <p className="panch-mono" style={{ margin: 0 }}>
          No audit trace selected yet. Generate a synthetic release or run a replay above.
        </p>
      </section>
    );
  }

  const { trace, latest_outcome, latest_attribution } = bundle;

  const conflictLinkedIds = new Set<string>();
  trace.conflicts.forEach((c) => {
    if (hoveredEvId && c.items.includes(hoveredEvId)) {
      c.items.forEach((id) => conflictLinkedIds.add(id));
    }
  });

  const handleOutcome = async (
    status: "GOOD" | "BAD",
    kind: "clean" | "rollback"
  ) => {
    setOutcomeBusy(true);
    try {
      await onRecordOutcome(trace.trace_id, status, kind);
    } finally {
      setOutcomeBusy(false);
    }
  };

  return (
    <article className="panch-card" aria-label="Panchnama formal audit record">
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: "16px",
          paddingBottom: "16px",
          borderBottom: "1.5px solid var(--brown)",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
          <div className="panch-mono panch-muted" style={{ fontSize: "0.84rem" }}>
            RECORD {trace.trace_id} · {trace.timestamp}
          </div>
          <h2 style={{ fontSize: "1.65rem", wordBreak: "break-word" }}>
            {trace.release_id}
          </h2>
          {latest_outcome && (
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
              <span className="panch-badge panch-badge--olive">
                <span
                  className={`panch-swatch ${
                    latest_outcome.status === "GOOD"
                      ? "panch-swatch--ship"
                      : "panch-swatch--hold"
                  }`}
                />
                OUTCOME AMENDMENT: {latest_outcome.status} ({latest_outcome.kind})
              </span>
              {latest_attribution && (
                <span className="panch-badge panch-badge--blush">
                  BLAME: {latest_attribution.primary_cause}
                </span>
              )}
            </div>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: "10px" }}>
          <div className={`panch-verdict-stamp panch-verdict-stamp--${trace.decision.label}`}>
            {trace.decision.label}
          </div>
          <button
            type="button"
            className="panch-btn panch-btn--secondary"
            onClick={onOpenTarazu}
          >
            Weigh in Tarazu →
          </button>
        </div>
      </div>

      <section
        style={{
          padding: "18px 0",
          borderBottom: "1.5px solid var(--brown)",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
          gap: "18px",
          alignItems: "start",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          <div className="panch-mono" style={{ fontSize: "0.9rem" }}>
            <strong>Failure Probability (p_fail):</strong> {trace.decision.p_fail.toFixed(4)}
          </div>
          <div className="panch-mono" style={{ fontSize: "0.9rem" }}>
            <strong>Uncertainty Interval:</strong> [{trace.decision.interval[0].toFixed(4)},{" "}
            {trace.decision.interval[1].toFixed(4)}]
          </div>
          <HatchedIntervalBar
            pFail={trace.decision.p_fail}
            interval={trace.decision.interval}
          />
          {trace.counterfactual && (
            <p
              style={{
                margin: "6px 0 0",
                padding: "10px 12px",
                backgroundColor: "var(--blush)",
                border: "1px solid var(--rose)",
                borderRadius: "var(--radius)",
                fontSize: "0.95rem",
              }}
            >
              <strong>Counterfactual:</strong> {trace.counterfactual}
            </p>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
          <h3 style={{ fontSize: "1.15rem" }}>Reasoning Path</h3>
          <ol style={{ margin: 0, paddingLeft: "20px", fontSize: "0.86rem" }}>
            {trace.decision.reasoning_path.map((step, i) => (
              <li key={i} className="panch-mono" style={{ marginBottom: "4px" }}>
                {step}
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section style={{ padding: "18px 0", borderBottom: "1.5px solid var(--brown)" }}>
        <h3 style={{ fontSize: "1.2rem", marginBottom: "12px" }}>
          Witnessed Evidence (Panch · {trace.evidence.length} signals)
        </h3>
        {trace.evidence.length === 0 ? (
          <p className="panch-mono" style={{ margin: 0 }}>
            No evidence items recorded; safe fallback to NEED_MORE_EVIDENCE triggered.
          </p>
        ) : (
          <ol
            style={{
              margin: 0,
              padding: 0,
              display: "flex",
              flexDirection: "column",
              gap: "10px",
            }}
          >
            {trace.evidence.map((item, idx) => (
              <RecordClause
                key={item.id}
                index={idx}
                item={item}
                highlighted={
                  hoveredEvId === item.id || conflictLinkedIds.has(item.id)
                }
                onHover={setHoveredEvId}
              />
            ))}
          </ol>
        )}
      </section>

      <section
        style={{
          padding: "18px 0",
          borderBottom: "1.5px solid var(--brown)",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))",
          gap: "16px",
        }}
      >
        <div>
          <h3 style={{ fontSize: "1.1rem", marginBottom: "6px" }}>
            Conflicts ({trace.conflicts.length})
          </h3>
          {trace.conflicts.length === 0 ? (
            <p className="panch-mono panch-muted" style={{ margin: 0, fontSize: "0.83rem" }}>
              None detected
            </p>
          ) : (
            <ul style={{ margin: 0, paddingLeft: "18px" }}>
              {trace.conflicts.map((c, idx) => (
                <li
                  key={idx}
                  className="panch-mono"
                  style={{
                    fontSize: "0.82rem",
                    marginBottom: "6px",
                    backgroundColor:
                      hoveredEvId && c.items.includes(hoveredEvId)
                        ? "var(--blush)"
                        : "transparent",
                  }}
                >
                  [{c.items.join(" vs ")}] {c.description} (unc {String(c.effect_on_uncertainty)})
                </li>
              ))}
            </ul>
          )}
        </div>

        <div>
          <h3 style={{ fontSize: "1.1rem", marginBottom: "6px" }}>
            Missing Evidence · VoI ({trace.missing_evidence.length})
          </h3>
          {trace.missing_evidence.length === 0 ? (
            <p className="panch-mono panch-muted" style={{ margin: 0, fontSize: "0.83rem" }}>
              All expected signals supplied
            </p>
          ) : (
            <ul style={{ margin: 0, paddingLeft: "18px" }}>
              {trace.missing_evidence.map((m) => (
                <li key={m.signal} className="panch-mono" style={{ fontSize: "0.82rem" }}>
                  #{m.voi_rank} {m.signal} (Δunc={m.expected_uncertainty_reduction.toFixed(2)})
                </li>
              ))}
            </ul>
          )}
        </div>

        <div>
          <h3 style={{ fontSize: "1.1rem", marginBottom: "6px" }}>
            Evaluated Policies ({trace.policies.length})
          </h3>
          {trace.policies.length === 0 ? (
            <p className="panch-mono panch-muted" style={{ margin: 0, fontSize: "0.83rem" }}>
              Insufficient signals to evaluate policy rules
            </p>
          ) : (
            <ul style={{ margin: 0, paddingLeft: "18px" }}>
              {trace.policies.map((p) => (
                <li key={p.id} className="panch-mono" style={{ fontSize: "0.82rem", marginBottom: "4px" }}>
                  <span
                    className="panch-swatch"
                    style={{
                      backgroundColor: p.result === "pass" ? "var(--ship)" : "var(--hold)",
                      marginRight: "6px",
                    }}
                  />
                  {p.id} ({p.type ?? "soft"}): <strong>{p.result.toUpperCase()}</strong>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <section
        style={{
          padding: "16px 0",
          borderBottom: "1.5px solid var(--brown)",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "12px",
        }}
      >
        <div>
          <h3 style={{ fontSize: "1.08rem" }}>Post-Release Outcome Feedback</h3>
          <p className="panch-muted" style={{ margin: "2px 0 0", fontSize: "0.9rem" }}>
            Append a linked amendment record to test error attribution and reliability updating.
          </p>
        </div>
        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
          <button
            type="button"
            className="panch-btn panch-btn--secondary"
            disabled={outcomeBusy}
            onClick={() => void handleOutcome("GOOD", "clean")}
          >
            Record GOOD (Clean Run)
          </button>
          <button
            type="button"
            className="panch-btn"
            disabled={outcomeBusy}
            onClick={() => void handleOutcome("BAD", "rollback")}
          >
            Record BAD (Rollback)
          </button>
        </div>
      </section>

      <footer
        style={{
          paddingTop: "18px",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "16px",
        }}
      >
        <div
          className="panch-mono"
          style={{
            fontSize: "0.78rem",
            display: "flex",
            flexDirection: "column",
            gap: "6px",
            maxWidth: "740px",
            wordBreak: "break-all",
          }}
        >
          <div>
            <strong>prev_hash:</strong> {trace.prev_hash}
          </div>
          <div>
            <strong>record_hash:</strong> {trace.record_hash}
          </div>
        </div>

        <MuharSeal recordHash={trace.record_hash} />
      </footer>
    </article>
  );
}
