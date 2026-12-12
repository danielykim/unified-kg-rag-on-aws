# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: Apache-2.0
"""Unweighted betweenness centrality with batched sparse Brandes searches."""

from __future__ import annotations

import math
import random
from typing import Any, cast

import networkx as nx

_BATCH_SIZE = 8


def _sampled_nodes(
    graph: nx.Graph,
    sample_size: int,
    seed: int,
) -> list[Any]:
    return random.Random(seed).sample(list(graph), sample_size)


def _dependencies(
    adjacency: Any,
    sources: list[int],
) -> Any:
    import numpy as np  # noqa: PLC0415 - loaded only when the optional metric runs

    node_count = adjacency.shape[0]
    total = np.zeros(node_count)
    for start in range(0, len(sources), _BATCH_SIZE):
        source_block = np.asarray(sources[start : start + _BATCH_SIZE])
        columns = np.arange(len(source_block))
        path_counts = np.zeros((node_count, len(source_block)))
        path_counts[source_block, columns] = 1.0
        depth = np.full((node_count, len(source_block)), -1, dtype=np.int32)
        depth[source_block, columns] = 0
        frontier = path_counts.copy()
        level = 0
        while True:
            reached = adjacency @ frontier
            new = (reached > 0) & (depth < 0)
            if not new.any():
                break
            level += 1
            depth[new] = level
            path_counts[new] = reached[new]
            frontier = np.where(new, reached, 0.0)

        dependency = np.zeros_like(path_counts)
        safe_counts = np.where(path_counts > 0, path_counts, 1.0)
        for current_depth in range(level, 0, -1):
            at_depth = depth == current_depth
            spread = adjacency @ np.where(
                at_depth,
                (1.0 + dependency) / safe_counts,
                0.0,
            )
            predecessors = depth == current_depth - 1
            dependency[predecessors] += path_counts[predecessors] * spread[predecessors]
        dependency[source_block, columns] = 0.0
        total += dependency.sum(axis=1)
    return total


def _rescale(
    scores: dict[Any, float],
    node_count: int,
    sampled_nodes: list[Any],
) -> dict[Any, float]:
    possible_sources = node_count - 1
    if possible_sources < 2:
        return scores
    sample_count = len(sampled_nodes)
    source_scale = (
        1.0 / ((sample_count - 1) * (possible_sources - 1))
        if sample_count > 1
        else math.nan
    )
    other_scale = 1.0 / (sample_count * (possible_sources - 1))
    source_set = set(sampled_nodes)
    return {
        node: value * (source_scale if node in source_set else other_scale)
        for node, value in scores.items()
    }


def sampled_betweenness(
    graph: nx.Graph,
    *,
    sample_size: int | None,
    seed: int,
) -> dict[Any, float]:
    """Return NetworkX-compatible unweighted normalized betweenness.

    ``sample_size`` has the same meaning as ``networkx.betweenness_centrality``
    ``k``. The graph-analysis caller passes an undirected ``nx.Graph``.
    """
    nodes = list(graph)
    if not nodes:
        return {}
    if sample_size is None or sample_size == len(nodes):
        return cast(
            dict[Any, float],
            nx.betweenness_centrality(graph, seed=seed),
        )
    import scipy.sparse as sp  # type: ignore[import-untyped]  # noqa: PLC0415

    chosen = _sampled_nodes(graph, sample_size, seed)
    index = {node: position for position, node in enumerate(nodes)}
    adjacency = nx.to_scipy_sparse_array(
        graph,
        nodelist=nodes,
        weight=None,
        format="csr",
        dtype=float,
    )
    adjacency.data.fill(1.0)
    adjacency = sp.csr_array(adjacency)
    adjacency.setdiag(0)
    adjacency.eliminate_zeros()
    values = _dependencies(adjacency, [index[node] for node in chosen])
    scores = {node: float(values[position]) for position, node in enumerate(nodes)}
    return _rescale(scores, len(nodes), chosen)
