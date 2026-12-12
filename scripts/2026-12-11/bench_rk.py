"""Shortest-path sampling betweenness (bc_rk.py) against a reference.

    python bench_rk.py VISUALIZATION_DATA.json REFERENCE.json --epsilon 0.01,0.005 \
        [--seeds 3]

REFERENCE.json is bench_betweenness.py's output for the same graph: its
``reference_top`` are the values of the 25 highest-degree nodes (exact
Brandes, or a large-k mean). Prints, per epsilon and seed, the time, the
sample size and the relative and absolute errors on those 25 nodes.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bc_rk  # noqa: E402
import bench_betweenness  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("reference")
    ap.add_argument("--epsilon", default="0.01,0.005")
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    graph = bench_betweenness.load(a.data)
    top = sorted(graph.nodes, key=lambda n: (-graph.degree(n), n))[: bench_betweenness.TOP]
    ref = json.load(open(a.reference))
    reference = dict(zip(top, ref["reference_top"], strict=True))
    assert ref["top_degrees"] == [graph.degree(n) for n in top]
    for eps in [float(x) for x in a.epsilon.split(",")]:
        for s in range(a.seeds):
            t = time.perf_counter()
            bc, info = bc_rk.estimate(graph, eps, 0.1, seed=42 + s)
            seconds = time.perf_counter() - t
            rel = [abs(bc[n] - reference[n]) / reference[n] for n in top if reference[n] > 0]
            ab = [abs(bc[n] - reference[n]) for n in top]
            print(
                json.dumps(
                    {
                        "epsilon": eps,
                        "seed": 42 + s,
                        "seconds": round(seconds, 2),
                        **info,
                        "max_rel_error": round(max(rel), 4),
                        "median_rel_error": round(statistics.median(rel), 4),
                        "max_abs_error": round(max(ab), 5),
                    }
                ),
                flush=True,
            )


if __name__ == "__main__":
    main()
