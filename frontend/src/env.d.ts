/// <reference types="vite/client" />

declare module "*lint-tokens.mjs" {
  export function scanSourceText(
    raw: string,
    filePath: string,
    options?: { isTokenDefinition?: boolean; isTestFile?: boolean }
  ): string[];
}
