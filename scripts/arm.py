"""One fresh-process betweenness arm for the I1 issue measurements.

    python arm.py GRAPH METHOD ROUND OUTDIR

GRAPH   export:PATH | snap:PATH | ba:N | path:N | lollipop:M:N | grid:SIDE
METHOD  nx2000  current behaviour: exact at or below the threshold, else NetworkX k=2000
        nx500   option 2: exact at or below the threshold, else NetworkX k=500
        opt3    option 3: the final candidate module (NetworkX at or below the threshold)
        opt5    option 5: exact at or below the threshold, else shortest-path sampling (bc_rk)
        exact   NetworkX exact, the reference for small graphs
        rx      rustworkx exact

The graph is built before the timer. Every method uses seed 42. Prints one JSON line.
Environment: CANDIDATE (path of betweenness.py), RK (path of bc_rk.py), REFERENCE (exact scores of
the export graph, bc-exact-sparse-s8000.json).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import platform
import sys
import time
from pathlib import Path

import networkx as nx

THRESHOLD = 2_000
SEED = 42
TOP = 25
DUMP_LIMIT = 5_000


def load_module(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(spec: str) -> nx.Graph:
    kind, _, rest = spec.partition(":")
    if kind == "export":
        data = json.load(open(rest))
        graph = nx.Graph()
        for node in data["nodes"]:
            graph.add_node(str(node["id"]))
        for edge in data["edges"]:
            graph.add_edge(str(edge["source"]), str(edge["target"]))
        return graph
    if kind == "snap":
        return nx.read_edgelist(rest, nodetype=int)
    if kind == "ba":
        return nx.barabasi_albert_graph(int(rest), 3, seed=7)
    if kind == "path":
        return nx.path_graph(int(rest))
    if kind == "lollipop":
        clique, tail = rest.split(":")
        return nx.lollipop_graph(int(clique), int(tail))
    if kind == "grid":
        side = int(rest)
        return nx.convert_node_labels_to_integers(nx.grid_2d_graph(side, side))
    raise SystemExit(f"unknown graph {spec}")


def prepare(graph: nx.Graph, method: str):
    """Return (callable, info). Imports and module loading happen here, outside the timer."""
    n = graph.number_of_nodes()
    sampled = n > THRESHOLD
    info: dict = {"sampled": sampled}
    if method == "exact" or (not sampled and method in {"nx2000", "nx500", "opt5"}):
        return (lambda: nx.betweenness_centrality(graph, seed=SEED)), info
    if method == "nx2000":
        return (lambda: nx.betweenness_centrality(graph, k=2_000, seed=SEED)), info
    if method == "nx500":
        return (lambda: nx.betweenness_centrality(graph, k=500, seed=SEED)), info
    if method == "opt3":
        import numpy  # noqa: F401
        import scipy.sparse  # noqa: F401

        candidate = load_module(os.environ["CANDIDATE"], "candidate_betweenness")
        size = 2_000 if sampled else None
        return (lambda: candidate.sampled_betweenness(graph, sample_size=size, seed=SEED)), info
    if method == "opt5":
        rk = load_module(os.environ["RK"], "bc_rk")

        def call():
            scores, extra = rk.estimate(graph, 0.01, 0.1, seed=SEED)
            info.update(extra)
            return scores

        return call, info
    if method == "rx":
        import rustworkx as rx

        info["rustworkx"] = rx.__version__
        info["rayon_threads"] = os.environ.get("RAYON_NUM_THREADS", "default")

        def call():
            converted = rx.networkx_converter(graph)
            values = rx.betweenness_centrality(converted, normalized=True, endpoints=False)
            order = list(graph.nodes())
            return {order[i]: values[i] for i in range(len(order))}

        return call, info
    raise SystemExit(f"unknown method {method}")


def main() -> None:
    spec, method, round_text, outdir = sys.argv[1:]
    graph = build(spec)
    call, info = prepare(graph, method)
    load_before = os.getloadavg()[0]
    started = time.perf_counter()
    scores = call()
    seconds = time.perf_counter() - started
    top = sorted(graph, key=lambda node: (-graph.degree(node), node))[:TOP]
    row = {
        "graph": spec.split("/")[-1] if spec.startswith(("export:", "snap:")) else spec,
        "kind": spec.partition(":")[0],
        "method": method,
        "round": int(round_text),
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "seconds": seconds,
        "load1_before": load_before,
        "load1_after": os.getloadavg()[0],
        "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
        "python": platform.python_version(),
        "networkx": nx.__version__,
        "score_sum": sum(scores.values()),
        "digest": hashlib.sha256(
            "\n".join(f"{node}\0{scores[node]:.14g}" for node in sorted(scores)).encode()
        ).hexdigest(),
        "top25": [scores[node] for node in top],
        **info,
    }
    reference_path = os.environ.get("REFERENCE")
    if spec.startswith("export:") and reference_path and method in {"rx", "exact"}:
        reference = json.load(open(reference_path))["all"]
        diffs = [
            abs(scores[node] - value) / value for node, value in reference.items() if value > 0
        ]
        row["max_relative_difference_vs_reference"] = max(diffs)
        row["max_absolute_difference_vs_reference"] = max(
            abs(scores[node] - value) for node, value in reference.items()
        )
    if graph.number_of_nodes() <= DUMP_LIMIT:
        name = spec.replace(":", "-").replace("/", "_")
        target = Path(outdir) / f"scores-{name}-{method}.json"
        if not target.exists():
            target.write_text(json.dumps({str(node): scores[node] for node in graph}))
    print(json.dumps(row, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
