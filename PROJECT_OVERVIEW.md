# Panchnama — Project Overview & Architecture Guide

> **Tagline:** *Most software release gates only say "pass" or "fail." Panchnama writes down **why**, **how sure it is**, **which witnesses it trusted**, and **learns when it was wrong**.*

Built for the **SpectoV National Hackathon SNH'26 (AI Track · Problem SNH-AI-05: TrustChain AI)**.

---

## 1. What Is Panchnama?

Every time a software team prepares to ship new code (a pull request or release candidate), someone—or an automated gate—has to answer one high-stakes question: **Is this safe to release to users right now?**

**Panchnama** is a **self-auditing AI release gate**. Instead of giving an opaque thumbs-up or thumbs-down, it acts like a courtroom scribe drawing up an official on-the-spot record (a *panchnama*) witnessed by every piece of engineering evidence (*panch*):

- **What it outputs:** One of four actionable verdicts—`SHIP`, `SHIP_WITH_CANARY` (roll out gradually to a small slice of users), `HOLD`, or `NEED_MORE_EVIDENCE` (refuse to guess when key signals are missing)—paired with a failure probability (`p_fail`), an uncertainty range, and a complete machine-readable **audit trace**.
- **What happens after shipping:** When real-world production outcomes arrive later (a clean run, or a rollback, hotfix, or outage), Panchnama compares what it predicted against what actually happened, **assigns blame to the specific cause** (error attribution), and **adjusts how much it trusts each evidence source** in future decisions.

*Note on naming:* A **panchnama** is a formal Hindi legal/civic term for an attested record of findings signed by witnesses on the spot. In this product, Hindi-origin terms (*Panchnama*, *Panch*, *Muhar*, *Tarazu*, *Sabha*, *Bahi*) serve as memorable domain vocabulary alongside plain-English explanations; the entire product interface is English-only.

---

## 2. Why Does This Project Exist? (The Problem)

Modern software teams already run automated checks—unit tests, code coverage, static security scanners, dependency audits, and peer code reviews. Yet bad releases still break production. Why?

1. **Signals are individually noisy and often lie by omission:**
   - Tests are green, *but the test suite has flaky tests or skipped the changed module.*
   - Code coverage went up, *but the newly added lines have weak assertions.*
   - Static analysis reports zero issues, *but the code change touches a historically fragile payment or auth file.*
   - A huge pull request received two quick approvals in two minutes.
2. **Existing CI/CD gates are blind and static:**
   - Standard gates rely on rigid `if/else` rules or human gut feeling.
   - When a bad release slips through, a standard gate cannot tell you *which signal misled you*, *which signals disagreed*, *what missing check would have mattered most*, or *whether a trusted tool has silently gone stale*.
3. **No accountability trail:**
   - Once a decision is made, logs scroll away and nobody has a tamper-evident record linking the evidence seen at merge time to the incident that happened 24 hours later.

---

## 3. How Panchnama Solves It

Panchnama treats release gating as **evidence-based reasoning under uncertainty** with a **closed learning loop**:

### Step A — Gather and Weigh the Witnesses (*Evidence & Provenance*)
Each signal (test results, coverage, static analysis, diff risk, dependency risk, review quality) is normalized into an **Evidence Item** carrying:
- **Direction:** Does it point `safe`, `risky`, or `neutral`?
- **Provenance:** Exactly where it came from, when it was fetched, which run produced it, and whether it is real or synthetic.
- **Reliability:** A learned trust score between `0.0` and `1.0` for that specific source.
- **Contribution:** A signed **log-odds** score showing how strongly this witness pushed the failure risk up (`+`) or down (`-`), scaled by the source's reliability.

### Step B — Surface Disagreements & Blind Spots *(Planned Engine Modules)*
- **Evidence Graph:** Links the release, touched code modules, signals, evidence items, policies, and eventual outcomes into a queryable graph.
- **Conflict Detection:** When reliable witnesses point in opposite directions (e.g., tests are 100% green while diff risk in a fragile module is high), Panchnama explicitly flags the conflict and **widens its uncertainty band** instead of blindly averaging signals together.
- **Policy Guardrails:** Declarative YAML rules evaluate hard and soft compliance constraints (e.g., *no critical vulnerabilities*, *migrations require two approvals*).
- **Value-of-Information (VoI) Gap Analysis:** Lists missing or stale signals ranked by how much each missing piece would reduce uncertainty. If critical evidence is missing, Panchnama **fails safely** to `NEED_MORE_EVIDENCE`—never a silent `SHIP`.

