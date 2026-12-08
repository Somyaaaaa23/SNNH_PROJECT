import type {
  ChainVerification,
  EvalSummary,
  TraceBundle,
} from "../api/client";
import { MuharSeal } from "../components/MuharSeal";

interface BahiScreenProps {
  bundles: TraceBundle[];
  verification: ChainVerification | null;
  evalSummary: EvalSummary | null;
  onSelectTrace: (traceId: string) => void;
  onTamperTrace: (traceId: string) => Promise<void>;
  onResetSystem: () => Promise<void>;
}

function fmtMetric(val: number | null): string {
  return val === null ? "—" : val.toFixed(4);
}

function fmtPct(val: number | null): string {
  return val === null ? "—" : `${(val * 100).toFixed(1)}%`;
}

/**
 * Screen 4: The Bahi (ledger timeline) — chronological seal chain, tamper demo, and baseline eval.
 */
export function BahiScreen({
  bundles,
  verification,
  evalSummary,
  onSelectTrace,
  onTamperTrace,
  onResetSystem,
}: BahiScreenProps) {
  const brokenSeq = verification?.first_broken_seq ?? null;
  const brokenTraceId = verification?.first_broken_trace_id ?? null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <section className="panch-card" aria-label="Panchnama vs Static Baseline evaluation">
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "12px",
            paddingBottom: "12px",
            borderBottom: "1.5px solid var(--brown)",
          }}
        >
          <div>
            <h2 style={{ fontSize: "1.65rem" }}>Bahi · Ledger & Benchmark</h2>
            <p className="panch-muted" style={{ margin: "2px 0 0", fontSize: "0.94rem" }}>
              Every metric below is computed directly from stored resolved synthetic traces.
            </p>
          </div>
          <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
            {verification && (
              <span className="panch-badge">
                <span
                  className={`panch-swatch ${
                    verification.valid ? "panch-swatch--ship" : "panch-swatch--hold"
                  }`}
                />
                {verification.valid
                  ? `CHAIN VALID (${verification.checked_count} links)`
                  : `BROKEN AT ${brokenTraceId ?? `seq #${brokenSeq}`}`}
              </span>
            )}
            <button
              type="button"
              className="panch-btn panch-btn--secondary"
              onClick={() => void onResetSystem()}
            >
              Reset Demo Store
            </button>
          </div>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))",
            gap: "12px",
            paddingTop: "14px",
          }}
        >
          <div className="panch-badge" style={{ flexDirection: "column", alignItems: "flex-start", padding: "10px 12px" }}>
            <span className="panch-muted">Resolved / Total</span>
            <strong style={{ fontSize: "1.1rem" }}>
              {evalSummary ? `${evalSummary.resolved_count} / ${evalSummary.total_traces}` : "—"}
            </strong>
          </div>
          <div className="panch-badge" style={{ flexDirection: "column", alignItems: "flex-start", padding: "10px 12px" }}>
            <span className="panch-muted">ECE / Brier Score</span>
            <strong style={{ fontSize: "1.1rem" }}>
              {evalSummary ? `${fmtMetric(evalSummary.ece)} / ${fmtMetric(evalSummary.brier)}` : "—"}
            </strong>
          </div>
          <div className="panch-badge" style={{ flexDirection: "column", alignItems: "flex-start", padding: "10px 12px" }}>
            <span className="panch-muted">Panchnama Catch / False Hold</span>
            <strong style={{ fontSize: "1.1rem" }}>
              {evalSummary
                ? `${fmtPct(evalSummary.panchnama_bad_catch_rate)} / ${fmtPct(evalSummary.panchnama_false_hold_rate)}`
                : "—"}
            </strong>
          </div>
          <div className="panch-badge" style={{ flexDirection: "column", alignItems: "flex-start", padding: "10px 12px" }}>
            <span className="panch-muted">Static Baseline Catch / False Hold</span>
            <strong style={{ fontSize: "1.1rem" }}>
              {evalSummary
                ? `${fmtPct(evalSummary.baseline_bad_catch_rate)} / ${fmtPct(evalSummary.baseline_false_hold_rate)}`
                : "—"}
            </strong>
          </div>
        </div>
      </section>

      <section className="panch-card" aria-label="Bahi hash-chained ledger timeline">
        <h3 style={{ fontSize: "1.25rem", marginBottom: "12px" }}>
          Seal Chain & Outcome Ledger ({bundles.length} releases)
        </h3>
        {bundles.length === 0 ? (
          <p className="panch-mono" style={{ margin: 0 }}>
            No traces stored yet. Run a synthetic replay to populate the Bahi ledger.
          </p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
            {bundles.map((b) => {
              const t = b.trace;
              const isTamperedLink =
                verification &&
                !verification.valid &&
                brokenTraceId === t.trace_id;
              return (
                <div
                  key={t.trace_id}
                  style={{
                    border: isTamperedLink
                      ? "2px solid var(--hold)"
                      : "1.5px solid var(--brown)",
                    borderRadius: "var(--radius)",
                    backgroundColor: isTamperedLink
                      ? "var(--blush)"
                      : "var(--parchment)",
                    padding: "12px 16px",
                    display: "flex",
                    flexWrap: "wrap",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "12px",
                  }}
                >
                  <div style={{ display: "flex", flexDirection: "column", gap: "4px", maxWidth: "660px" }}>
                    <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
                      <strong className="panch-mono">{t.trace_id}</strong>
                      <span className="panch-badge">{t.decision.label}</span>
                      <span className="panch-mono" style={{ fontSize: "0.82rem" }}>
                        p_fail={t.decision.p_fail.toFixed(3)}
                      </span>
                      {b.latest_outcome && (
                        <span className="panch-badge panch-badge--olive">
                          <span
                            className={`panch-swatch ${
                              b.latest_outcome.status === "GOOD"
                                ? "panch-swatch--ship"
                                : "panch-swatch--hold"
                            }`}
                          />
                          {b.latest_outcome.status} ({b.latest_outcome.kind})
                        </span>
                      )}
                      {b.latest_attribution && (
                        <span className="panch-badge panch-badge--blush">
                          Suspect #1: {b.latest_attribution.primary_cause}
                        </span>
                      )}
                      {isTamperedLink && (
                        <span className="panch-badge">
                          <span className="panch-swatch panch-swatch--hold" />
                          TAMPER DETECTED ({verification?.reason})
                        </span>
                      )}
                    </div>
                    <div className="panch-muted" style={{ fontSize: "0.92rem" }}>
                      {t.release_id}
                    </div>
                    <div className="panch-mono panch-muted" style={{ fontSize: "0.75rem" }}>
                      hash: {t.record_hash.slice(0, 24)}…
                    </div>
                  </div>

                  <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                    <button
                      type="button"
                      className="panch-btn panch-btn--secondary"
                      onClick={() => onSelectTrace(t.trace_id)}
                    >
                      Open Record
                    </button>
                    <button
                      type="button"
                      className="panch-btn"
                      onClick={() => void onTamperTrace(t.trace_id)}
                    >
                      Tamper Demo
                    </button>
                    <MuharSeal recordHash={t.record_hash} size={64} />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
