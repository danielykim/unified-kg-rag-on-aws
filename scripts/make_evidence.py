"""Write a topology-only copy of the measured graph and the plotted scores.

    python make_evidence.py EXPORT.json REFERENCE.json RESULTS.jsonl OUTDIR

Node ids become integers: the rank of the original id in sorted order, so ties by id keep their order.
nodes.txt lists the integers in the export's node order and edges.txt lists the edges in the export's
edge order, so a graph rebuilt from the two files has the same iteration order as the measured graph.
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path

import networkx as nx

export, reference_path, results_path, outdir = sys.argv[1:]
out = Path(outdir)
out.mkdir(parents=True, exist_ok=True)
data = json.load(open(export))
ids = [str(node["id"]) for node in data["nodes"]]
graph = nx.Graph()
graph.add_nodes_from(ids)
edges = [(str(edge["source"]), str(edge["target"])) for edge in data["edges"]]
graph.add_edges_from(edges)
order = list(graph)  # node order of the measured graph (nodes first, then any node only seen in an edge)
rank = {node: position for position, node in enumerate(sorted(order))}
with gzip.open(out / "nodes.txt.gz", "wt") as handle:
    handle.writelines(f"{rank[node]}\n" for node in order)
with gzip.open(out / "edges.txt.gz", "wt") as handle:
    handle.writelines(f"{rank[a]} {rank[b]}\n" for a, b in edges)

reference = json.load(open(reference_path))
top = sorted(graph, key=lambda node: (-graph.degree(node), node))[:25]
assert reference["top_degrees"] == [graph.degree(node) for node in top]
rows = {}
for line in open(results_path):
    row = json.loads(line)
    if row["round"] == 1 or row["method"] not in rows:
        rows[row["method"]] = row["top25"]
with open(out / "plotted-25.csv", "w", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(["node", "degree", "exact", "networkx_k2000_seed42", "networkx_k500_seed42", "option3_seed42", "option5_seed42"])
    for position, node in enumerate(top):
        writer.writerow([rank[node], graph.degree(node), repr(reference["all"][node]), repr(rows["nx2000"][position]),
                         repr(rows["nx500"][position]), repr(rows["opt3"][position]), repr(rows["opt5"][position])])
print(json.dumps({"nodes": graph.number_of_nodes(), "edges": graph.number_of_edges(), "edge_rows": len(edges),
                  "self_loops": nx.number_of_selfloops(graph), "components": nx.number_connected_components(graph)}))
