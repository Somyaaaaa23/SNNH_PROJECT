import { describe, expect, it } from "vitest";
import { CSS_VARS } from "../../tokens/tokens";
import { generateMuharSpec } from "../muhar";

describe("Deterministic Muhar seal generator", () => {
  const hashA =
    "a1b2c3d4e5f60718293a4b5c6d7e8f90112233445566778899aabbccddeeff00";
  const hashB =
    "ffeeddccbbaa998877665544332211000f9e8d7c6b5a4938271605f4e3d2c1b0";

  it("produces the exact same seal spec for the same record_hash", () => {
    const spec1 = generateMuharSpec(hashA);
    const spec2 = generateMuharSpec(hashA);
    expect(spec1).toEqual(spec2);
  });

  it("produces a distinct seal pattern for a different record_hash", () => {
    const specA = generateMuharSpec(hashA);
    const specB = generateMuharSpec(hashB);
    expect(specA.innerPolygonPoints).not.toEqual(specB.innerPolygonPoints);
    expect(specA.shortDigest).not.toEqual(specB.shortDigest);
  });

  it("draws seals strictly in --ink", () => {
    const spec = generateMuharSpec(hashA);
    expect(spec.strokeColor).toBe(CSS_VARS.ink);
    expect(spec.strokeColor).not.toContain("#000");
  });
});
