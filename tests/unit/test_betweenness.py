# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: Apache-2.0
"""Equivalence tests for batched sparse betweenness."""

from __future__ import annotations

import math
import random

import networkx as nx
import pytest

from unified_kg_rag.domain.ingestion.betweenness import sampled_betweenness

pytestmark = pytest.mark.unit


def _assert_same(
    graph: nx.Graph,
    sample_size: int | None,
    seed: int,
) -> None:
    expected = nx.betweenness_centrality(graph, k=sample_size, seed=seed)
    actual = sampled_betweenness(graph, sample_size=sample_size, seed=seed)
    assert actual.keys() == expected.keys()
    for node in graph:
        if math.isnan(expected[node]):
            assert math.isnan(actual[node])
        else:
            assert actual[node] == pytest.approx(expected[node], abs=1e-12)


@pytest.mark.parametrize(
    "graph",
    [
        nx.path_graph(12),
        nx.star_graph(11),
        nx.disjoint_union(nx.path_graph(8), nx.star_graph(6)),
        nx.Graph([(0, 0), (0, 1), (1, 2)]),
        nx.empty_graph(8),
    ],
)
@pytest.mark.parametrize("sample_size", [None, 1, 3])
def test_matches_networkx_on_graph_shapes(
    graph: nx.Graph,
    sample_size: int | None,
) -> None:
    _assert_same(graph, sample_size, 42)


def test_sampled_mode_does_not_call_networkx(mocker) -> None:
    networkx_call = mocker.patch(
        "unified_kg_rag.domain.ingestion.betweenness.nx.betweenness_centrality",
        side_effect=AssertionError("sampled mode called the Python source loop"),
    )
    result = sampled_betweenness(nx.path_graph(12), sample_size=3, seed=42)
    networkx_call.assert_not_called()
    assert result.keys() == set(range(12))


def test_exact_mode_keeps_the_networkx_path(mocker) -> None:
    graph = nx.path_graph(4)
    expected = dict.fromkeys(graph, 0.25)
    networkx_call = mocker.patch(
        "unified_kg_rag.domain.ingestion.betweenness.nx.betweenness_centrality",
        return_value=expected,
    )
    assert sampled_betweenness(graph, sample_size=None, seed=42) == expected
    networkx_call.assert_called_once_with(graph, seed=42)


def test_sample_size_above_node_count_matches_networkx_error() -> None:
    graph = nx.path_graph(4)
    with pytest.raises(ValueError, match="Sample larger than population"):
        sampled_betweenness(graph, sample_size=5, seed=42)


def test_matches_networkx_on_seeded_random_graphs() -> None:
    generator = random.Random(20261211)
    for _ in range(20):
        size = generator.randint(2, 80)
        graph = nx.gnp_random_graph(
            size,
            generator.uniform(0.0, 0.15),
            seed=generator.randrange(1_000_000),
        )
        sample_size = generator.choice([1, min(3, size), min(10, size), size])
        _assert_same(graph, sample_size, generator.randrange(1_000_000))


def test_matches_networkx_when_shortest_path_counts_exceed_float_integer_range() -> (
    None
):
    graph = nx.Graph()
    previous = ["source"]
    for level in range(40):
        current = [f"{level}:{position}" for position in range(3)]
        graph.add_edges_from((left, right) for left in previous for right in current)
        previous = current
    graph.add_edges_from((node, "target") for node in previous)
    _assert_same(graph, 10, 42)
