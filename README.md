# Panchnama

**A self-auditing AI decision engine for software releases.**

Built for the **SpectoV National Hackathon SNH'26, AI Track, problem SNH-AI-05 (TrustChain AI)**.

> Most release gates say *pass* or *fail*. Panchnama says **why**, **how sure it is**, **which sources it trusted**, and **learns when it was wrong**.

> **Status:** In development. This README describes the intended design; sections marked *(planned)* are not built yet. See [PRD.md](./PRD.md) for the full specification.

**About the name:** a *panchnama* is the formal record drawn up on the spot and signed by witnesses (the *panch*). Panchnama does the same for every release: it writes the findings down, puts each evidence source on the record as a witness, and seals the record so it can't be quietly changed. The name is a Hindi word; the product is English only.

---

## The Problem

Deciding whether a build is safe to ship means combining signals that are individually unreliable and often disagree: tests are green but flaky, coverage rose but the risky module is untested, static analysis is clean but the diff touches a fragile area.

Today's CI/CD gates are static rules or human gut feeling. They don't explain themselves, don't measure their own reliability, and don't learn systematically from the incidents that follow.

## What Panchnama Does

For every release candidate it returns a **decision** plus a **machine-readable audit trace**:

```
Evidence used → provenance → reasoning path → conflicts → missing information
→ policy checks → decision + confidence → post-release outcome → error attribution
```

| Decision | Meaning |
|---|---|
| `SHIP` | Low risk, high confidence, policies satisfied |
| `SHIP_WITH_CANARY` | Moderate risk or uncertainty; staged rollout advised |
| `HOLD` | High risk or a hard policy violation |
| `NEED_MORE_EVIDENCE` | Too uncertain; a specific evidence request is attached |

After release, real outcomes (rollback, hotfix, incident, or clean run) are fed back. The engine compares prediction with reality, **attributes the error to a specific cause**, and updates how much it trusts each source.

## Key Features

- **Evidence graph with provenance:** every signal is traced to its source, time and version.
- **Conflict detection:** opposing signals are flagged and widen uncertainty instead of being averaged away.
- **Calibrated confidence:** reliability-weighted evidence, a calibrated failure probability, and an uncertainty interval.
- **Value-of-information for missing evidence:** ranks which missing item would reduce uncertainty most; can abstain.
- **Counterfactual audit:** states the smallest change that would have flipped the decision, and lets you try changes by hand.
- **Evidence-level error attribution:** blames a source, a missing signal, a policy gap, miscalibration, or an unforeseeable event.
- **Per-source reliability learning and drift detection:** notices when a signal (for example a test suite) silently degrades.
- **Tamper-evident trace:** each audit record is hash-chained to the previous one and shown as a visible seal.

## The Interface

Panchnama is designed to look like **a record being drawn up and witnessed**, not a monitoring dashboard. Each screen makes one part of the audit visible, and most are interactive.

| Screen | What it shows |
|---|---|
| **The Panchnama** | The decision as a numbered record that writes itself line by line. Each clause links to its evidence. The record ends with a **Muhar** (seal) generated from its hash. |
| **The Tarazu** *(the scale)* | Evidence as weights on a scale, sized by reliability and contribution. Remove or re-weight an item and watch the decision tip: an interactive counterfactual. |
| **The Sabha** *(council of sources)* | Each source as a seat with a reliability ring. Lines show conflicts. A source blamed for an error visibly shrinks. |
| **The Bahi** *(ledger timeline)* | Replayed releases as ledger lines, stamped right or wrong as outcomes arrive, with a chain of seals along the side. Tampering cracks a seal and breaks the chain. |

The interface is English only. Hindi-origin names appear as product vocabulary, each with a plain-English subtitle.

### Design system

A yellow-led, flat palette. **No gradients, no black, no dark mode.**

| Token | Hex (proposed) | Use |
|---|---|---|
| `--haldi` | `#FFD23F` | Page background |
| `--cream` | `#FFF7D6` | Cards and the record sheet |
| `--ink` | `#0E3B2E` | Text and outlines (deep green) |
| `--ship` | `#138A5B` | `SHIP`, supporting evidence |
| `--canary` | `#2438D1` | `SHIP_WITH_CANARY` |
| `--hold` | `#D7381B` | `HOLD`, hard policy failures, broken seals |
| `--more` | `#6A2C91` | `NEED_MORE_EVIDENCE`, missing evidence |

