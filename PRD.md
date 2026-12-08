# Product Requirements Document — Panchnama

**Hackathon:** SpectoV National Hackathon SNH'26 · AI Track
**Problem statement:** SNH-AI-05 — TrustChain AI: Self-Auditing AI Decision Engine
**Domain:** Software release / PR-merge gatekeeping
**Status:** Draft v0.2 (adds product name and UI design system)
**Owner:** Somyaa

---

## 1. Summary

**Panchnama** is an AI decision engine that decides whether a software build or pull request is safe to ship, and **audits its own decision** every time.

*Name:* a panchnama is the formal record drawn up on the spot, signed by witnesses (the *panch*). That is exactly what the product produces for every release: a written record of the findings, with each evidence source on the record as a witness, sealed so it cannot be quietly altered. The name is a Hindi word; the product itself is English-only.

For each release it produces a decision (`SHIP`, `SHIP_WITH_CANARY`, `HOLD`, or `NEED_MORE_EVIDENCE`) together with a machine-readable, tamper-evident audit trace: the evidence used, where it came from, how much each source is trusted, where the evidence conflicts, what is missing, which policies applied, and how confident the system is.

After the release, real outcomes (rollback, hotfix, incident, or a clean run) flow back in. The engine compares prediction against reality, **attributes the error to a specific cause**, and updates how much it trusts each evidence source in future decisions.

**One-line pitch:** *Most release gates say "pass" or "fail". Panchnama says why, how sure it is, who it trusted, and learns when it was wrong.*

---

## 2. Problem

### 2.1 Why release decisions are hard
Release decisions rely on many signals that are individually unreliable and often disagree:

- Tests pass, but the suite has known flaky tests.
- Coverage went up, but the risky module has no real assertions.
- Static analysis is clean, but the diff touches a historically fragile area.
- Reviewers approved quickly, with little discussion on a large change.

Teams today combine these signals through hard-coded rules or human gut feeling. Neither explains itself, neither measures its own reliability, and neither learns systematically from the incidents that follow.

### 2.2 Gap addressed
Existing CI/CD gates are binary and static. They cannot answer:

1. Which evidence drove this decision?
2. Which sources conflicted, and how was the conflict resolved?
3. What information was missing, and would it have changed the outcome?
4. After a bad release, **which signal or step was actually to blame?**
5. Is any source silently degrading (for example a test suite becoming flaky)?

### 2.3 Link to the hackathon problem statement
SNH-AI-05 asks for a decision engine that audits itself and learns from outcomes. Release gating is a natural fit: evidence is heterogeneous, outcomes are delayed but verifiable, and public data exists to replay it.

---

## 3. Goals and Non-Goals

### 3.1 Goals
| ID | Goal |
|----|------|
| G1 | Produce a decision with calibrated confidence for each release candidate. |
| G2 | Emit a complete, machine-readable decision trace for every decision. |
| G3 | Detect and explicitly represent conflicting evidence. |
| G4 | Identify missing information and rank which item would reduce uncertainty most. |
| G5 | Compare predicted vs actual outcome and attribute errors to a specific cause. |
| G6 | Update per-source reliability and confidence from outcomes (closed feedback loop). |
| G7 | Demonstrate measurable improvement over a static baseline gate on replayed data. |
| G8 | Make the trace tamper-evident (hash-chained). |
| G9 | Deliver a distinctive, non-standard interface that makes the audit logic visible and interactive. |
| G10 | Make every claim in the UI traceable to a trace field (no decorative numbers). |

### 3.2 Non-Goals
- Not a full CI/CD system, and not a replacement for test runners or scanners. It consumes their outputs.
- Not a code reviewer, and not an LLM that "reads the diff and guesses".
- Not a production-grade deployment tool. This is a hackathon prototype intended to be integration-ready.
- No blockchain. The "chain" is a SHA-256 hash chain of audit records.
- No fairness or HR use cases. Developer-productivity metrics about individuals are out of scope.
- **No multilingual UI.** The interface is English only; there is no language toggle.

