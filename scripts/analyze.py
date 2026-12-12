"""Summarize the I1 finishing measurements. Prints JSON lines."""
from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

W = Path(sys.argv[1])
REFERENCE = json.load(open(sys.argv[2]))


def rows(name):
    path = W / name
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def timing(rs):
    secs = [r["seconds"] for r in rs]
    return {"runs": len(secs), "median": round(statistics.median(secs), 2), "min": round(min(secs), 2), "max": round(max(secs), 2)}


def rel(values, reference):
    pairs = [(v, r) for v, r in zip(values, reference, strict=True) if r > 0]
    errs = [abs(v - r) / r for v, r in pairs]
    return {"median_rel": round(statistics.median(errs), 4), "max_rel": round(max(errs), 4), "nodes_with_nonzero_reference": len(errs)}


export = rows("results-export.jsonl")
by = defaultdict(list)
for r in export:
    by[r["method"]].append(r)
ref_top = REFERENCE["reference_top"]
for method, rs in by.items():
    out = {"graph": "export", "method": method, **timing(rs), "python": rs[0]["python"], "networkx": rs[0]["networkx"], "affinity": rs[0]["affinity"],
           "digests": len({r["digest"] for r in rs}), "load1_max": max(r["load1_before"] for r in rs), **rel(rs[0]["top25"], ref_top)}
    for key in ("samples", "vertex_diameter", "rustworkx", "rayon_threads", "max_relative_difference_vs_reference", "max_absolute_difference_vs_reference"):
        if key in rs[0]:
            out[key] = rs[0][key]
    if method == "opt3" and by.get("nx2000"):
        base = by["nx2000"][0]["top25"]
        out["max_rel_diff_vs_nx2000_top25"] = max(abs(a - b) / b for a, b in zip(rs[0]["top25"], base, strict=True) if b > 0)
    print(json.dumps(out))

small = rows("results-small.jsonl")
groups = defaultdict(list)
for r in small:
    groups[(r["graph"], r["method"])].append(r)
scores_dir = W / "scores"


def scores(graph_key, method):
    for path in scores_dir.glob(f"scores-*-{method}.json"):
        if graph_key in path.name:
            return json.load(open(path))
    return None


for (graph, method), rs in sorted(groups.items()):
    timed = [r for r in rs if r["round"] > 0] or rs
    out = {"graph": graph, "method": method, "nodes": rs[0]["nodes"], "edges": rs[0]["edges"], "sampled": rs[0]["sampled"], **timing(timed)}
    key = graph.replace(":", "-").replace(".txt", "")
    exact = scores(key, "exact")
    mine = scores(key, method)
    if exact and mine and method != "exact":
        out["max_abs_error_all_nodes"] = max(abs(mine[n] - exact[n]) for n in exact)
        exact_top = [groups[(graph, "exact")][0]["top25"]][0]
        out.update(rel(rs[0]["top25"], exact_top))
    if method == "opt3":
        base = scores(key, "nx2000")
        if base and mine:
            out["max_rel_diff_vs_nx2000_all_nodes"] = max((abs(mine[n] - base[n]) / base[n] for n in base if base[n] > 0), default=0.0)
            out["max_abs_diff_vs_nx2000_all_nodes"] = max(abs(mine[n] - base[n]) for n in base)
    for k in ("samples", "vertex_diameter"):
        if k in rs[0]:
            out[k] = rs[0][k]
    print(json.dumps(out))
