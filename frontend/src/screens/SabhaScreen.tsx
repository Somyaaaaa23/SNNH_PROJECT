import { useMemo, useState } from "react";
import type { GraphPayload, SourceState, TraceBundle } from "../api/client";

interface SabhaScreenProps {
  bundle: TraceBundle | null;
  sources: SourceState[];
  graph: GraphPayload | null;
}

/**
 * Screen 3: The Sabha (council of sources) — reliability rings, conflict lines, and drift alerts.
 */
export function SabhaScreen({ bundle, sources, graph }: SabhaScreenProps) {
  const [selectedSignal, setSelectedSignal] = useState<string | null>(null);

  const seatLayout = useMemo(() => {
    const cx = 230;
    const cy = 180;
    const radius = 120;
    return sources.map((src, i) => {
      const angle = (i / Math.max(1, sources.length)) * Math.PI * 2 - Math.PI / 2;
      return {
        src,
        x: Number((cx + Math.cos(angle) * radius).toFixed(1)),
        y: Number((cy + Math.sin(angle) * radius).toFixed(1)),
      };
    });
  }, [sources]);

  const conflictPairs = useMemo(() => {
    if (!bundle) return [];
    const byId = new Map(bundle.trace.evidence.map((e) => [e.id, e.signal]));
    return bundle.trace.conflicts
      .map((c) => ({
        sigA: byId.get(c.items[0]),
        sigB: byId.get(c.items[1]),
        description: c.description,
      }))
      .filter((p) => p.sigA && p.sigB);
  }, [bundle]);

  const seatBySignal = new Map(seatLayout.map((s) => [s.src.signal, s]));
  const activeSeat =
    sources.find((s) => s.signal === selectedSignal) ?? sources[0] ?? null;

  return (
    <section className="panch-card" aria-label="Sabha council of sources">
      <div
        style={{
          paddingBottom: "14px",
          borderBottom: "1.5px solid var(--brown)",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          gap: "12px",
        }}
      >
        <div>
          <h2 style={{ fontSize: "1.65rem" }}>Sabha · Council of Sources</h2>
          <p className="panch-muted" style={{ margin: "2px 0 0", fontSize: "0.94rem" }}>
            Ring thickness reflects learned Beta reliability; dashed crimson lines show conflicts in the active trace.
          </p>
        </div>
        {graph && (
          <span className="panch-badge panch-badge--olive">
            Evidence Graph: {graph.nodes.length} nodes · {graph.edges.length} edges
          </span>
        )}
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
          gap: "20px",
          paddingTop: "18px",
          alignItems: "start",
        }}
      >
        <div
          style={{
            background: "var(--parchment)",
            border: "1.5px solid var(--brown)",
            borderRadius: "var(--radius)",
            padding: "10px",
          }}
        >
          <svg
            viewBox="0 0 460 360"
            width="100%"
            role="img"
            aria-label="Sabha circular council of evidence sources"
          >
            {/* Conflict edges */}
            {conflictPairs.map((pair, idx) => {
              const a = pair.sigA ? seatBySignal.get(pair.sigA) : undefined;
              const b = pair.sigB ? seatBySignal.get(pair.sigB) : undefined;
              if (!a || !b) return null;
              return (
                <line
                  key={idx}
                  x1={a.x}
                  y1={a.y}
                  x2={b.x}
                  y2={b.y}
                  stroke="var(--hold)"
                  strokeWidth={2.5}
                  strokeDasharray="6 4"
                />
              );
            })}

            {/* Center release node */}
            <circle
              cx={230}
              cy={180}
              r={36}
              fill="var(--blush)"
              stroke="var(--brown-deep)"
              strokeWidth={2}
            />
            <text
              x={230}
              y={177}
              textAnchor="middle"
              fill="var(--olive-deep)"
              fontSize="12"
              fontWeight="700"
              fontFamily="var(--font-display)"
            >
              RELEASE
            </text>
            <text
              x={230}
              y={194}
              textAnchor="middle"
              fill="var(--ink)"
              fontSize="10"
              fontFamily="var(--font-mono)"
            >
              {bundle?.trace.trace_id ?? "—"}
            </text>

            {/* Source seats */}
            {seatLayout.map(({ src, x, y }) => {
              const ringWidth = 2 + src.reliability * 8;
              const isSelected = activeSeat?.signal === src.signal;
              return (
                <g
                  key={src.signal}
                  style={{ cursor: "pointer" }}
                  onClick={() => setSelectedSignal(src.signal)}
                >
                  <circle
                    cx={x}
                    cy={y}
                    r={28}
                    fill={isSelected ? "var(--blush)" : "var(--ivory)"}
                    stroke={src.drift_alert ? "var(--hold)" : "var(--olive)"}
                    strokeWidth={ringWidth}
                  />
                  <text
                    x={x}
                    y={y + 4}
                    textAnchor="middle"
                    fill="var(--brown-deep)"
                    fontSize="11"
                    fontWeight="700"
                    fontFamily="var(--font-mono)"
                  >
                    {src.reliability.toFixed(2)}
                  </text>
                  <text
                    x={x}
                    y={y + 44}
                    textAnchor="middle"
                    fill="var(--olive-deep)"
                    fontSize="11"
                    fontWeight="700"
                    fontFamily="var(--font-body)"
                  >
                    {src.signal}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          <h3 style={{ fontSize: "1.2rem" }}>Source Reliability & Drift Ledger</h3>
          {activeSeat && (
            <div
              style={{
                border: "1.5px solid var(--brown)",
                borderRadius: "var(--radius)",
                padding: "14px",
                backgroundColor: "var(--parchment)",
                display: "flex",
                flexDirection: "column",
                gap: "6px",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <strong className="panch-display" style={{ fontSize: "1.25rem" }}>
                  {activeSeat.signal}
                </strong>
                {activeSeat.drift_alert ? (
                  <span className="panch-badge panch-badge--blush">
                    <span className="panch-swatch panch-swatch--hold" />
                    DRIFT ALERT
                  </span>
                ) : (
                  <span className="panch-badge panch-badge--olive">NOMINAL</span>
                )}
              </div>
              <div className="panch-mono" style={{ fontSize: "0.84rem" }}>
                Effective reliability: <strong>{activeSeat.reliability.toFixed(4)}</strong> · Beta(α=
                {activeSeat.alpha.toFixed(2)}, β={activeSeat.beta.toFixed(2)})
              </div>
              <div className="panch-mono" style={{ fontSize: "0.84rem" }}>
                Outcomes observed: {activeSeat.total_outcomes} · Blame count: {activeSeat.blame_count}
                {activeSeat.rolling_agreement !== null
                  ? ` · Rolling agreement: ${(activeSeat.rolling_agreement * 100).toFixed(0)}%`
                  : ""}
              </div>
            </div>
          )}

          <table className="panch-table">
            <thead>
              <tr>
                <th>Source</th>
                <th>Reliability</th>
                <th>Outcomes</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {sources.map((s) => (
                <tr
                  key={s.signal}
                  style={{
                    cursor: "pointer",
                    backgroundColor:
                      activeSeat?.signal === s.signal ? "var(--blush)" : "transparent",
                  }}
                  onClick={() => setSelectedSignal(s.signal)}
                >
                  <td className="panch-mono">{s.signal}</td>
                  <td className="panch-mono">{s.reliability.toFixed(3)}</td>
                  <td className="panch-mono">{s.total_outcomes}</td>
                  <td className="panch-mono">
                    {s.drift_alert ? "DRIFT" : "OK"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