---

## 4. Users and Use Cases

| Persona | Need |
|---------|------|
| **Release manager / SRE** | A trustworthy go/no-go with reasons, and a way to review past decisions. |
| **Developer** | Understand why a PR was held and what to change (counterfactual). |
| **Engineering lead** | See which signals the team can and cannot trust (reliability view). |
| **Auditor / compliance** | Tamper-evident, queryable history of decisions and evidence. |

### Primary use cases
1. **Gate a release:** submit a candidate, receive a decision and trace.
2. **Explain a decision:** drill into evidence, conflicts, counterfactual and policy checks.
3. **Learn from an outcome:** ingest a rollback or incident and see which signal was blamed.
4. **Monitor sources:** watch reliability scores and drift alerts per signal.
5. **Verify integrity:** confirm no audit record has been altered.

---

## 5. Scope Mapped to SNH-AI-05 Requirements

| SNH-AI-05 requirement | How Panchnama delivers it |
|---|---|
| Identify evidence used | Evidence Collector normalises each signal into an `Evidence` item with value, direction and weight. |
| Track source provenance | Every item carries source, version, timestamp and fetch method. |
| Detect conflicting evidence | Conflict Detector flags opposing high-reliability signals and records resolution. |
| Estimate confidence | Calibrated probability of release failure, with an uncertainty interval. |
| Identify missing information | Gap Analyzer lists absent evidence and ranks by expected value of information. |
| Machine-readable decision trace | JSON audit record, schema-validated, hash-chained. |
| Compare predicted vs actual outcome | Outcome Ingestor joins later outcomes to the original decision. |
| Update future decision confidence | Reliability Updater and Calibrator adjust trust and calibration. |
| *Expected output:* Decision engine | Decision Core (Section 7.4). |
| *Expected output:* Evidence graph | Evidence Graph (Section 7.2), visualised in the Sabha view (Section 10.5). |
| *Expected output:* Confidence mechanism | Calibrated aggregation (Section 8), visualised in the Tarazu view. |
| *Expected output:* Audit trail | Hash-chained trace store (Section 7.7), shown as the Panchnama record and seal chain. |
| *Expected output:* Outcome feedback | Outcome simulator and ingestor (Section 7.8), shown in the Bahi timeline. |
| *Expected output:* Error attribution | Error Attributor (Section 7.9). |

---

## 6. Differentiators

1. **Evidence-level credit assignment.** Errors are blamed on a specific cause (bad source, missing evidence, policy gap, miscalibration, or unforeseeable event) rather than just nudging a global confidence.
2. **Per-source reliability learning.** Each signal has a learned trust score (Beta distribution) updated from outcomes.
3. **Counterfactual audit.** Each trace states the smallest evidence change that would have flipped the decision, and the UI lets the user try changes by hand.
4. **Value-of-information for missing evidence.** The engine can say "I need X before deciding" and abstains when risk is high.
5. **Tamper-evident trace.** Hash-chained records, shown as a visible chain of seals.
6. **Source-drift detection.** Silent degradation of a signal (for example a test suite turning flaky) is detected from outcome feedback and down-weighted automatically.
7. **An interface built around the audit itself.** The decision is presented as a living record, a scale, and a council of sources, not a generic dashboard.

---

## 7. System Design

### 7.1 Architecture overview

