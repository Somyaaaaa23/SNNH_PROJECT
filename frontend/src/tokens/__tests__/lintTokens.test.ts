import { describe, expect, it } from "vitest";
import { scanSourceText } from "../../../scripts/lint-tokens.mjs";

describe("Token linter rules", () => {
  it("fails on #000, dark mode, and off-palette hexes", () => {
    const badCss = `
      .card {
        color: #000;
        border-color: #123456;
      }
      @media (prefers-color-scheme: dark) {}
    `;
    const errors: string[] = scanSourceText(badCss, "src/components/Bad.css", {
      isTokenDefinition: false,
      isTestFile: false,
    });
    expect(errors.some((e: string) => e.includes("pure black"))).toBe(true);
    expect(errors.some((e: string) => e.includes("off-palette hex"))).toBe(true);
    expect(errors.some((e: string) => e.includes("dark mode"))).toBe(true);
  });

  it("passes luxury CSS using palette variables and gradients", () => {
    const goodCss = `
      .card {
        background: var(--bg-luxury);
        color: var(--ink);
        border: 1.5px solid var(--brown);
      }
    `;
    const errors = scanSourceText(goodCss, "src/components/Good.css", {
      isTokenDefinition: false,
      isTestFile: false,
    });
    expect(errors).toEqual([]);
  });
});
