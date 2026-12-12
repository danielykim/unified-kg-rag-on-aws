"""Measure production graph libraries as alternatives for I1.

Usage:
    python bench_networkit_i1.py DATA.json EXACT.json approx|kadabra EPSILON SEED

The timer includes the NetworkX-to-NetworKit conversion because
run-visualization already holds a NetworkX graph. It reports the algorithm
time separately. Scores are compared with exact normalized betweenness for
the 25 nodes that StaticRenderer displays (highest degree, then id).
"""

from __future__ import annotations

import json
import resource
import statistics
import sys
import time
from pathlib import Path

import networkit as nk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bench_betweenness  # noqa: E402


def main() -> None:
    if len(sys.argv) != 6 or sys.argv[3] not in {"approx", "kadabra"}:
        raise SystemExit(__doc__)
    data, exact_path, variant, epsilon_text, seed_text = sys.argv[1:]
    epsilon, seed = float(epsilon_text), int(seed_text)
    graph = bench_betweenness.load(data)
    nodes = list(graph)
    top = sorted(graph, key=lambda node: -graph.degree(node))[:25]
    exact_doc = json.loads(Path(exact_path).read_text())
    exact = exact_doc["all"]
    nk.setNumberOfThreads(1)
    nk.setSeed(seed, True)
    rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    started = time.perf_counter()
    nk_graph = nk.nxadapter.nx2nk(graph)
    converted = time.perf_counter()
    if variant == "approx":
        algorithm = nk.centrality.ApproxBetweenness(
            nk_graph,
            epsilon=epsilon,
            delta=0.1,
            universalConstant=1.0,
        )
    else:
        algorithm = nk.centrality.KadabraBetweenness(
            nk_graph,
            err=epsilon,
            delta=0.1,
            deterministic=True,
        )
    algorithm.run()
    finished = time.perf_counter()
    scores = algorithm.scores()
    # NetworKit normalizes an undirected graph over ordered source-target
    # pairs. NetworkX counts each unordered pair once, so its normalized
    # values are half as large. Compare one definition by converting here.
    if not graph.is_directed():
        scores = [score / 2.0 for score in scores]
    index = {node: i for i, node in enumerate(nodes)}
    relative_errors = [
        abs(scores[index[node]] - exact[node]) / exact[node]
        for node in top
        if exact[node] > 0
    ]
    absolute_errors = [abs(scores[index[node]] - exact[node]) for node in top]
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(
        json.dumps(
            {
                "variant": variant,
                "epsilon": epsilon,
                "delta": 0.1,
                "seed": seed,
                "nodes": graph.number_of_nodes(),
                "edges": graph.number_of_edges(),
                "conversion_seconds": converted - started,
                "algorithm_seconds": finished - converted,
                "total_seconds": finished - started,
                "rss_delta_mib": (peak - rss_before) / 1024,
                "median_relative_error_top25": statistics.median(relative_errors),
                "max_relative_error_top25": max(relative_errors),
                "max_absolute_error_top25": max(absolute_errors),
                "threads": nk.getCurrentNumberOfThreads(),
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
