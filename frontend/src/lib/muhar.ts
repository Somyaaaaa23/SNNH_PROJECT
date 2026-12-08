/**
 * Deterministic Muhar (seal) generator from a trace's record_hash.
 * Always drawn strictly in --ink (never a decision colour, never #000).
 */

import { scaleLinear } from "d3";
import { CSS_VARS } from "../tokens/tokens";

export interface RadialNotch {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  strokeWidth: number;
}

export interface MuharSpec {
  recordHash: string;
  shortDigest: string;
  strokeColor: typeof CSS_VARS.ink;
  outerRadius: number;
  innerRadius: number;
  ringSegments: number;
  notches: RadialNotch[];
  innerPolygonPoints: string;
  witnessDots: Array<{ cx: number; cy: number; r: number }>;
  crossAnglesDeg: number[];
}

function hashToBytes(recordHash: string): number[] {
  const normalized = recordHash.trim().toLowerCase();
  if (/^[0-9a-f]{16,}$/.test(normalized)) {
    const bytes: number[] = [];
    for (let i = 0; i + 1 < normalized.length; i += 2) {
      bytes.push(parseInt(normalized.slice(i, i + 2), 16));
    }
    while (bytes.length < 32) {
      bytes.push(bytes[bytes.length % normalized.length] ?? 0);
    }
    return bytes.slice(0, 32);
  }

  // Deterministic fallback for arbitrary non-hex test strings (FNV-1a expansion)
  const bytes: number[] = [];
  let h = 0x811c9dc5;
  for (let i = 0; i < 32; i += 1) {
    const ch = normalized.charCodeAt(i % Math.max(1, normalized.length)) || 42;
    h ^= ch + i;
    h = Math.imul(h, 0x01000193) >>> 0;
    bytes.push((h >>> ((i % 4) * 8)) & 0xff);
  }
  return bytes;
}

export function generateMuharSpec(recordHash: string): MuharSpec {
  const safeHash = recordHash || "0".repeat(64);
  const bytes = hashToBytes(safeHash);
  const cx = 64;
  const cy = 64;
  const outerRadius = 56;
  const innerRadius = 38;

  const notchScale = scaleLinear().domain([0, 255]).range([4, 12]);
  const radiusScale = scaleLinear().domain([0, 255]).range([12, 33]);

  const notchCount = 24;
  const notches: RadialNotch[] = [];
  for (let i = 0; i < notchCount; i += 1) {
    const b = bytes[i % bytes.length];
    const angle = (i / notchCount) * Math.PI * 2;
    const len = notchScale(b);
    const rStart = outerRadius - len;
    const rEnd = outerRadius;
    notches.push({
      x1: Number((cx + Math.cos(angle) * rStart).toFixed(2)),
      y1: Number((cy + Math.sin(angle) * rStart).toFixed(2)),
      x2: Number((cx + Math.cos(angle) * rEnd).toFixed(2)),
      y2: Number((cy + Math.sin(angle) * rEnd).toFixed(2)),
      strokeWidth: b % 3 === 0 ? 2.2 : 1.3,
    });
  }

  const vertices = 8 + (bytes[0] % 5); // 8..12 vertices
  const polygonCoords: string[] = [];
  for (let i = 0; i < vertices; i += 1) {
    const b = bytes[(i * 2 + 3) % bytes.length];
    const angle = (i / vertices) * Math.PI * 2 - Math.PI / 2;
    const r = radiusScale(b);
    const x = (cx + Math.cos(angle) * r).toFixed(2);
    const y = (cy + Math.sin(angle) * r).toFixed(2);
    polygonCoords.push(`${x},${y}`);
  }

  const witnessDots: Array<{ cx: number; cy: number; r: number }> = [];
  for (let i = 0; i < 6; i += 1) {
    const b = bytes[(i * 3 + 7) % bytes.length];
    const angle = (i / 6) * Math.PI * 2 + (bytes[1] / 255) * 0.5;
    const rPos = 22 + (b % 11);
    witnessDots.push({
      cx: Number((cx + Math.cos(angle) * rPos).toFixed(2)),
      cy: Number((cy + Math.sin(angle) * rPos).toFixed(2)),
      r: b % 2 === 0 ? 2.4 : 1.6,
    });
  }

  const crossAnglesDeg = [
    Math.round((bytes[2] / 255) * 180),
    Math.round((bytes[5] / 255) * 180),
  ];

  return {
    recordHash: safeHash,
    shortDigest: safeHash.slice(0, 12).toUpperCase(),
    strokeColor: CSS_VARS.ink,
    outerRadius,
    innerRadius,
    ringSegments: 12 + (bytes[4] % 6),
    notches,
    innerPolygonPoints: polygonCoords.join(" "),
    witnessDots,
    crossAnglesDeg,
  };
}