### Step C — Calibrated Verdict & Counterfactual Explanation
- Reliability-weighted log-odds contributions are combined into a failure probability (`p_fail`) with an uncertainty interval (`[low, high]`).
- **Counterfactual Audit *(planned)*:** Answers *"What is the smallest change in evidence that would flip this verdict?"* so developers know exactly what to fix or verify.

### Step D — Cryptographic Sealing (*Hash Chain & Muhar*)
- Every audit trace is serialized deterministically and sealed with a SHA-256 hash linking it to the previous record:
  $$\text{record\_hash} = \text{SHA256}(\text{prev\_hash} \parallel \text{canonical\_json}(\text{record\_without\_hash}))$$
- Original records are **never edited**. Post-release outcomes and error attributions are appended later as linked **amendment records**, preserving the unbroken chain.
- A deterministic visual **Muhar** (wax-style witness seal) is generated directly from `record_hash`: the same hash always stamps the exact same seal, and altering a single character in the database breaks that seal and every link after it.

### Step E — Closed-Loop Learning & Error Attribution *(Planned Phase 5)*
When delayed post-release outcomes arrive (`GOOD` vs `BAD`—such as a rollback, hotfix, or incident):
1. **Error Attribution:** If the verdict and reality disagreed, Panchnama ranks suspect causes:
   - `SOURCE_UNRELIABLE` (a trusted signal pointed the wrong way, e.g., a flaky test suite reported green)
   - `MISSING_EVIDENCE` (an absent signal mattered)
   - `POLICY_GAP` (no rule covered the failure mode)
   - `MISCALIBRATION` (probabilities were over- or under-confident)
   - `UNFORESEEABLE` (no available signal could reasonably predict it)
2. **Reliability & Calibration Updates:** Updates each source's Beta trust score (`Beta(α, β)`), refits probability calibration (isotonic / Platt scaling), and raises a **drift alert** if a source silently degrades over time.

---

## 4. Why Panchnama Is Unique

| Traditional Release Gate | Panchnama |
|---|---|
| Binary "Pass / Fail" with opaque rule output | 4-state verdict (`SHIP`, `SHIP_WITH_CANARY`, `HOLD`, `NEED_MORE_EVIDENCE`) with calibrated `p_fail` and uncertainty interval |
| Silently passes when a check is skipped or missing | Safe-failure abstention (`NEED_MORE_EVIDENCE`) ranked by Value of Information *(VoI planned)* |
| Averages conflicting signals away | Explicitly flags conflicts and widens uncertainty *(Conflict Detector planned)* |
| Treats every signal as equally trustworthy forever | Learns per-source reliability over time and detects silent source drift *(Phase 5)* |
| No post-mortem credit assignment | Evidence-level error attribution with ranked suspects *(Phase 5)* |
| Mutable CI logs | Append-only SHA-256 hash-chained JSON audit records with deterministic Muhar seals *(no blockchain overhead)* |
| Generic monitoring dashboard | Audit-first visual metaphors: *Panchnama* (record), *Tarazu* (interactive scale), *Sabha* (council of sources), *Bahi* (ledger timeline) |

---

## 5. System Architecture

### End-to-End Pipeline

```text
CI / VCS / Scanners (or Seeded Synthetic Replay Generator)
        │
        ▼
┌──────────────────┐   ┌────────────────┐   ┌─────────────────┐
│ Evidence         │──▶│ Evidence Graph │──▶│ Conflict        │
│ Collector        │   │ (+ provenance) │   │ Detector        │
└──────────────────┘   └────────────────┘   └────────┬────────┘
                                                     │
       ┌──────────────────┐   ┌───────────────────┐  ▼
       │ Gap Analyzer     │──▶│ Decision Core     │◀── Policy Engine
       │ (VoI ranking)    │   │ (log-odds/sigmoid)│    (YAML rules)
       └──────────────────┘   └─────────┬─────────┘
                                        ▼
                             ┌────────────────────┐
                             │ Audit Trace Store  │ (SQLite, SHA-256 hash-chained)
                             └─────────┬──────────┘
                                       │
       Outcomes (clean / rollback / hotfix / incident)
                                       ▼
┌──────────────┐   ┌──────────────────┐   ┌──────────────────────┐
│ Outcome      │──▶│ Error Attributor │──▶│ Reliability +        │
│ Ingestor     │   │ (ranked suspects)│   │ Calibration Updater  │──┐
└──────────────┘   └──────────────────┘   └──────────────────────┘  │
       ▲                                                            │
       └──────────── feeds updated weights back into scoring ◀──────┘
```

