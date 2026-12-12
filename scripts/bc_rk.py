"""Betweenness centrality by shortest-path sampling (Riondato and
Kornaropoulos, WSDM 2014 / DMKD 2016) with a balanced bidirectional BFS per
sample (the path sampler of KADABRA, Borassi and Natale, ESA 2016).

    estimate(graph, epsilon, delta, seed) -> {node: normalized betweenness}

The values are on the scale of ``networkx.betweenness_centrality(G)``
(``normalized=True``, ``endpoints=False``, undirected): every estimate is
within ``epsilon`` of it with probability at least ``1 - delta`` (all nodes
at once), whatever the graph size. The sample size depends only on
``epsilon``, ``delta`` and an upper bound of the vertex diameter (the most
vertices on a shortest path).
"""

from __future__ import annotations

import math
import random
from collections.abc import Hashable

import networkx as nx

# The universal constant of the VC-dimension sample bound (RK use 0.5).
_C = 0.5


def vertex_diameter_bound(graph: nx.Graph, rng: random.Random) -> int:
    """An upper bound of the vertex diameter: per component, twice the
    eccentricity of one of its nodes plus one (for a component of a single
    BFS layer structure, its size is a bound too: the smaller is kept)."""
    bound = 1
    for component in nx.connected_components(graph):
        if len(component) <= 2:
            bound = max(bound, len(component))
            continue
        start = next(iter(component))
        eccentricity = max(nx.single_source_shortest_path_length(graph, start).values())
        bound = max(bound, min(2 * eccentricity + 1, len(component)))
    return bound


def sample_size(vertex_diameter: int, epsilon: float, delta: float) -> int:
    vc = math.floor(math.log2(max(vertex_diameter - 2, 1))) + 1
    return math.ceil(_C / epsilon**2 * (vc + math.log(1 / delta)))


def _expand(graph, frontier, dist, sigma, level):
    """One BFS layer: the next frontier, with distances and path counts."""
    nxt = []
    for x in frontier:
        sx = sigma[x]
        for y in graph._adj[x]:
            d = dist.get(y)
            if d is None:
                dist[y] = level + 1
                sigma[y] = sx
                nxt.append(y)
            elif d == level + 1:
                sigma[y] += sx
    return nxt


def _back(graph, node, dist, sigma, rng: random.Random) -> list[Hashable]:
    """A shortest path from ``node`` back to its BFS root, each one with the
    same probability (predecessors weighed by their path counts)."""
    path = []
    while dist[node] > 0:
        target = dist[node] - 1
        preds = [p for p in graph._adj[node] if dist.get(p) == target]
        weights = [sigma[p] for p in preds]
        node = rng.choices(preds, weights)[0]
        path.append(node)
    return path


def sample_path(graph: nx.Graph, s, t, rng: random.Random) -> list[Hashable] | None:
    """The inner vertices of a uniformly random shortest s-t path, or None
    when t is not reachable."""
    dist_s, sigma_s, front_s, level_s = {s: 0}, {s: 1}, [s], 0
    dist_t, sigma_t, front_t, level_t = {t: 0}, {t: 1}, [t], 0
    degree = graph.degree
    while front_s and front_t:
        # Expand the side whose frontier has fewer edges to scan.
        if sum(degree(x) for x in front_s) <= sum(degree(x) for x in front_t):
            front_s = _expand(graph, front_s, dist_s, sigma_s, level_s)
            level_s += 1
            met = [y for y in front_s if y in dist_t]
        else:
            front_t = _expand(graph, front_t, dist_t, sigma_t, level_t)
            level_t += 1
            met = [y for y in front_t if y in dist_s]
        if met:
            weights = [sigma_s[y] * sigma_t[y] for y in met]
            middle = rng.choices(met, weights)[0]
            inner = _back(graph, middle, dist_s, sigma_s, rng)[:-1][::-1]
            if middle != s and middle != t:
                inner.append(middle)
            inner += _back(graph, middle, dist_t, sigma_t, rng)[:-1]
            return inner
    return None


def estimate(
    graph: nx.Graph, epsilon: float, delta: float = 0.1, seed: int = 42
) -> tuple[dict[Hashable, float], dict[str, int]]:
    rng = random.Random(seed)
    nodes = list(graph.nodes)
    n = len(nodes)
    vd = vertex_diameter_bound(graph, rng)
    r = sample_size(vd, epsilon, delta)
    counts: dict[Hashable, int] = dict.fromkeys(nodes, 0)
    for _ in range(r):
        s, t = rng.sample(nodes, 2)
        inner = sample_path(graph, s, t, rng)
        if inner:
            for w in inner:
                counts[w] += 1
    scale = n / (n - 2) / r if n > 2 else 0.0
    return {v: c * scale for v, c in counts.items()}, {"vertex_diameter": vd, "samples": r}
