import { scaleLinear } from "d3";
import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import type { TraceBundle } from "../api/client";
import {
  findSmallestFlipItem,
  recomputeFromWeights,
} from "../lib/counterfactual";

interface TarazuScreenProps {
  bundle: TraceBundle | null;
}

/**
 * Screen 2: The Tarazu (the scale) — interactive counterfactual evidence weighing.
 */
export function TarazuScreen({ bundle }: TarazuScreenProps) {
  const prefersReducedMotion = useReducedMotion();
  const [multipliers, setMultipliers] = useState<Record<string, number>>({});
  const [highlightedId, setHighlightedId] = useState<string | null>(null);

  useEffect(() => {
    setMultipliers({});
    setHighlightedId(null);
  }, [bundle?.trace.trace_id]);

  const trace = bundle?.trace ?? null;

  const live = useMemo(() => {
    if (!trace) return null;
    return recomputeFromWeights(trace, multipliers);
  }, [trace, multipliers]);

  if (!trace || !live) {
    return (
      <section className="panch-card">
        <p className="panch-mono" style={{ margin: 0 }}>
          No trace loaded for Tarazu. Generate a release trace first.
        </p>
      </section>
    );
  }

  const angleScale = scaleLinear().domain([-2.5, 2.5]).range([-16, 16]).clamp(true);
  const netBalance = live.riskyWeight - live.safeWeight;
  const beamAngle = angleScale(netBalance);

  const handleSmallestFlip = () => {
    const flipper = findSmallestFlipItem(trace);
    if (flipper) {
      setHighlightedId(flipper.id);
      setMultipliers((prev) => ({
        ...prev,
        [flipper.id]: (prev[flipper.id] ?? 1) === 0 ? 1 : 0,
      }));
    }
  };

  return (
    <section className="panch-card" aria-label="Tarazu interactive counterfactual scale">
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "12px",
          paddingBottom: "14px",
          borderBottom: "1.5px solid var(--brown)",
        }}
      >
        <div>
          <h2 style={{ fontSize: "1.65rem" }}>Tarazu · The Scale</h2>
          <p className="panch-muted" style={{ margin: "2px 0 0", fontSize: "0.94rem" }}>
            Toggle or re-weight witnesses for <strong>{trace.release_id}</strong> to test instant counterfactuals.
          </p>
        </div>

        <div style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}>
          <div className={`panch-verdict-stamp panch-verdict-stamp--${live.label}`}>
            {live.label}
          </div>
          <button
            type="button"
            className="panch-btn"
            onClick={handleSmallestFlip}
          >
            Smallest Flip
          </button>
          <button
            type="button"
            className="panch-btn panch-btn--secondary"
            onClick={() => {
              setMultipliers({});
              setHighlightedId(null);
            }}
          >
            Reset Weights
          </button>
        </div>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
          gap: "20px",
          paddingTop: "18px",
          alignItems: "center",
        }}
      >
        <div
          style={{
            background: "var(--parchment)",
            border: "1.5px solid var(--brown)",
            borderRadius: "var(--radius)",
            padding: "14px",
          }}
        >
          <svg
            viewBox="0 0 420 230"
            width="100%"
            role="img"
            aria-label={`Balance beam tilted ${beamAngle.toFixed(1)} degrees; safe weight ${live.safeWeight}, risky weight ${live.riskyWeight}`}
          >
            {/* Fulcrum */}
            <polygon
              points="192,205 228,205 210,165"
              fill="var(--brown)"
              stroke="var(--brown-deep)"
              strokeWidth={2}
            />
            <line
              x1={210}
              y1={42}
              x2={210}
              y2={170}
              stroke="var(--brown-deep)"
              strokeWidth={3}
            />

            {/* Tilting Beam */}
            <motion.g
              animate={{ rotate: beamAngle }}
              transition={
                prefersReducedMotion
                  ? { duration: 0 }
                  : { type: "spring", stiffness: 160, damping: 16 }
              }
              style={{ originX: "210px", originY: "58px" }}
            >
              <line
                x1={60}
                y1={58}
                x2={360}
                y2={58}
                stroke="var(--olive-deep)"
                strokeWidth={5}
                strokeLinecap="round"
              />
              {/* Safe pan (left) */}
              <line x1={60} y1={58} x2={40} y2={122} stroke="var(--brown)" strokeWidth={1.6} />
              <line x1={60} y1={58} x2={80} y2={122} stroke="var(--brown)" strokeWidth={1.6} />
              <rect
                x={25}
                y={122}
                width={70}
                height={14}
                rx={3}
                fill="var(--ship)"
                stroke="var(--brown-deep)"
                strokeWidth={1.5}
              />
              <circle
                cx={60}
                cy={112}
                r={Math.min(26, 8 + live.safeWeight * 10)}
                fill="var(--olive-soft)"
                stroke="var(--ship)"
                strokeWidth={2}
              />

              {/* Risky pan (right) */}
              <line x1={360} y1={58} x2={340} y2={122} stroke="var(--brown)" strokeWidth={1.6} />
              <line x1={360} y1={58} x2={380} y2={122} stroke="var(--brown)" strokeWidth={1.6} />
              <rect
                x={325}
                y={122}
                width={70}
                height={14}
                rx={3}
                fill="var(--hold)"
                stroke="var(--brown-deep)"
                strokeWidth={1.5}
              />
              <circle
                cx={360}
                cy={112}
                r={Math.min(26, 8 + live.riskyWeight * 10)}
                fill="var(--blush)"
                stroke="var(--hold)"
                strokeWidth={2}
              />
            </motion.g>

            <text
              x={60}
              y={178}
              textAnchor="middle"
              fill="var(--ship)"
              fontSize="12"
              fontFamily="var(--font-mono)"
            >
              SAFE ({live.safeWeight.toFixed(2)})
            </text>
            <text
              x={360}
              y={178}
              textAnchor="middle"
              fill="var(--hold)"
              fontSize="12"
              fontFamily="var(--font-mono)"
            >
              RISKY ({live.riskyWeight.toFixed(2)})
            </text>
          </svg>

          <div
            className="panch-mono"
            style={{
              display: "flex",
              justifyContent: "space-between",
              fontSize: "0.85rem",
              marginTop: "6px",
            }}
          >
            <span>p_fail: <strong>{live.pFail.toFixed(4)}</strong></span>
            <span>interval: [{live.interval[0].toFixed(2)}, {live.interval[1].toFixed(2)}]</span>
            <span>active: {live.activeCount}/{trace.evidence.length}</span>
          </div>
          {trace.counterfactual && (
            <p className="panch-muted" style={{ margin: "10px 0 0", fontSize: "0.9rem" }}>
              <strong>API Counterfactual:</strong> {trace.counterfactual}
            </p>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
          <h3 style={{ fontSize: "1.15rem" }}>Adjust Evidence Weights</h3>
          {trace.evidence.map((item) => {
            const mult = multipliers[item.id] ?? 1;
            const scaled = item.contribution * mult;
            const isHighlighted = highlightedId === item.id;
            return (
              <div
                key={item.id}
                style={{
                  border: "1.5px solid var(--brown)",
                  borderRadius: "var(--radius)",
                  padding: "10px 12px",
                  backgroundColor: isHighlighted ? "var(--blush)" : "var(--parchment)",
                  display: "flex",
                  flexDirection: "column",
                  gap: "6px",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "8px",
                  }}
                >
                  <span className="panch-display" style={{ fontWeight: 700, fontSize: "1.05rem" }}>
                    {item.signal} ({item.direction})
                  </span>
                  <span className="panch-mono" style={{ fontSize: "0.82rem" }}>
                    {scaled >= 0 ? `+${scaled.toFixed(3)}` : scaled.toFixed(3)}
                  </span>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                  <input
                    type="range"
                    min={0}
                    max={2}
                    step={0.25}
                    value={mult}
                    aria-label={`Weight multiplier for ${item.signal}`}
                    onChange={(e) =>
                      setMultipliers((prev) => ({
                        ...prev,
                        [item.id]: Number(e.target.value),
                      }))
                    }
                    style={{ flex: 1 }}
                  />
                  <span className="panch-mono" style={{ fontSize: "0.8rem", width: "44px" }}>
                    {mult.toFixed(2)}×
                  </span>
                  <button
                    type="button"
                    className="panch-btn panch-btn--secondary"
                    style={{ padding: "4px 10px", fontSize: "0.82rem" }}
                    onClick={() =>
                      setMultipliers((prev) => ({
                        ...prev,
                        [item.id]: (prev[item.id] ?? 1) === 0 ? 1 : 0,
                      }))
                    }
                  >
                    {mult === 0 ? "Restore" : "Remove"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
