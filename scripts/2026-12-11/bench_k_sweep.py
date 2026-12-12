"""Source-sampled Brandes (the current GraphAnalyzer estimator, computed with
bc_sparse: the same values as networkx) against an exact reference, by k.

    python bench_k_sweep.py VISUALIZATION_DATA.json EXACT.json --k 200,500,2000 --seeds 3
"""
import argparse, json, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bc_sparse, bench_betweenness

ap = argparse.ArgumentParser(); ap.add_argument("data"); ap.add_argument("exact")
ap.add_argument("--k", default="200,500,2000"); ap.add_argument("--seeds", type=int, default=3)
a = ap.parse_args()
g = bench_betweenness.load(a.data)
top = sorted(g, key=lambda n: -g.degree(n))[: bench_betweenness.TOP]
ref = json.load(open(a.exact)); exact = ref["all"]
assert ref["top_degrees"] == [g.degree(n) for n in top]
rank_ref = sorted(top, key=lambda n: -exact[n])
for k in [int(x) for x in a.k.split(",")]:
    for s in range(a.seeds):
        t = time.perf_counter(); bc = bc_sparse.betweenness(g, k=k, seed=42 + s); sec = time.perf_counter() - t
        rel = [abs(bc[n] - exact[n]) / exact[n] for n in top if exact[n] > 0]
        rank_got = sorted(top, key=lambda n: -bc[n])
        print(json.dumps({"k": k, "seed": 42 + s, "sparse_seconds": round(sec, 2), "max_rel_error": round(max(rel), 4),
              "median_rel_error": round(statistics.median(rel), 4), "top5_same": rank_ref[:5] == rank_got[:5]}), flush=True)
