"""Run one I1 betweenness arm in a fresh process.

Usage:
    python i1_arm.py DATA.json current|sparse ROUND

The input is the exported visualization graph. Both arms use the same 2,000
source vertices and seed as GraphAnalyzer on a graph above its automatic
sample threshold. The sparse arm implements the same Brandes recurrence and
NetworkX rescaling in bc_sparse.py. Loading the JSON and building the graph
happen before the timer.
"""

from __future__ import annotations

import hashlib
import json
import resource
import sys
import time
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bc_sparse  # noqa: E402
import bench_betweenness  # noqa: E402

K = 2_000
SEED = 42


def result_digest(scores: dict[str, float]) -> str:
    """A stable digest of node ids and scores rounded past reported precision."""
    rows = [f"{node}\0{scores[node]:.14g}" for node in sorted(scores)]
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def main() -> None:
    if len(sys.argv) != 4 or sys.argv[2] not in {"current", "sparse"}:
        raise SystemExit(__doc__)
    data, side, round_text = sys.argv[1:]
    graph = bench_betweenness.load(data)
    baseline_rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    started = time.perf_counter()
    if side == "current":
        scores = nx.betweenness_centrality(graph, k=K, seed=SEED)
    else:
        scores = bc_sparse.betweenness(graph, k=K, seed=SEED, batch=8)
    seconds = time.perf_counter() - started
    peak_rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    top = sorted(graph, key=lambda node: (-graph.degree(node), node))[:25]
    print(
        json.dumps(
            {
                "round": int(round_text),
                "side": side,
                "nodes": graph.number_of_nodes(),
                "edges": graph.number_of_edges(),
                "k": K,
                "seed": SEED,
                "seconds": seconds,
                "rss_before_mib": baseline_rss_kib / 1024,
                "peak_rss_mib": peak_rss_kib / 1024,
                "rss_delta_mib": (peak_rss_kib - baseline_rss_kib) / 1024,
                "score_sum": sum(scores.values()),
                "score_digest_14g": result_digest(scores),
                "top25": [scores[node] for node in top],
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
