#!/usr/bin/env node
/**
 * Design-token & visual-rule linter for Panchnama (Luxury Editorial Theme).
 * Fails on:
 * - Pure black (#000, #000000, rgb(0,0,0), CSS `black`)
 * - Dark mode selectors (prefers-color-scheme: dark, data-theme="dark")
 * - Off-palette hex colours or raw hex literals outside src/tokens/
 */

import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const FRONTEND_ROOT = path.resolve(import.meta.dirname, "..");
const SRC_DIR = path.join(FRONTEND_ROOT, "src");
const INDEX_HTML = path.join(FRONTEND_ROOT, "index.html");

export const ALLOWED_PALETTE_HEXES = new Set([
  "#FAF6F0",
  "#F3DFDF",
  "#FFFDF9",
  "#E7ECE0",
  "#46593B",
  "#2D3B25",
  "#6D4C3D",
  "#3E271E",
  "#634B41",
  "#C48B8E",
  "#2E5A36",
  "#7D5A2A",
  "#8A2B2B",
  "#5D3754",
]);

const TOKEN_FILES = new Set([
  path.join(SRC_DIR, "tokens", "tokens.css"),
  path.join(SRC_DIR, "tokens", "tokens.ts"),
]);

function stripCommentsPreserveLines(raw) {
  const withoutBlock = raw.replace(/\/\*[\s\S]*?\*\//g, (match) =>
    match.replace(/[^\r\n]/g, " ")
  );
  return withoutBlock.replace(/(^|[^:])\/\/.*$/gm, "$1");
}

function walkFiles(dir) {
  const results = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...walkFiles(full));
    } else if (/\.(css|ts|tsx|html)$/i.test(entry.name)) {
      results.push(full);
    }
  }
  return results;
}

export function scanSourceText(raw, filePath, options = {}) {
  const errors = [];
  const isTokenDefinition =
    options.isTokenDefinition ?? TOKEN_FILES.has(filePath);
  const isTestFile =
    options.isTestFile ?? filePath.includes(`${path.sep}__tests__${path.sep}`);

  if (isTestFile) {
    return errors;
  }

  const stripped = stripCommentsPreserveLines(raw);
  const lines = stripped.split(/\r?\n/);

  lines.forEach((line, idx) => {
    const lineNo = idx + 1;
    const lower = line.toLowerCase();

    if (/#000000\b|#000\b|rgb\(\s*0\s*,\s*0\s*,\s*0\s*\)/i.test(line)) {
      errors.push(`${filePath}:${lineNo}: pure black (#000/rgb(0,0,0)) is forbidden`);
    }

    if (/color\s*:\s*black\b|background(?:-color)?\s*:\s*black\b/i.test(line)) {
      errors.push(`${filePath}:${lineNo}: CSS keyword 'black' is forbidden`);
    }

    if (
      /prefers-color-scheme\s*:\s*dark|data-theme\s*=\s*["']dark["']|\.dark-mode/i.test(
        lower
      )
    ) {
      errors.push(`${filePath}:${lineNo}: dark mode is forbidden`);
    }

    const hexMatches = line.match(/#[0-9a-fA-F]{3,8}\b/g);
    if (hexMatches) {
      for (const hex of hexMatches) {
        const upper = hex.toUpperCase();
        if (!ALLOWED_PALETTE_HEXES.has(upper)) {
          errors.push(
            `${filePath}:${lineNo}: off-palette hex colour ${hex} is forbidden`
          );
        } else if (!isTokenDefinition) {
          errors.push(
            `${filePath}:${lineNo}: use CSS variable instead of raw hex ${hex} outside tokens/`
          );
        }
      }
    }
  });

  return errors;
}

function main() {
  const filesToCheck = [INDEX_HTML, ...walkFiles(SRC_DIR)];
  const allErrors = filesToCheck.flatMap((filePath) =>
    scanSourceText(fs.readFileSync(filePath, "utf8"), filePath)
  );

  if (allErrors.length > 0) {
    console.error("Panchnama token lint FAILED:");
    for (const err of allErrors) {
      console.error(`  - ${err}`);
    }
    process.exit(1);
  }

  console.log(`Panchnama token lint PASSED (${filesToCheck.length} files checked).`);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  main();
}
