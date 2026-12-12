"""Rebuild the graph from nodes.txt.gz and edges.txt.gz and run option 3 on it.

    CANDIDATE=betweenness.py python check_evidence_graph.py OUTDIR RESULTS.jsonl
Prints whether the 25 plotted scores equal the ones measured on the export.
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import os
import sys

import networkx as nx

outdir, results_path = sys.argv[1:]
graph = nx.Graph()
with gzip.open(f"{outdir}/nodes.txt.gz", "rt") as handle:
    graph.add_nodes_from(int(line) for line in handle)
with gzip.open(f"{outdir}/edges.txt.gz", "rt") as handle:
    graph.add_edges_from(tuple(map(int, line.split())) for line in handle)
spec = importlib.util.spec_from_file_location("candidate", os.environ["CANDIDATE"])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
scores = module.sampled_betweenness(graph, sample_size=2_000, seed=42)
top = sorted(graph, key=lambda node: (-graph.degree(node), node))[:25]
measured = next(json.loads(line)["top25"] for line in open(results_path) if json.loads(line)["method"] == "opt3")
mine = [scores[node] for node in top]
print(json.dumps({"nodes": graph.number_of_nodes(), "edges": graph.number_of_edges(), "identical_top25": mine == measured,
                  "max_abs_diff": max(abs(a - b) for a, b in zip(mine, measured))}))
