import { useCallback, useEffect, useState } from "react";
import {
  type ChainVerification,
  type EvalSummary,
  type GraphPayload,
  type SourceState,
  type TraceBundle,
  fetchEvalSummary,
  fetchSources,
  fetchTraceGraph,
  generateSyntheticDecision,
  listTraces,
  recordTraceOutcome,
  resetSystemState,
  runSyntheticReplay,
  triggerTamperDemo,
  verifyTraceChain,
} from "./api/client";
import { BahiScreen } from "./screens/BahiScreen";
import { PanchnamaScreen } from "./screens/PanchnamaScreen";
import { SabhaScreen } from "./screens/SabhaScreen";
import { TarazuScreen } from "./screens/TarazuScreen";

type ScreenKey = "panchnama" | "tarazu" | "sabha" | "bahi";

const SIGNALS = [
  "test_results",
  "coverage",
  "static_analysis",
  "diff_risk",
  "dependency_risk",
  "review_signals",
];

export function App() {
  const [screen, setScreen] = useState<ScreenKey>("panchnama");
  const [bundles, setBundles] = useState<TraceBundle[]>([]);
  const [selectedTraceId, setSelectedTraceId] = useState<string>("");
  const [verification, setVerification] = useState<ChainVerification | null>(null);
  const [sources, setSources] = useState<SourceState[]>([]);
  const [evalSummary, setEvalSummary] = useState<EvalSummary | null>(null);
  const [graph, setGraph] = useState<GraphPayload | null>(null);

  const [seed, setSeed] = useState<number>(42);
  const [releaseIndex, setReleaseIndex] = useState<number>(0);
  const [degradeSource, setDegradeSource] = useState<string>("test_results");
  const [busy, setBusy] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const refreshAll = useCallback(async (preferTraceId?: string) => {
    const [traceList, chainStatus, sourceList, summary] = await Promise.all([
      listTraces(50),
      verifyTraceChain(),
      fetchSources(),
      fetchEvalSummary(),
    ]);
    setBundles(traceList);
    setVerification(chainStatus);
    setSources(sourceList);
    setEvalSummary(summary);
    if (traceList.length > 0) {
      setSelectedTraceId((prev) => preferTraceId ?? (prev || traceList[0].trace.trace_id));
    } else {
      setSelectedTraceId("");
    }
  }, []);

  useEffect(() => {
    const bootstrap = async () => {
      setBusy(true);
      setError(null);
      try {
        const existing = await listTraces(50);
        if (existing.length === 0) {
          const created = await generateSyntheticDecision({
            seed: 42,
            release_index: 0,
            degrade_source: null,
            degrade_after: 5,
          });
          await refreshAll(created.trace.trace_id);
        } else {
          await refreshAll(existing[0].trace.trace_id);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to initialize Panchnama");
      } finally {
        setBusy(false);
      }
    };
    void bootstrap();
  }, [refreshAll]);

  const activeBundle =
    bundles.find((b) => b.trace.trace_id === selectedTraceId) ?? bundles[0] ?? null;

  useEffect(() => {
    const traceId = activeBundle?.trace.trace_id;
    if (!traceId) {
      setGraph(null);
      return;
    }
    let cancelled = false;
    fetchTraceGraph(traceId)
      .then((g) => {
        if (!cancelled) setGraph(g);
      })
      .catch(() => {
        if (!cancelled) setGraph(null);
      });
    return () => {
      cancelled = true;
    };
  }, [activeBundle?.trace.trace_id]);

  const handleGenerateSingle = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await generateSyntheticDecision({
        seed,
        release_index: releaseIndex,
        degrade_source: degradeSource || null,
        degrade_after: releaseIndex,
      });
      setReleaseIndex((n) => n + 1);
      await refreshAll(created.trace.trace_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate decision");
    } finally {
      setBusy(false);
    }
  };

  const handleRunReplay = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await runSyntheticReplay({
        seed,
        count: 10,
        degrade_source: degradeSource || null,
        degrade_after: 5,
        reset_before: true,
      });
      setBundles(res.items);
      setSources(res.sources);
      setEvalSummary(res.eval_summary);
      setVerification(res.verification);
      if (res.items.length > 0) {
        setSelectedTraceId(res.items[0].trace.trace_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Replay failed");
    } finally {
      setBusy(false);
    }
  };

  const handleRecordOutcome = async (
    traceId: string,
    status: "GOOD" | "BAD",
    kind: "clean" | "rollback" | "hotfix" | "incident"
  ) => {
    setError(null);
    await recordTraceOutcome(traceId, { status, kind });
    await refreshAll(traceId);
  };

  const handleTamper = async (traceId: string) => {
    setBusy(true);
    setError(null);
    try {
      const res = await triggerTamperDemo(traceId);
      setVerification(res.verification);
      setBundles(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tamper demo failed");
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await resetSystemState();
      setVerification(res.verification);
      setSources(res.sources);
      const created = await generateSyntheticDecision({
        seed,
        release_index: 0,
        degrade_source: null,
        degrade_after: 5,
      });
      setReleaseIndex(1);
      await refreshAll(created.trace.trace_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reset failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="panch-shell">
      <div className="panch-container">
        <header className="panch-hero">
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "space-between",
              alignItems: "center",
              gap: "14px",
            }}
          >
            <div>
              <h1 style={{ fontSize: "2.6rem", lineHeight: 1.0, letterSpacing: "0.02em" }}>
                Panchnama
              </h1>
              <p style={{ margin: "6px 0 0", fontSize: "1.02rem", fontStyle: "italic" }}>
                Self-Auditing AI Release Gate · Witnessed Evidence, Calibrated Trust & Tamper-Evident Seals
              </p>
            </div>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
              {verification && (
                <span className="panch-badge">
                  <span
                    className={`panch-swatch ${
                      verification.valid ? "panch-swatch--ship" : "panch-swatch--hold"
                    }`}
                  />
                  CHAIN {verification.valid ? "VERIFIED" : "BROKEN"} ({verification.checked_count})
                </span>
              )}
              <span className="panch-badge panch-badge--blush">
                <span className="panch-swatch panch-swatch--rose" />
                SYNTHETIC REPLAY MODE
              </span>
            </div>
          </div>
        </header>

        <nav className="panch-nav" aria-label="Panchnama views">
          {(
            [
              ["panchnama", "The Panchnama", "formal record & seal"],
              ["tarazu", "The Tarazu", "interactive scale"],
              ["sabha", "The Sabha", "council of sources"],
              ["bahi", "The Bahi", "ledger & tamper chain"],
            ] as const
          ).map(([key, title, subtitle]) => (
            <button
              key={key}
              type="button"
              className={`panch-tab ${screen === key ? "panch-tab--active" : ""}`}
              onClick={() => setScreen(key)}
            >
              <span>{title}</span>
              <span className="panch-tab-sub">{subtitle}</span>
            </button>
          ))}
        </nav>

        <section className="panch-card" aria-label="Replay and release controls">
          <form
            onSubmit={handleGenerateSingle}
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "flex-end",
              gap: "12px",
            }}
          >
            <label style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
              <span className="panch-mono" style={{ fontSize: "0.76rem", fontWeight: 600 }}>
                Seed
              </span>
              <input
                className="panch-input"
                type="number"
                min={0}
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value) || 0)}
                style={{ width: "96px" }}
              />
            </label>

            <label style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
              <span className="panch-mono" style={{ fontSize: "0.76rem", fontWeight: 600 }}>
                Release #
              </span>
              <input
                className="panch-input"
                type="number"
                min={0}
                value={releaseIndex}
                onChange={(e) => setReleaseIndex(Math.max(0, Number(e.target.value) || 0))}
                style={{ width: "96px" }}
              />
            </label>

            <label style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
              <span className="panch-mono" style={{ fontSize: "0.76rem", fontWeight: 600 }}>
                Degraded source injection
              </span>
              <select
                className="panch-select"
                value={degradeSource}
                onChange={(e) => setDegradeSource(e.target.value)}
              >
                <option value="">None (nominal)</option>
                {SIGNALS.map((sig) => (
                  <option key={sig} value={sig}>
                    {sig}
                  </option>
                ))}
              </select>
            </label>

            <button className="panch-btn" type="submit" disabled={busy}>
              Gate Single Release
            </button>

            <button
              className="panch-btn panch-btn--secondary"
              type="button"
              disabled={busy}
              onClick={() => void handleRunReplay()}
            >
              Run 10-Release Replay
            </button>

            {bundles.length > 0 && (
              <label
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "4px",
                  marginLeft: "auto",
                }}
              >
                <span className="panch-mono" style={{ fontSize: "0.76rem", fontWeight: 600 }}>
                  Active trace
                </span>
                <select
                  className="panch-select"
                  value={activeBundle?.trace.trace_id ?? ""}
                  onChange={(e) => setSelectedTraceId(e.target.value)}
                >
                  {bundles.map((b) => (
                    <option key={b.trace.trace_id} value={b.trace.trace_id}>
                      {b.trace.trace_id} · {b.trace.decision.label} ({b.trace.release_id})
                    </option>
                  ))}
                </select>
              </label>
            )}
          </form>
        </section>

        {error && (
          <section className="panch-card" role="alert">
            <strong className="panch-display">Engine Error:</strong>{" "}
            <span className="panch-mono">{error}</span>
          </section>
        )}

        {screen === "panchnama" && (
          <PanchnamaScreen
            bundle={activeBundle}
            onRecordOutcome={handleRecordOutcome}
            onOpenTarazu={() => setScreen("tarazu")}
          />
        )}

        {screen === "tarazu" && <TarazuScreen bundle={activeBundle} />}

        {screen === "sabha" && (
          <SabhaScreen bundle={activeBundle} sources={sources} graph={graph} />
        )}

        {screen === "bahi" && (
          <BahiScreen
            bundles={bundles}
            verification={verification}
            evalSummary={evalSummary}
            onSelectTrace={(id) => {
              setSelectedTraceId(id);
              setScreen("panchnama");
            }}
            onTamperTrace={handleTamper}
            onResetSystem={handleReset}
          />
        )}
      </div>
    </main>
  );
}

export default App;
