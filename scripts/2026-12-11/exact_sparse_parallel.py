"""Exact betweenness of an exported graph with bc_sparse.accumulate, the
sources split over worker processes; the output in bench_betweenness.py's
reference format (``reference_top``) plus every node's value (``all``).

    python exact_sparse_parallel.py VISUALIZATION_DATA.json OUT.json --workers N
"""

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from networkx.algorithms.centrality.betweenness import _rescale

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bc_sparse  # noqa: E402
import bench_betweenness  # noqa: E402

ADJ = None


def _init(path):
    global ADJ
    _, ADJ = bc_sparse.adjacency_of(bench_betweenness.load(path))


def _part(sources):
    return bc_sparse.accumulate(ADJ, sources)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    graph = bench_betweenness.load(a.data)
    nodes, _ = bc_sparse.adjacency_of(graph)
    n = len(nodes)
    chunks = [list(range(i, n, a.workers * 4)) for i in range(a.workers * 4)]
    t = time.perf_counter()
    total = np.zeros(n)
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(a.data,)) as pool:
        for part in pool.map(_part, chunks):
            total += part
    seconds = time.perf_counter() - t
    exact = _rescale({v: float(total[i]) for i, v in enumerate(nodes)}, n, normalized=True, directed=False, endpoints=False)
    top = sorted(graph.nodes, key=lambda v: (-graph.degree(v), v))[: bench_betweenness.TOP]
    json.dump({"nodes": n, "edges": graph.number_of_edges(), "top_degrees": [graph.degree(v) for v in top],
               "reference": {"kind": "exact (bc_sparse)", "seconds_wall": seconds, "workers": a.workers},
               "reference_top": [exact[v] for v in top], "all": exact}, open(a.out, "w"))
    print(json.dumps({"seconds_wall": seconds, "workers": a.workers}))


if __name__ == "__main__":
    main()