```
 CI / VCS / Scanners
        │
        ▼
 ┌──────────────────┐   ┌────────────────┐   ┌─────────────────┐
 │ Evidence         │──▶│ Evidence Graph │──▶│ Conflict        │
 │ Collector        │   │ (+ provenance) │   │ Detector        │
 └──────────────────┘   └────────────────┘   └────────┬────────┘
                                                      │
        ┌──────────────────┐   ┌───────────────────┐  ▼
        │ Gap Analyzer     │──▶│ Decision Core     │◀── Policy Engine
        │ (value of info)  │   │ (calibrated)      │
        └──────────────────┘   └─────────┬─────────┘
                                         ▼
                              ┌────────────────────┐
                              │ Audit Trace Store  │ (JSON, hash-chained)
                              └─────────┬──────────┘
                                        ▼
 Outcomes (rollback / hotfix / incident / clean)
        │
        ▼
 ┌──────────────┐   ┌──────────────────┐   ┌──────────────────────┐
 │ Outcome      │──▶│ Error Attributor │──▶│ Reliability +        │
 │ Ingestor     │   │                  │   │ Calibration Updater  │──┐
 └──────────────┘   └──────────────────┘   └──────────────────────┘  │
        ▲                                                            │
        └──────────── feeds weights back into the Evidence Graph ◀───┘

        All stages expose state to the UI over REST + an event stream.
```

### 7.2 Evidence Collector and Evidence Graph
**Evidence signals (initial set):**

| Signal | Example features | Notes |
|---|---|---|
| Test results | Pass rate, newly failing tests, flaky-adjusted failures | Flaky history reduces reliability. |
| Coverage | Delta in changed lines, coverage of touched modules | |
| Static analysis | New warnings, severity counts | |
| Diff risk | Lines changed, files touched, churn in hot files, migrations | |
| Dependency risk | Changed or added dependencies, known vulnerabilities | |
| Review signals | Approvals, review time vs diff size, unresolved comments | |
| Historical module risk | Past failure and revert rate of touched modules | |
| Timing and context | Day and time of release, concurrent deploys | Used by policies. |

**Evidence Graph:** a typed graph whose nodes are `Release`, `Module`, `Signal`, `Evidence`, `Policy`, `Outcome`, and whose edges are `supports`, `contradicts`, `derived_from`, `affects`, `blocked_by`. Edges carry weight and provenance.

### 7.3 Conflict Detector
- A conflict exists when two or more evidence items with sufficient reliability point in opposite directions (for example tests green vs high-risk diff in a fragile module).
- Each conflict is recorded with the items involved, their reliability, the resolution method, and the effect on confidence (conflict widens uncertainty).

### 7.4 Decision Core
- Aggregates reliability-weighted evidence into a calibrated probability of release failure `p_fail`, with an uncertainty interval.
- Maps to a decision through thresholds and policy checks:

| Decision | Meaning |
|---|---|
| `SHIP` | Low risk, high confidence, policies satisfied. |
| `SHIP_WITH_CANARY` | Moderate risk or elevated uncertainty; staged rollout advised. |
| `HOLD` | High risk or a hard policy violation. |
| `NEED_MORE_EVIDENCE` | Uncertainty too high, with a specific evidence request attached. |

### 7.5 Policy Engine
- Declarative rules (YAML) evaluated alongside the model. Policies can override the model (hard constraints) or add risk (soft constraints).
- Examples: no release with a critical vulnerability; database migrations require two approvals; freeze windows; changes to payments modules never auto-ship.
- Every policy evaluated, passed or failed, appears in the trace.

### 7.6 Gap Analyzer and Value of Information
- Detects missing or stale evidence (for example no integration test run, scanner timed out).
- Ranks missing items by expected reduction in decision uncertainty.
- Triggers `NEED_MORE_EVIDENCE` when the best available reduction is large and risk is non-trivial.

### 7.7 Audit Trace Store
- One JSON record per decision (schema in Section 9).
- `record_hash = SHA256(prev_hash || canonical_json(record_without_hash))`.
- A verifier recomputes the chain and flags the first broken link.

### 7.8 Outcome Ingestor and Simulator
- Joins later outcomes to decisions by release ID.
- **Outcome definition (replay mode):** a release is `BAD` if a revert, rollback or hotfix referencing it lands within a configurable window (default 72 hours), or a linked incident is opened; otherwise `GOOD`.
- **Delayed feedback:** outcomes arrive after a delay, not immediately, so the loop behaves realistically.
- **Simulator:** replays historical releases chronologically and releases outcomes on schedule, so a full feedback loop can be demonstrated in minutes. Replay progress is streamed to the UI.

