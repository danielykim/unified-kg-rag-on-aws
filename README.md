# Measurements for the static betweenness issue

These files support an issue on `awslabs/unified-kg-rag-on-aws` about the cost of sampled betweenness in the default static visualization. They are not part of the project.

## Conditions

- Baseline code: `awslabs/unified-kg-rag-on-aws@af824973bc9cc65ee8c32e8ba2b5e942023019cf`
- Option 3 code: branch `fix/batched-sampled-betweenness` of this fork, commit `62e6c29d80ad9edc62e0ef14d4b2369d63c41749`
- Host: Amazon EC2 c8i.16xlarge, Amazon Linux 2023, Intel Xeon 6975P-C, 64 logical CPUs
- Software: Python 3.13.15, NetworkX 3.6.1, NumPy 2.4.6, SciPy 1.17.1, rustworkx 0.18.1
- Date: 2026-12-12, 13:16 to 14:45 UTC
- Each arm ran in a fresh process pinned to one CPU with `taskset`. Each graph had five rounds, and the order of the arms alternated by round. Every method used seed 42.
- Other processes ran on the host during the measurements. The pinned cores were idle when the runs started.

## Methods

| Name in the files | Meaning |
|---|---|
| `nx2000` | Current behaviour: NetworkX exact at or below 2,000 nodes, else `k=2000` |
| `nx500` | NetworkX exact at or below 2,000 nodes, else `k=500` |
| `opt3` | The batched sparse module of the option 3 branch, with the same sources and seed as `nx2000` |
| `opt5` | NetworkX exact at or below 2,000 nodes, else shortest-path sampling (`scripts/bc_rk.py`, epsilon 0.01, delta 0.1) |
| `exact` | NetworkX exact betweenness, the reference for the small graphs |
| `rx` | rustworkx exact betweenness on eight pinned CPUs |

## Files

| Path | Content |
|---|---|
| `graph/nodes.txt.gz`, `graph/edges.txt.gz` | Topology of the 74,368-node graph. It came from the repository's local ingestion path with the fake model server and a synthetic vocabulary. It contains no text. A node id is the rank of the original id in sorted order. The files keep the node order and the edge order of the measured graph |
| `graph/plotted-25.csv` | The 25 nodes that the static chart plots: degree, exact score and the score of each method at seed 42 |
| `results/results-export.jsonl` | One row for each run on the 74,368-node graph |
| `results/results-small.jsonl` | One row for each run on the threshold, deep and public graphs |
| `results/summary.jsonl` | Medians, ranges and errors computed by `scripts/analyze.py` |
| `results/full-render.txt` | Times, log lines and HTML hashes of full `run-visualization --renderers static` runs |
| `results/issue-script-output.txt` | Output of the script in the issue, with 10,000 and with 74,368 nodes |
| `scripts/` | The scripts that produced the files. The shell scripts contain the paths of the benchmark host |

## Earlier runs of 2026-12-11

`results/2026-12-11/` and `scripts/2026-12-11/` hold the earlier runs on the same host and export. The issue takes these figures from them: the `nx-parallel` run, the NetworKit KADABRA and exact runs, the 5.6 s render with betweenness off, the error ranges over seeds 42 to 44, and the 9 min 47 s median of the current behaviour on that day.

- `i1-five-rounds.jsonl`: five rounds of the current behaviour against `scripts/2026-12-11/bc_sparse.py`, an earlier version of the batched kernel
- `ksweep-s8000-static-top25.jsonl`: errors for `k` of 200, 500 and 2,000 at seeds 42 to 44, computed with `bc_sparse.py`
- `rk-s8000.jsonl`: shortest-path sampling at seeds 42 to 44
- `nxparallel-s8000.json` and `.stderr`: one `nx-parallel` 0.4 run. The script was piped to Python and not saved, and the worker count was not recorded
- `networkit-kadabra-*.jsonl`, `kadabra-*.json*`: NetworKit 11.3 KADABRA runs and the comparison of 1 and 8 threads
- `networkit-exact-s8000.json` and `.stderr`: one NetworKit 11.3 exact run on 8 threads. The script was piped to Python and not saved
- `viz-default-off.err`: one render with `calculate_betweenness: false`, not pinned

The exact scores of the 74,368-node graph came from `bc_sparse.py` with every node as a source. NetworKit 11.3 exact betweenness agreed with them within 2e-12 relative, and rustworkx 0.18.1 agreed within 2e-12 relative.

## How to repeat one arm

```bash
python -m venv venv && venv/bin/pip install networkx==3.6.1 numpy scipy
git clone https://github.com/danielykim/unified-kg-rag-on-aws fork
git -C fork checkout 62e6c29d80ad9edc62e0ef14d4b2369d63c41749
CANDIDATE=fork/unified_kg_rag/domain/ingestion/betweenness.py RK=scripts/bc_rk.py \
  taskset -c 31 venv/bin/python scripts/arm.py path:3000 opt3 1 /tmp
```

`scripts/check_evidence_graph.py` rebuilds the 74,368-node graph from the two graph files and runs option 3 on it. On the benchmark host the 25 plotted scores were identical to the ones measured on the original export.

The public graph is the [SNAP Facebook combined graph](https://snap.stanford.edu/data/ego-Facebook.html). It is not copied here.
