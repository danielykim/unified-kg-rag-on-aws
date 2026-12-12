set -eu
REPRO=$(mktemp -d)
trap 'rm -rf "$REPRO"' EXIT
cd "$REPRO"
git clone -q https://github.com/awslabs/unified-kg-rag-on-aws repo
cd repo
git checkout -q af824973bc9cc65ee8c32e8ba2b5e942023019cf
uv sync -q
uv run python - <<'PY'
import time

import networkx as nx

from unified_kg_rag.domain.ingestion.graph_analyzer import GraphAnalyzer
from unified_kg_rag.domain.models import Config

graph = nx.barabasi_albert_graph(10_000, 3, seed=7)
for enabled in (True, False):
    config = Config()
    config.graph.visualization.centrality.calculate_betweenness = enabled
    started = time.perf_counter()
    GraphAnalyzer(config, graph).calculate_centrality()
    print(f"calculate_betweenness={enabled}: {time.perf_counter() - started:.2f} s")
PY