### 7.9 Error Attributor
When the decision and outcome disagree, classify the likely cause:

| Cause | Description |
|---|---|
| `SOURCE_UNRELIABLE` | A trusted signal pointed the wrong way (for example a flaky suite reported green). |
| `MISSING_EVIDENCE` | Relevant evidence was absent; VoI had flagged it, or should have. |
| `POLICY_GAP` | No policy covered the failing condition. |
| `MISCALIBRATION` | Evidence was sound but probabilities were over or under-confident. |
| `UNFORESEEABLE` | No available signal could reasonably have predicted it. |

Attribution method: leave-one-out contribution of each evidence item to the decision, combined with each source's reliability and the gap analysis. The result is a ranked list of suspects with scores, not a single claim of certainty.

### 7.10 Reliability and Calibration Updater
- **Per-source reliability:** Beta(α, β) per source. On each outcome, update proportionally to the source's contribution and whether it agreed with the outcome.
- **Calibration:** periodically refit an isotonic or Platt calibrator on resolved outcomes.
- **Drift detection:** monitor each source's rolling agreement with outcomes. When it drops past a threshold, raise a drift alert and shrink that source's weight.

---

## 8. Confidence Mechanism

1. Convert each evidence item to a log-odds contribution of failure.
2. Scale each contribution by the source's current reliability (posterior mean).
3. Sum contributions to a raw score, then pass it through the calibrator to get `p_fail`.
4. Derive an uncertainty interval from reliability posteriors (sampling) plus a conflict penalty and a missing-evidence penalty.
5. Report `p_fail`, the interval, and a confidence label alongside the decision.

The API returns each item's contribution (step 2) so the UI can recompute the decision instantly when the user removes or changes evidence (Section 10.5, Tarazu). The server remains the source of truth and re-verifies any counterfactual the user saves.

**Metrics used to judge it:** Expected Calibration Error (ECE), Brier score, and decision quality against the baseline.

---

## 9. Audit Trace Schema (draft)

```json
{
  "trace_id": "tr_000123",
  "release_id": "owner/repo#PR-4821@a1b2c3d",
  "timestamp": "2026-12-05T10:30:00Z",
  "evidence": [
    {
      "id": "ev_01",
      "signal": "test_results",
      "value": {"pass_rate": 0.99, "newly_failing": 0},
      "direction": "safe",
      "reliability": 0.62,
      "contribution": -0.35,
      "provenance": {"source": "ci", "run_id": "98765", "fetched_at": "2026-12-05T10:28:00Z"}
    }
  ],
  "conflicts": [
    {"items": ["ev_01", "ev_04"], "description": "Tests green vs high-risk diff in fragile module", "effect_on_uncertainty": "+0.08"}
  ],
  "missing_evidence": [
    {"signal": "integration_tests", "voi_rank": 1, "expected_uncertainty_reduction": 0.14}
  ],
  "policies": [
    {"id": "no_critical_vuln", "result": "pass"},
    {"id": "migration_two_approvals", "result": "fail", "type": "hard"}
  ],
  "decision": {
    "label": "HOLD",
    "p_fail": 0.41,
    "interval": [0.28, 0.56],
    "reasoning_path": ["ev_04 raised risk", "policy migration_two_approvals failed"]
  },
  "counterfactual": "Decision would flip to SHIP_WITH_CANARY if a second approval were recorded.",
  "outcome": null,
  "attribution": null,
  "prev_hash": "…",
  "record_hash": "…"
}
```

The `outcome` and `attribution` fields are filled in by an appended follow-up record (an amendment linked by `trace_id`), so original records are never mutated and the hash chain stays valid.

---

## 10. User Interface and Design System

### 10.1 Design intent
The interface should feel like **a record being drawn up and witnessed**, not a monitoring dashboard. Each screen exists to make one part of the audit visible and, where possible, interactive. Visual choices follow from the product's metaphor (record, witnesses, scale, seal, ledger) and from three firm constraints:

