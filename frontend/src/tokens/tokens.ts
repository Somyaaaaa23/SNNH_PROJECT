/**
 * Panchnama Luxury Editorial Palette Tokens
 * Off-white + Blush Pink + Olive Green + Walnut/Espresso Brown.
 * Deep brown/olive ink replaces pure black; no dark mode.
 */

export const PALETTE_HEX = {
  ivory: "#FAF6F0",
  blush: "#F3DFDF",
  parchment: "#FFFDF9",
  oliveSoft: "#E7ECE0",
  olive: "#46593B",
  oliveDeep: "#2D3B25",
  brown: "#6D4C3D",
  brownDeep: "#3E271E",
  inkMuted: "#634B41",
  rose: "#C48B8E",
  ship: "#2E5A36",
  canary: "#7D5A2A",
  hold: "#8A2B2B",
  more: "#5D3754",
} as const;

export const CSS_VARS = {
  ivory: "var(--ivory)",
  blush: "var(--blush)",
  parchment: "var(--parchment)",
  oliveSoft: "var(--olive-soft)",
  olive: "var(--olive)",
  oliveDeep: "var(--olive-deep)",
  brown: "var(--brown)",
  brownDeep: "var(--brown-deep)",
  ink: "var(--ink)",
  inkMuted: "var(--ink-muted)",
  rose: "var(--rose)",
  ship: "var(--ship)",
  canary: "var(--canary)",
  hold: "var(--hold)",
  more: "var(--more)",
} as const;

function srgbToLinear(channel255: number): number {
  const c = channel255 / 255;
  return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

export function relativeLuminance(hex: string): number {
  const clean = hex.replace("#", "");
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return (
    0.2126 * srgbToLinear(r) +
    0.7152 * srgbToLinear(g) +
    0.0722 * srgbToLinear(b)
  );
}

export function contrastRatio(hexA: string, hexB: string): number {
  const lumA = relativeLuminance(hexA);
  const lumB = relativeLuminance(hexB);
  const lighter = Math.max(lumA, lumB);
  const darker = Math.min(lumA, lumB);
  return (lighter + 0.05) / (darker + 0.05);
}
