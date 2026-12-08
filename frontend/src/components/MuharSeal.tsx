import { motion, useReducedMotion } from "framer-motion";
import { useMemo } from "react";
import { generateMuharSpec } from "../lib/muhar";

interface MuharSealProps {
  recordHash: string;
  size?: number;
}

/**
 * Deterministic Muhar (witness seal) rendered strictly in --ink.
 */
export function MuharSeal({ recordHash, size = 128 }: MuharSealProps) {
  const prefersReducedMotion = useReducedMotion();
  const spec = useMemo(() => generateMuharSpec(recordHash), [recordHash]);

  return (
    <figure
      style={{
        margin: 0,
        display: "inline-flex",
        flexDirection: "column",
        alignItems: "center",
        gap: "6px",
      }}
    >
      <motion.svg
        width={size}
        height={size}
        viewBox="0 0 128 128"
        role="img"
        aria-label={`Muhar seal for record hash ${spec.shortDigest}`}
        initial={prefersReducedMotion ? false : { scale: 1.08, rotate: -6 }}
        animate={{ scale: 1, rotate: 0 }}
        transition={
          prefersReducedMotion
            ? { duration: 0 }
            : { type: "spring", stiffness: 280, damping: 22 }
        }
      >
        <circle
          cx={64}
          cy={64}
          r={spec.outerRadius}
          fill="var(--parchment)"
          stroke={spec.strokeColor}
          strokeWidth={2.5}
        />
        <circle
          cx={64}
          cy={64}
          r={spec.innerRadius}
          fill="none"
          stroke={spec.strokeColor}
          strokeWidth={1.8}
          strokeDasharray="4 3"
        />

        {spec.notches.map((n, idx) => (
          <line
            key={idx}
            x1={n.x1}
            y1={n.y1}
            x2={n.x2}
            y2={n.y2}
            stroke={spec.strokeColor}
            strokeWidth={n.strokeWidth}
            strokeLinecap="square"
          />
        ))}

        {spec.crossAnglesDeg.map((deg, idx) => (
          <line
            key={idx}
            x1={64}
            y1={36}
            x2={64}
            y2={92}
            stroke={spec.strokeColor}
            strokeWidth={1.2}
            transform={`rotate(${deg} 64 64)`}
          />
        ))}

        <polygon
          points={spec.innerPolygonPoints}
          fill="none"
          stroke={spec.strokeColor}
          strokeWidth={2}
          strokeLinejoin="miter"
        />

        {spec.witnessDots.map((dot, idx) => (
          <circle
            key={idx}
            cx={dot.cx}
            cy={dot.cy}
            r={dot.r}
            fill={spec.strokeColor}
          />
        ))}

        <circle cx={64} cy={64} r={4.5} fill={spec.strokeColor} />
      </motion.svg>
      <figcaption className="panch-mono" style={{ fontSize: "0.75rem" }}>
        MUHAR · {spec.shortDigest}
      </figcaption>
    </figure>
  );
}