- **Yellow background.** The product is yellow-led.
- **Colours that complement yellow** (green and blue families), with no standard black, no default blue, and no dark-mode "tech" look.
- **No gradients anywhere.** Fills are solid colours; depth comes from outlines and hard offset shadows.

### 10.2 Colour palette (flat, no gradients)
| Token | Hex (proposed) | Use |
|---|---|---|
| `--haldi` | `#FFD23F` | Page background |
| `--cream` | `#FFF7D6` | Cards, panels, the record sheet |
| `--ink` | `#0E3B2E` | Text, borders, outlines (deep green, replaces black) |
| `--ink-muted` | `#3F5F54` | Secondary text |
| `--ship` | `#138A5B` | Decision `SHIP`, supporting evidence |
| `--canary` | `#2438D1` | Decision `SHIP_WITH_CANARY` (ultramarine) |
| `--hold` | `#D7381B` | Decision `HOLD`, hard policy failures, broken seals |
| `--more` | `#6A2C91` | Decision `NEED_MORE_EVIDENCE`, missing evidence (plum, the true complement of yellow) |

Rules:
- **Never** use `#000`, grey-blue "SaaS" blues, or dark backgrounds.
- **Never** use gradients, glows, blurs or translucent glass effects. Shadows are solid, offset and unblurred (for example 4px right and down in `--ink`).
- Seals are always drawn in `--ink`, not in a decision colour, so a seal never implies a verdict.
- Uncertainty is shown with hatching (solid diagonal strokes), wobble, and interval brackets, never with fades.
- Hex values are starting points. Each text and background pair must be checked for WCAG AA contrast before the design is frozen, and adjusted if it fails.

### 10.3 Typography
- **Headings and decision labels:** a bold, characterful display face (for example Bricolage Grotesque or similar).
- **Body:** a clean humanist sans.
- **Hashes, IDs and trace JSON:** a monospace face (for example IBM Plex Mono).
- All text is English. Hindi-origin names (Panchnama, Panch, Sabha, Tarazu, Muhar, Bahi) appear as English-script product vocabulary, each with a short plain-English subtitle (for example "Tarazu · the scale").

### 10.4 Visual language and motion
- Thick 2px `--ink` outlines, flat fills, rounded corners kept small and consistent.
- Chunky, tactile controls with hard offset shadows that "press in" on click.
- Motion carries meaning: the record writes itself line by line, the scale settles, a seal stamps, a source's ring shrinks. It is never used as decoration.
- Respect `prefers-reduced-motion`: replace animations with instant state changes.

### 10.5 Signature screens

**1. The Panchnama (hero screen)**
- The decision appears as a formal, numbered record on a cream sheet that writes itself line by line.
- Each clause (evidence, conflict, missing item, policy result, decision) links to its source in the trace; hovering highlights the matching evidence everywhere else.
- The record ends with a **Muhar** (seal): a unique stamp pattern generated deterministically from `record_hash`, drawn in `--ink`.
- Shows decision label, `p_fail`, interval and counterfactual in plain English.

**2. The Tarazu (the scale: interactive counterfactual)**
- Evidence items are weights on a two-pan scale. Size encodes reliability × contribution; side encodes safe vs risky.
- The beam position shows the decision margin; its wobble and a hatched band show uncertainty.
- The user can **remove or re-weight an evidence item** and watch the scale tip and the decision label change, using the per-item contributions from the API (Section 8).
- A "smallest change that flips it" button highlights the counterfactual from the trace.

**3. The Sabha (council of sources)**
- Each evidence source is a seat arranged around the release. A ring around each seat shows its current reliability; thicker means more trusted.
- Lines between seats show conflicts. Selecting a seat shows its provenance and its track record.
- During replay, a source blamed for an error visibly shrinks; a drift alert is shown as a hatched warning on the seat.

