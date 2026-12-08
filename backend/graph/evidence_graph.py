"""Typed NetworkX Evidence Graph builder and JSON exporter (PRD Section 7.2)."""

from __future__ import annotations

from typing import Any, Optional, Sequence

import networkx as nx

from backend.trace.schema import ConflictItem, EvidenceItem, OutcomeRecord, PolicyResult


def build_evidence_graph(
    release_id: str,
    evidence: Sequence[EvidenceItem],
    conflicts: Sequence[ConflictItem],
    policies: Sequence[PolicyResult],
    outcome: Optional[OutcomeRecord] = None,
) -> dict[str, Any]:
    """Construct a typed evidence graph for a release and export nodes/edges as JSON."""
    graph = nx.DiGraph()

    release_node = f"release:{release_id}"
    graph.add_node(release_node, kind="Release", label=release_id)

    ev_by_id: dict[str, EvidenceItem] = {item.id: item for item in evidence}

    for item in evidence:
        sig_node = f"signal:{item.signal}"
        if not graph.has_node(sig_node):
            graph.add_node(
                sig_node,
                kind="Signal",
                label=item.signal,
                reliability=item.reliability,
            )

        ev_node = f"evidence:{item.id}"
        graph.add_node(
            ev_node,
            kind="Evidence",
            label=f"{item.id} ({item.signal})",
            signal=item.signal,
            direction=item.direction,
            reliability=item.reliability,
            contribution=item.contribution,
            source=item.provenance.source,
            fetched_at=item.provenance.fetched_at,
            synthetic=item.provenance.synthetic,
            degraded=item.provenance.degraded,
        )
        graph.add_edge(
            ev_node,
            sig_node,
            relation="derived_from",
            weight=item.reliability,
        )
        relation = "supports" if item.direction == "safe" else "affects"
        graph.add_edge(
            ev_node,
            release_node,
            relation=relation,
            weight=item.contribution,
        )

        if item.signal == "diff_risk":
            churn = float(item.value.get("fragile_module_churn", 0.0))
            if churn > 0.3 or bool(item.value.get("has_migration", False)):
                mod_node = "module:touched_core_module"
                graph.add_node(
                    mod_node,
                    kind="Module",
                    label="touched_core_module",
                    fragile_churn=churn,
                )
                graph.add_edge(
                    ev_node,
                    mod_node,
                    relation="affects",
                    weight=round(churn, 3),
                )

    for conflict in conflicts:
        if len(conflict.items) >= 2:
            a, b = conflict.items[0], conflict.items[1]
            if a in ev_by_id and b in ev_by_id:
                graph.add_edge(
                    f"evidence:{a}",
                    f"evidence:{b}",
                    relation="contradicts",
                    description=conflict.description,
                )

    for pol in policies:
        pol_node = f"policy:{pol.id}"
        graph.add_node(
            pol_node,
            kind="Policy",
            label=pol.id,
            result=pol.result,
            policy_type=pol.type,
        )
        graph.add_edge(
            pol_node,
            release_node,
            relation="blocked_by" if pol.result == "fail" else "supports",
            weight=1.0 if pol.result == "fail" else -0.5,
        )

    if outcome is not None:
        out_node = f"outcome:{outcome.kind}"
        graph.add_node(
            out_node,
            kind="Outcome",
            label=f"{outcome.status} ({outcome.kind})",
            status=outcome.status,
            recorded_at=outcome.recorded_at,
        )
        graph.add_edge(release_node, out_node, relation="affects", weight=1.0)

    nodes = [{"id": node_id, **attrs} for node_id, attrs in graph.nodes(data=True)]
    edges = [
        {"source": u, "target": v, **attrs} for u, v, attrs in graph.edges(data=True)
    ]
    return {"nodes": nodes, "edges": edges}