Depth comes from 2px outlines and hard, unblurred offset shadows. Uncertainty is drawn with hatching and wobble, never fades. Hex values are starting points and will be adjusted after a WCAG AA contrast check. Full rules are in [PRD.md, Section 10](./PRD.md#10-user-interface-and-design-system).

## How It Works

```
CI / VCS / Scanners
      │
      ▼
Evidence Collector → Evidence Graph → Conflict Detector
                                           │
Gap Analyzer (VoI) ──▶ Decision Core ◀── Policy Engine
                            │
                            ▼
                 Audit Trace Store (hash-chained JSON)
                            │
Outcomes (rollback / hotfix / incident / clean)
                            ▼
Outcome Ingestor → Error Attributor → Reliability + Calibration Updater
                                              │
                         (feeds back into evidence weights)
```

### Confidence in brief
1. Convert each evidence item into a log-odds contribution of failure.
2. Scale it by the source's learned reliability (Beta posterior).
3. Sum, then calibrate (isotonic or Platt) to get `p_fail`.
4. Add uncertainty from reliability posteriors, conflicts and missing evidence.

The API returns each item's contribution, so the Tarazu screen can recompute the decision instantly in the browser.

### Error attribution in brief
When decision and outcome disagree, each case is classified as `SOURCE_UNRELIABLE`, `MISSING_EVIDENCE`, `POLICY_GAP`, `MISCALIBRATION` or `UNFORESEEABLE`, with a ranked list of suspects and scores.

## Example Audit Trace

```json
{
  "trace_id": "tr_000123",
  "release_id": "owner/repo#PR-4821@a1b2c3d",
  "evidence": [
    {"id": "ev_01", "signal": "test_results", "direction": "safe", "reliability": 0.62,
     "contribution": -0.35, "provenance": {"source": "ci", "run_id": "98765"}}
  ],
  "conflicts": [{"items": ["ev_01", "ev_04"], "description": "Tests green vs high-risk diff in fragile module"}],
  "missing_evidence": [{"signal": "integration_tests", "voi_rank": 1}],
  "policies": [{"id": "migration_two_approvals", "result": "fail", "type": "hard"}],
  "decision": {"label": "HOLD", "p_fail": 0.41, "interval": [0.28, 0.56]},
  "counterfactual": "Would flip to SHIP_WITH_CANARY if a second approval were recorded.",
  "prev_hash": "…",
  "record_hash": "…"
}
```

The full schema is in [PRD.md](./PRD.md#9-audit-trace-schema-draft). Outcomes and attributions are appended as linked amendment records so the chain is never broken.

## Evaluation *(planned)*

The system is replayed on historical releases from public GitHub repositories, with synthetic injection for degraded sources and known-cause failures. Real and synthetic data are labelled separately.

| Experiment | What it shows |
|---|---|
| Calibration before vs after feedback | ECE and Brier score improvement |
| Catch rate vs false-hold rate | Comparison against a static baseline gate |
| Drift injection | A degrading source's reliability drops and the engine adapts |
| Attribution accuracy | Top suspect vs known cause on synthetic cases |
| Tamper test | The verifier detects an altered record |

Results will be added here once the first replay is complete.

## Tech Stack (proposed)

**Backend:** Python 3.11+, FastAPI, NetworkX, SQLite, scikit-learn, NumPy/SciPy, YAML policies, pytest.
**Frontend:** React + TypeScript (Vite), SVG with Framer Motion, D3 for layout and scales, CSS variables from the design tokens.

## Project Structure (proposed)

```
panchnama/
├── README.md
├── PRD.md
├── data/                  # cached replay datasets (real + synthetic, labelled)
├── policies/              # YAML policy rules
├── backend/
│   ├── collectors/        # one module per evidence signal
│   ├── graph/             # evidence graph and provenance
│   ├── conflicts/         # conflict detector
│   ├── policy/            # policy engine
│   ├── decision/          # aggregation, calibration, decision core
│   ├── gaps/              # missing-evidence and value-of-information
│   ├── trace/             # schema, hash chain, verifier
│   ├── outcomes/          # ingestor and replay simulator
│   ├── attribution/       # error attributor
│   ├── learning/          # reliability, calibration, drift
│   └── api/               # FastAPI app (REST + event stream)
├── frontend/
│   ├── src/tokens/        # palette, type and spacing tokens
│   ├── src/screens/       # Panchnama, Tarazu, Sabha, Bahi
│   ├── src/components/    # record clauses, seals, scale, seats
│   └── src/lib/           # seal generator, counterfactual recompute
├── eval/                  # baseline and experiments
└── tests/
```

## Getting Started *(planned)*

Commands below are placeholders and will be finalised once the code exists.

```bash
# 1. Clone and install the backend
git clone <repo-url>
cd panchnama
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt

# 2. Load the cached replay dataset
python -m backend.outcomes.load_data --repo <owner/repo>

# 3. Start the API (includes the replay simulator)
uvicorn backend.api.main:app --reload

# 4. Start the interface
cd frontend && npm install && npm run dev

# 5. Verify the audit chain
python -m backend.trace.verify
```

## Roadmap

1. Data pipeline, outcome labelling, synthetic generator, trace schema, design tokens
2. Evidence collectors, graph, conflict detector, policy engine, decision core
3. Gap analyzer, counterfactual, hash-chained trace store and verifier
4. Hero UI: Panchnama record with seal, and Tarazu with live recomputation
5. Outcome ingestor, error attributor, reliability and calibration updater, drift detection
6. Bahi timeline with tamper demo, and Sabha with reliability rings
7. Baseline and experiments
8. Demo script and submission

**Priority if time is short:** the engine, the Panchnama screen, the seal, and Tarazu come first. Sabha and Bahi polish are stretch goals.

## Limitations (stated up front)

- Outcome labels from public repos are noisy: a revert does not always mean the release was bad. The labelling rule is documented and tested for sensitivity.
- Error attribution produces ranked suspects, not certainty.
- This is a hackathon prototype, not a production deployment tool.
- The hash chain gives tamper evidence, not tamper prevention, and involves no blockchain.
- The interface targets desktop and presentation screens, in English only.

## Hackathon Context

| | |
|---|---|
| Event | SpectoV National Hackathon SNH'26 |
| Track | Artificial Intelligence |
| Problem | SNH-AI-05: TrustChain AI, Self-Auditing AI Decision Engine |
| Domain | Software release and PR-merge gatekeeping |

## Team

- Somyaa
- *(add teammates)*

## License

*(to be decided, for example MIT)*