**4. The Bahi (ledger timeline)**
- Replayed releases appear as ledger lines in time order.
- When an outcome arrives, the line is stamped as right or wrong, and the error attribution highlights its ranked suspects.
- A vertical **chain of seals** runs along the side. Altering a record in the tamper demo breaks its seal (`--hold`) and every link after it.
- A compact comparison panel shows Panchnama against the static baseline (calibration and catch rate) using flat, solid-colour charts.

### 10.6 Primary flows
1. **Gate:** pick or submit a release → Panchnama writes itself → seal stamps.
2. **Explore:** open Tarazu from the record → remove an item → see the decision change.
3. **Trust:** open Sabha → inspect a source → see its reliability history.
4. **Learn:** start replay in Bahi → outcomes arrive → a source shrinks in Sabha, calibration improves.
5. **Verify:** run the tamper demo → one seal cracks → the chain breaks from that point.

### 10.7 Accessibility and quality
- Information is never carried by colour alone: decisions also use labels and icons, evidence direction also uses position.
- Keyboard-navigable core flows; visible focus states in `--ink` with a solid outline.
- Text contrast meets WCAG AA after the palette check in Section 10.2.
- The UI must remain legible and correct with all animation disabled.

### 10.8 Out of scope for the UI
- Language switching or any non-English copy.
- Dark mode.
- Mobile-first layouts. Desktop and presentation-screen layouts are the priority; a tablet-width layout is acceptable.

---

## 11. Functional Requirements

### Must have (MVP)
| ID | Requirement |
|----|-------------|
| FR1 | Ingest evidence from at least 5 signals for a release candidate. |
| FR2 | Normalise evidence with provenance (source, timestamp, version). |
| FR3 | Build and persist an evidence graph per decision. |
| FR4 | Detect and record conflicts between evidence items. |
| FR5 | Evaluate declarative policies and record each result. |
| FR6 | Output a decision with calibrated `p_fail` and an uncertainty interval. |
| FR7 | List missing evidence ranked by value of information. |
| FR8 | Write a schema-valid, hash-chained JSON audit record per decision. |
| FR9 | Ingest outcomes with a delay and link them to decisions. |
| FR10 | Attribute errors to a cause category with ranked suspects. |
| FR11 | Update per-source reliability and refit calibration from outcomes. |
| FR12 | Compare against a static baseline gate on the same replay. |
| FR13 | Panchnama hero screen: the decision rendered as a self-writing record with clause-to-evidence linking. |
| FR14 | Muhar seal generated deterministically from `record_hash` and shown on every record. |
| FR15 | Tarazu screen: evidence as weights, with live recomputation when an item is removed or re-weighted. |
| FR16 | Design tokens enforce the palette (Section 10.2): no gradients, no black, no dark mode. |

### Should have
| ID | Requirement |
|----|-------------|
| FR17 | Counterfactual statement in every trace, plus a "smallest flip" action in Tarazu. |
| FR18 | Hash-chain verifier with a visible tamper demonstration (cracked seal, broken chain). |
| FR19 | Bahi timeline with outcome stamps and error-attribution highlighting. |
| FR20 | Drift detection with an alert and automatic down-weighting. |
| FR21 | Sabha view with reliability rings, conflict lines and live shrinking on blame. |

### Could have
- GitHub Action or webhook integration that comments the decision on a PR.
- Export of traces to a standard format (for example OpenTelemetry-style events).
- Multi-repo support.
- Print or PDF export of a single Panchnama record.

---

## 12. Non-Functional Requirements

| Area | Requirement |
|---|---|
| Latency | Decision for a single release in under 2 seconds on replayed (pre-collected) evidence. |
| UI responsiveness | Tarazu recomputation feels instant (target under 100 ms, computed client-side from API contributions). |
| Reproducibility | Replay of the same data and seed gives identical decisions, traces and seal patterns. |
| Transparency | Every decision is explainable from the trace alone; every UI claim maps to a trace field. |
| Integrity | Any modification of a past record is detectable. |
| Extensibility | A new signal can be added by implementing one collector interface. |
| Safety of failure | If evidence is unavailable, the engine degrades to `NEED_MORE_EVIDENCE`, never a silent `SHIP`. |
| Visual consistency | All colours come from the design tokens; a lint check rejects gradients and off-palette colours. |
| Offline demo | The full demo, including the UI, runs without network access. |

