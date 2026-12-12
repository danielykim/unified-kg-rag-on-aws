"""Sampled betweenness on an exported graph: time and error by pivot count.

    python bench_betweenness.py VISUALIZATION_DATA.json --k 50,200,2000 \
        [--reference exact|K] [--seeds 3] [--out FILE]

The graph is the one run-visualization builds from the export (every node
and edge, as ``_render_context`` does). For each ``k``,
``networkx.betweenness_centrality(G, k=k, seed=s)`` as GraphAnalyzer calls
it (``normalized`` default), timed, for ``--seeds`` seeds. The error is
measured on what the static renderer shows: the 25 nodes of highest
degree (``TOP_CENTRALITY_NODES``, ties by id): per node, the relative
error against the reference (exact Brandes, or the mean over the seeds at
a larger k), and the largest of them. Writes one JSON document.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time

import networkx as nx

TOP = 25


def load(path: str) -> nx.Graph:
    data = json.load(open(path))
    graph = nx.Graph()
    for node in data["nodes"]:
        graph.add_node(str(node["id"]))
    for edge in data["edges"]:
        graph.add_edge(str(edge["source"]), str(edge["target"]))
    return graph


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--k", default="50,100,200,500,2000")
    ap.add_argument("--reference", default="exact")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--out")
    a = ap.parse_args()
    graph = load(a.data)
    top = sorted(graph, key=lambda node: -graph.degree(node))[:TOP]
    result: dict = {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "top_degrees": [graph.degree(n) for n in top],
    }
    t = time.perf_counter()
    if a.reference == "exact":
        reference = nx.betweenness_centrality(graph)
        result["reference"] = {"kind": "exact", "seconds": time.perf_counter() - t}
    else:
        k_ref = int(a.reference)
        runs = [nx.betweenness_centrality(graph, k=k_ref, seed=40 + s) for s in range(a.seeds)]
        reference = {n: statistics.fmean(r[n] for r in runs) for n in top}
        result["reference"] = {
            "kind": f"mean of {a.seeds} seeds at k={k_ref}",
            "seconds": (time.perf_counter() - t) / a.seeds,
        }
    result["reference_top"] = [reference[n] for n in top]
    rows = []
    for k in [int(x) for x in a.k.split(",")]:
        for s in range(a.seeds):
            t = time.perf_counter()
            bc = nx.betweenness_centrality(graph, k=k, seed=42 + s)
            seconds = time.perf_counter() - t
            errors = [
                abs(bc[n] - reference[n]) / reference[n] for n in top if reference[n] > 0
            ]
            rank_ref = sorted(top, key=lambda n: -reference[n])
            rank_got = sorted(top, key=lambda n: -bc[n])
            rows.append(
                {
                    "k": k,
                    "seed": 42 + s,
                    "seconds": seconds,
                    "max_rel_error": max(errors),
                    "median_rel_error": statistics.median(errors),
                    "top5_same": rank_ref[:5] == rank_got[:5],
                }
            )
            print(json.dumps(rows[-1]), flush=True)
    result["rows"] = rows
    if a.out:
        json.dump(result, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