### Repository Structure & Current Implementation Status

| Module / Directory | Purpose | Current Status |
|---|---|---|
| `backend/trace/` | PRD Section 9 Pydantic schema, JSON Schema validator, SQLite append-only hash-chained store, CLI chain verifier (`verify.py`) | **Implemented** |
| `backend/collectors/normalizer.py` | Evidence signal normalizer with provenance metadata | **Implemented** |
| `backend/graph/evidence_graph.py` | NetworkX typed Evidence Graph (`Release`, `Signal`, `Evidence`, `Module`, `Policy`, `Outcome`) with JSON export | **Implemented** |
| `backend/conflicts/detector.py` | Opposing-signal Conflict Detector with uncertainty interval widening | **Implemented** |
| `backend/policy/engine.py` & `policies/` | Declarative YAML Policy Engine (hard overrides & soft risk penalties) | **Implemented** |
| `backend/gaps/voi.py` | Value-of-Information Gap Analyzer ranking absent signals | **Implemented** |
| `backend/decision/` | Reliability-weighted log-odds Decision Core, safe `NEED_MORE_EVIDENCE` fallback, and Counterfactual "smallest flip" solver | **Implemented** |
| `backend/outcomes/` | Seeded 6-signal synthetic release generator (with mid-replay degraded-source injection) + delayed-outcome ingestor | **Implemented** |
| `backend/attribution/attributor.py` | Evidence-level Error Attributor ranking causes across `SOURCE_UNRELIABLE`, `MISSING_EVIDENCE`, `POLICY_GAP`, `MISCALIBRATION`, `UNFORESEEABLE` | **Implemented** |
| `backend/learning/updater.py` | SQLite-persisted `Beta(α, β)` reliability posteriors, Platt logistic calibration, and rolling-agreement drift detection | **Implemented** |
| `backend/api/main.py` | FastAPI REST API for single gating, 10-release replay, graph export, outcome amendments, tamper demo, sources & eval summary | **Implemented** |
| `frontend/src/tokens/` | Luxury editorial palette (off-white + blush pink + olive green & espresso brown gradients) with Cormorant Garamond & Times New Roman typography | **Implemented** |
| `frontend/src/lib/muhar.ts` | Deterministic SVG Muhar seal generator from `record_hash` | **Implemented** |
| `frontend/src/screens/` | All 4 screens: **Panchnama** (record & seal), **Tarazu** (interactive scale), **Sabha** (source council), **Bahi** (ledger, tamper demo & baseline benchmark) | **Implemented** |
| `eval/metrics.py` | Static baseline gate comparison, ECE, Brier score, catch rate & false-hold rate | **Implemented** |
| `tests/` & `frontend/src/**/__tests__/` | Pytest backend suite, Vitest frontend suite, and luxury design-token linter | **Implemented & Passing** |

---

## 6. Glossary of Key Terms

- **Panchnama:** Both the platform and the formal, clause-by-clause audit record generated for a release.
- **Panch:** The evidence witnesses (test suites, coverage, scanners, diff metrics, dependencies, reviews) put on the record.
- **Muhar:** A unique geometric seal deterministically derived from a record's `record_hash`.
- **Tarazu *(planned screen)*:** "The scale"—interactive evidence-weighing view for testing counterfactual what-ifs.
- **Sabha *(planned screen)*:** "The council"—view of each source's reliability ring, conflicts, and drift alerts.
- **Bahi *(planned screen)*:** "The ledger"—chronological timeline of decisions, delayed outcomes, and the linked seal chain.
- **Log-Odds Contribution:** How much an evidence item shifts the odds of release failure, weighted by how trustworthy that source is.
- **Safe Failure (`NEED_MORE_EVIDENCE`):** Built-in guardrail ensuring missing or insufficient evidence never silently defaults to `SHIP`.
- **Hash Chain:** Cryptographic linking where each record's hash depends on the previous record's hash, making retroactive tampering immediately detectable.