---

## 13. Data and Evaluation Plan

### 13.1 Data
- **Primary:** public GitHub repositories with rich CI history (pull requests, workflow runs, reverts, hotfix commits, linked incident issues). Pick 2–3 active repos so there is enough volume and enough bad releases.
- **Supplement:** a synthetic generator to (a) guarantee enough failure examples, (b) inject a **degraded source** mid-replay (for example a test suite becoming flaky), and (c) create deliberate conflicting-evidence cases.
- Clearly label real vs synthetic data in the demo.

### 13.2 Baseline
A static rule gate (for example "ship if tests pass and coverage did not drop") evaluated on the same replay.

### 13.3 Experiments
| Experiment | What it shows |
|---|---|
| Calibration before vs after feedback | ECE and Brier improvement over the replay. |
| Bad-release catch rate vs false-hold rate | Comparison against the baseline. |
| Drift injection | Bad source's reliability drops and the engine adapts. |
| Error attribution accuracy | On synthetic cases with known cause, how often the top suspect is correct. |
| Abstention value | Performance on decisions where `NEED_MORE_EVIDENCE` was returned vs forced. |
| Tamper test | Altering a record is detected by the verifier. |

---

## 14. Success Metrics

| Metric | Target (hackathon) |
|---|---|
| ECE | Lower after the learning phase than before, by a clear margin. |
| Bad-release recall at fixed false-hold rate | Better than the static baseline. |
| Drift detection | Detected within a bounded number of decisions after injection. |
| Attribution top-1 accuracy (synthetic ground truth) | Reported honestly, with the method's limits stated. |
| Trace completeness | 100% of decisions have a valid, verifiable trace. |
| UI traceability | Every number and label on the hero screen maps to a trace field. |
| Demo clarity | A first-time viewer can state the decision and its main reason after viewing the hero screen. |

Targets are deliberately qualitative until baseline numbers exist; they should be replaced with real figures after the first replay.

---

## 15. Demo Plan

1. **Setup (30s):** show the replay of historical releases.
2. **Panchnama (60s):** one release end to end: the record writes itself, evidence and provenance, conflict, missing item, policy result, `p_fail` with interval, and the seal stamps.
3. **Tarazu (45s):** remove one evidence weight and watch the decision tip; use "smallest flip" to show the counterfactual.
4. **Learning in the Sabha (60s):** a bad outcome arrives; the attributor names the likely cause; the blamed source's ring shrinks and calibration improves. Then inject a degraded source and show the drift alert.
5. **Bahi and comparison (30s):** the ledger timeline and the baseline vs Panchnama comparison.
6. **Integrity (20s):** tamper with a record, a seal cracks, and the chain breaks from that point.

---

## 16. Tech Stack (proposed)

| Layer | Choice |
|---|---|
| Language (backend) | Python 3.11+ |
| API | FastAPI (REST plus server-sent events or WebSocket for replay streaming) |
| Graph | NetworkX (in-memory) with JSON export |
| Storage | SQLite for traces, outcomes and reliability state |
| ML and stats | scikit-learn (calibration), NumPy, SciPy |
| Policies | YAML rules with a small evaluator |
| Frontend | React + TypeScript (Vite) |
| Rendering and motion | SVG with Framer Motion; D3 for layout and scales |
| Styling | CSS variables from the design tokens (Section 10.2); Tailwind optional if configured with the same tokens |
| State | Zustand (or React context for a small app) |
| Data access | GitHub REST API, plus cached local datasets for reliable demos |
| Testing | pytest and Pydantic/JSON Schema on the backend; Vitest and a visual-token lint on the frontend |

