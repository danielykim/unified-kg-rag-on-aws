"""Brandes betweenness with batched sparse matrix products (the
linear-algebra form of Brandes' algorithm: Kepner and Gilbert, "Graph
Algorithms in the Language of Linear Algebra", SIAM 2011, ch. 6; Buluc and
Gilbert's Combinatorial BLAS batched betweenness).

    betweenness(G, k=None, seed=None, batch=64) -> {node: value}

The same values as ``networkx.betweenness_centrality(G, k=k, seed=seed)``
for an unweighted undirected graph (``normalized=True``,
``endpoints=False``): the same sources (``random.Random(seed).sample`` of
the node list, as networkx's ``py_random_state`` draws them), the same
per-source dependencies, the same rescaling; only the order of the float
additions differs. Each batch of sources runs one breadth-first search per
source at once: a level is one product of the adjacency matrix with an
n x batch dense matrix, and the dependency accumulation goes back level by
level the same way.
"""

from __future__ import annotations

import random
from collections.abc import Hashable

import networkx as nx
import numpy as np
import scipy.sparse as sp
from networkx.algorithms.centrality.betweenness import _rescale


def _sources(graph: nx.Graph, k: int | None, seed: int | None) -> list[Hashable]:
    nodes = list(graph.nodes())
    if k is None:
        return nodes
    return random.Random(seed).sample(nodes, k)


def adjacency_of(graph: nx.Graph) -> tuple[list[Hashable], sp.csr_array]:
    nodes = list(graph.nodes())
    adjacency = nx.to_scipy_sparse_array(graph, nodelist=nodes, weight=None, format="csr")
    adjacency.data[:] = 1.0  # unweighted, a parallel edge counted once
    adjacency = sp.csr_array(adjacency, dtype=np.float64)
    adjacency.setdiag(0)
    adjacency.eliminate_zeros()
    return nodes, adjacency


def accumulate(adjacency: sp.csr_array, sources: list[int], batch: int = 16) -> np.ndarray:
    """Brandes' summed dependencies of ``sources`` (node indices) on every
    node, before rescaling."""
    n = adjacency.shape[0]
    total = np.zeros(n)
    for start in range(0, len(sources), batch):
        block = np.array(sources[start : start + batch])
        b = len(block)
        columns = np.arange(b)
        sigma = np.zeros((n, b))
        sigma[block, columns] = 1.0
        depth = np.full((n, b), -1, dtype=np.int32)
        depth[block, columns] = 0
        frontier = sigma.copy()
        level = 0
        while True:
            reached = adjacency @ frontier
            new = (reached > 0) & (depth < 0)
            if not new.any():
                break
            level += 1
            depth[new] = level
            sigma[new] = reached[new]
            frontier = np.where(new, reached, 0.0)
        delta = np.zeros((n, b))
        safe_sigma = np.where(sigma > 0, sigma, 1.0)
        for d in range(level, 0, -1):
            at = depth == d
            spread = adjacency @ np.where(at, (1.0 + delta) / safe_sigma, 0.0)
            before = depth == d - 1
            delta[before] += sigma[before] * spread[before]
        delta[block, columns] = 0.0  # a source is no inner vertex of its paths
        total += delta.sum(axis=1)
    return total


def betweenness(
    graph: nx.Graph, k: int | None = None, seed: int | None = None, batch: int = 16
) -> dict[Hashable, float]:
    nodes, adjacency = adjacency_of(graph)
    n = len(nodes)
    index = {v: i for i, v in enumerate(nodes)}
    if k == n:  # as networkx: the same result, without sampling
        k = None
    chosen = _sources(graph, k, seed)
    total = accumulate(adjacency, [index[s] for s in chosen], batch)
    # networkx's own rescaling (normalized, undirected, endpoints=False).
    return _rescale(
        {v: float(total[i]) for i, v in enumerate(nodes)},
        n,
        normalized=True,
        directed=False,
        endpoints=False,
        sampled_nodes=None if k is None else chosen,
    )
