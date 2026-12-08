import { motion, useReducedMotion } from "framer-motion";
import type { EvidenceItem } from "../api/client";

interface RecordClauseProps {
  index: number;
  item: EvidenceItem;
  highlighted?: boolean;
  onHover?: (id: string | null) => void;
}

function formatSignalValues(value: Record<string, unknown>): string {
  return Object.entries(value)
    .map(([k, v]) => `${k}=${String(v)}`)
    .join(" · ");
}

/**
 * Numbered Panchnama witness clause bound directly to an AuditTraceRecord EvidenceItem.
 */
export function RecordClause({
  index,
  item,
  highlighted = false,
  onHover,
}: RecordClauseProps) {
  const prefersReducedMotion = useReducedMotion();

  return (
    <motion.li
      className={`panch-clause panch-clause--${item.direction}`}
      initial={prefersReducedMotion ? false : { x: -8 }}
      animate={{ x: 0 }}
      transition={
        prefersReducedMotion
          ? { duration: 0 }
          : { duration: 0.16, delay: Math.min(index * 0.04, 0.35) }
      }
      onMouseEnter={() => onHover?.(item.id)}
      onMouseLeave={() => onHover?.(null)}
      style={{
        listStyle: "none",
        backgroundColor: highlighted ? "var(--blush)" : "var(--parchment)",
        outline: highlighted ? "2px solid var(--olive-deep)" : "none",
      }}
    >
      <div className="panch-clause-num">§{index + 1}</div>
      <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "8px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
            <strong className="panch-display" style={{ fontSize: "1.12rem" }}>
              {item.signal}
            </strong>
            <span className="panch-badge">
              <span
                className={`panch-swatch ${
                  item.direction === "safe"
                    ? "panch-swatch--ship"
                    : item.direction === "risky"
                    ? "panch-swatch--hold"
                    : "panch-swatch--canary"
                }`}
              />
              {item.direction.toUpperCase()}
            </span>
            {item.provenance.synthetic && (
              <span className="panch-badge panch-badge--blush">SYNTHETIC</span>
            )}
            {item.provenance.degraded && (
              <span className="panch-badge">
                <span className="panch-swatch panch-swatch--hold" />
                DEGRADED INJECTION
              </span>
            )}
          </div>
          <div className="panch-mono" style={{ fontSize: "0.82rem" }}>
            {item.id} · rel: {item.reliability.toFixed(2)} · contrib:{" "}
            {item.contribution >= 0
              ? `+${item.contribution.toFixed(4)}`
              : item.contribution.toFixed(4)}
          </div>
        </div>

        <div className="panch-mono" style={{ fontSize: "0.83rem" }}>
          {formatSignalValues(item.value)}
        </div>

        <div className="panch-mono panch-muted" style={{ fontSize: "0.76rem" }}>
          provenance: {item.provenance.source} · fetched_at: {item.provenance.fetched_at}
          {item.provenance.run_id ? ` · run_id: ${item.provenance.run_id}` : ""}
        </div>
      </div>
    </motion.li>
  );
}
