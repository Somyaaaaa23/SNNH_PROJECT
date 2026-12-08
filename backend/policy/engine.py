"""Declarative YAML Policy Engine (PRD Section 7.5)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import yaml

from backend.trace.schema import EvidenceItem, PolicyResult

DEFAULT_POLICY_PATH = (
    Path(__file__).resolve().parents[2] / "policies" / "default_policies.yaml"
)


@dataclass(frozen=True)
class PolicyEvaluation:
    """Evaluated policy outcomes, hard failure IDs, and aggregate soft risk penalty."""

    results: list[PolicyResult]
    hard_failures: list[str]
    soft_failures: list[str]
    soft_risk_penalty: float


def load_policies(policy_path: Path = DEFAULT_POLICY_PATH) -> list[dict[str, Any]]:
    """Load declarative policy definitions from YAML."""
    if not policy_path.exists():
        return []
    raw = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
    policies = raw.get("policies", [])
    if not isinstance(policies, list):
        raise ValueError("YAML 'policies' key must contain a list")
    return policies


def _check_clause(
    clause: dict[str, Any], by_signal: dict[str, EvidenceItem]
) -> bool:
    """Return True if the failure condition in `clause` is triggered."""
    sig = str(clause.get("signal", ""))
    field = str(clause.get("field", ""))
    item = by_signal.get(sig)
    if item is None or field not in item.value:
        return False

    val = item.value[field]
    if "equals" in clause:
        return val == clause["equals"]
    if "gt" in clause:
        return float(val) > float(clause["gt"])
    if "gte" in clause:
        return float(val) >= float(clause["gte"])
    if "lt" in clause:
        return float(val) < float(clause["lt"])
    if "lte" in clause:
        return float(val) <= float(clause["lte"])
    if "threshold" in clause:
        return float(val) > float(clause["threshold"])
    return False


def _rule_triggered(
    rule: dict[str, Any], by_signal: dict[str, EvidenceItem]
) -> bool:
    if "any_gt" in rule:
        return any(_check_clause(c, by_signal) for c in rule["any_gt"])
    if "any" in rule:
        return any(_check_clause(c, by_signal) for c in rule["any"])
    if "all" in rule:
        clauses = rule["all"]
        return bool(clauses) and all(_check_clause(c, by_signal) for c in clauses)
    return False


def evaluate_policies(
    evidence: Sequence[EvidenceItem],
    policy_path: Path = DEFAULT_POLICY_PATH,
) -> PolicyEvaluation:
    """Evaluate YAML policies against the available evidence."""
    by_signal: dict[str, EvidenceItem] = {item.signal: item for item in evidence}
    definitions = load_policies(policy_path)

    results: list[PolicyResult] = []
    hard_failures: list[str] = []
    soft_failures: list[str] = []
    soft_penalty = 0.0

    for pol in definitions:
        pol_id = str(pol["id"])
        pol_type = str(pol.get("type", "soft"))
        required = pol.get("required_signals", [])

        # Do not falsely mark a rule as "pass" when required signals were not supplied.
        if required and not all(sig in by_signal for sig in required):
            continue

        triggered_failure = _rule_triggered(pol.get("rule", {}), by_signal)
        result_str = "fail" if triggered_failure else "pass"
        results.append(
            PolicyResult(
                id=pol_id,
                result=result_str,
                type="hard" if pol_type == "hard" else "soft",
            )
        )
        if triggered_failure:
            if pol_type == "hard":
                hard_failures.append(pol_id)
            else:
                soft_failures.append(pol_id)
                soft_penalty += float(pol.get("risk_penalty", 0.30))

    return PolicyEvaluation(
        results=results,
        hard_failures=hard_failures,
        soft_failures=soft_failures,
        soft_risk_penalty=round(soft_penalty, 4),
    )