Streamlit is intentionally not used: it cannot deliver the custom, animated, interactive screens in Section 10.5.

---

## 17. Milestones

Timeline depends on team size and the submission deadline; the phases below are ordered by dependency and can be compressed.

| Phase | Deliverable |
|---|---|
| 1. Foundations | Data pipeline for 2–3 repos, outcome labelling, synthetic generator, trace schema, design tokens and component base. |
| 2. Core engine | Evidence collectors, evidence graph, conflict detector, policy engine, decision core. |
| 3. Self-audit | Gap analyzer with VoI, counterfactual, hash-chained trace store and verifier. |
| 4. Hero UI | Panchnama record screen with seal generation; Tarazu with live recomputation. |
| 5. Learning loop | Outcome ingestor, error attributor, reliability and calibration updater, drift detection. |
| 6. Remaining UI | Bahi timeline with seal chain and tamper demo; Sabha with reliability rings. |
| 7. Evaluation | Baseline, experiments from Section 13, metrics. |
| 8. Demo | Scripted run, README polish, submission video and write-up. |

**Cut line if time is short:** keep FR1–FR16 (engine, Panchnama screen, seal, Tarazu, palette) and FR18 (tamper demo). Drop the Sabha (FR21), Bahi polish (FR19), FR20 and all "Could have" items first. A strong Panchnama screen plus Tarazu carries most of the visual impact.

---

## 18. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Outcome labels from public repos are noisy (reverts do not always mean a bad release). | Document the labelling rule, test sensitivity to the time window, and add clean synthetic cases with known truth. |
| Too few bad releases in real data. | Choose repos with frequent reverts; supplement with synthetic injection, clearly labelled. |
| Custom UI takes more time than a standard dashboard. | Build the hero screen and Tarazu first; treat Sabha and Bahi as stretch goals (cut line in Section 17). |
| The yellow-led palette hurts readability or contrast. | Check every pair against WCAG AA early; adjust hex values rather than abandoning the palette. |
| Visual novelty distracts from the engine's substance. | Rule G10: every UI element maps to a trace field; show metrics next to visuals in the demo. |
| Error attribution may be over-claimed. | Present ranked suspects with scores, evaluate on synthetic ground truth, and state limits. |
| Calibration needs enough resolved outcomes. | Use replay with many decisions; report intervals, not point claims. |
| Demo depends on live network access. | Cache data locally; the demo runs fully offline. |

---

## 19. Open Questions

1. Team size and submission deadline (determines scope and whether the stretch screens are realistic).
2. Which repositories to use for replay (activity level, language, availability of CI logs).
3. Whether to ship a GitHub Action integration or keep it as a standalone app.
4. Final typefaces and exact hex values after the contrast check.
5. How much of the evaluation uses real vs synthetic data in the final submission.
6. Confirm the product name Panchnama, including a quick availability check (GitHub, domain).

---

## 20. Glossary

| Term | Meaning |
|---|---|
| **Panchnama** | The product, and the formal record of findings it produces for each release. |
| **Panch** | The witnesses: the evidence sources recorded in the Panchnama. |
| **Muhar** | The seal stamped on a record, generated from its hash. |
| **Tarazu** | The scale view: evidence weighed, with interactive counterfactuals. |
| **Sabha** | The council view: sources and their reliability. |
| **Bahi** | The ledger view: timeline of decisions, outcomes and the seal chain. |
| **Evidence** | A normalised signal about a release, with provenance. |
| **Provenance** | Where a piece of evidence came from, when, and how. |
| **Reliability** | Learned trust in an evidence source. |
| **VoI** | Value of information: the expected reduction in uncertainty from obtaining a missing item. |
| **ECE** | Expected Calibration Error: gap between stated confidence and observed accuracy. |
| **Counterfactual** | The smallest change in evidence that would have flipped the decision. |
| **Hash chain** | Each record includes the hash of the previous one, so edits are detectable. |
