#!/bin/bash
# Measurement lanes for the I1 issue. Reads the audit root, writes only under $W.
#   run_lanes.sh lane1|lane2
set -u
W=/home/ec2-user/ukg-i1-finish
A=/home/ec2-user/ukg-graph-audit
PY=$A/repo/.venv/bin/python
export CANDIDATE=$A/after-i1-sparse/unified_kg_rag/domain/ingestion/betweenness.py
export RK=$A/bench/bc_rk.py
export REFERENCE=$A/results/bc-exact-sparse-s8000.json
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
EXPORT=export:$A/runs/s8000/cache/pipeline-6b17b8fc-20261211_134223_f97079/visualization/visualization_data.json
SNAP=snap:$A/repos/snap-facebook/facebook_combined.txt
mkdir -p "$W/scores"

arm() { # cpu graph method round outfile
  echo "$(date -u +%FT%TZ) start cpu=$1 $2 $3 round=$4" >> "$W/timeline.log"
  taskset -c "$1" "$PY" "$W/arm.py" "$2" "$3" "$4" "$W/scores" >> "$5" 2>> "$W/errors.log"
  echo "$(date -u +%FT%TZ) end   cpu=$1 $2 $3 round=$4 rc=$?" >> "$W/timeline.log"
}

lane1() { # the 74,368-node export on CPU 31 (sibling 63)
  for r in 1 2 3 4 5; do
    if [ $((r % 2)) -eq 1 ]; then order="nx2000 opt3 nx500 opt5"; else order="opt5 nx500 opt3 nx2000"; fi
    for m in $order; do arm 31 "$EXPORT" "$m" "$r" "$W/results-export.jsonl"; done
  done
  touch "$W/lane1.done"
}

lane2() { # threshold, deep and public graphs on CPU 15 (sibling 47)
  for g in ba:2000 ba:2001 ba:3000 path:3000 lollipop:50:2950 grid:55 "$SNAP"; do
    arm 15 "$g" exact 0 "$W/results-small.jsonl"
  done
  for r in 1 2 3 4 5; do arm 15 ba:2000 nx2000 "$r" "$W/results-small.jsonl"; done
  for g in ba:2001 ba:3000; do
    for r in 1 2 3 4 5; do
      if [ $((r % 2)) -eq 1 ]; then order="nx2000 nx500 opt3 opt5"; else order="opt5 opt3 nx500 nx2000"; fi
      for m in $order; do arm 15 "$g" "$m" "$r" "$W/results-small.jsonl"; done
    done
  done
  for g in grid:55 "$SNAP" path:3000 lollipop:50:2950; do
    for r in 1 2 3 4 5; do
      if [ $((r % 2)) -eq 1 ]; then order="nx2000 opt3 opt5"; else order="opt5 opt3 nx2000"; fi
      for m in $order; do arm 15 "$g" "$m" "$r" "$W/results-small.jsonl"; done
    done
  done
  touch "$W/lane2.done"
}

"$1"
