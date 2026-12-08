import { describe, expect, it } from "vitest";
import { contrastRatio, PALETTE_HEX } from "../tokens";

describe("Panchnama Luxury Design Tokens WCAG AA check", () => {
  it("meets WCAG AA (>= 4.5:1) for all editorial text and surface pairs", () => {
    expect(contrastRatio(PALETTE_HEX.brownDeep, PALETTE_HEX.ivory)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.brownDeep, PALETTE_HEX.blush)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.brownDeep, PALETTE_HEX.parchment)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.oliveDeep, PALETTE_HEX.parchment)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.oliveDeep, PALETTE_HEX.oliveSoft)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.inkMuted, PALETTE_HEX.parchment)).toBeGreaterThanOrEqual(4.5);
  });

  it("meets WCAG AA (>= 4.5:1) for verdict badges and luxury banners with parchment text", () => {
    expect(contrastRatio(PALETTE_HEX.parchment, PALETTE_HEX.oliveDeep)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.parchment, PALETTE_HEX.olive)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.parchment, PALETTE_HEX.brown)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.parchment, PALETTE_HEX.ship)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.parchment, PALETTE_HEX.canary)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.parchment, PALETTE_HEX.hold)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(PALETTE_HEX.parchment, PALETTE_HEX.more)).toBeGreaterThanOrEqual(4.5);
  });
});
