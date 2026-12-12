"""One fresh-process KADABRA determinism arm."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import networkit as nk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_betweenness  # noqa: E402


def main() -> None:
    data, threads_text = sys.argv[1:]
    threads = int(threads_text)
    graph = bench_betweenness.load(data)
    nk_graph = nk.nxadapter.nx2nk(graph)
    nk.setNumberOfThreads(threads)
    nk.setSeed(42, True)
    started = time.perf_counter()
    run = nk.centrality.KadabraBetweenness(
        nk_graph,
        err=0.005,
        delta=0.1,
        deterministic=True,
    )
    run.run()
    values = run.scores()
    print(
        json.dumps(
            {
                "threads": threads,
                "seconds": time.perf_counter() - started,
                "digest": hashlib.sha256(
                    json.dumps(values, separators=(",", ":")).encode()
                ).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
