#!/bin/bash
W=/home/ec2-user/ukg-i1-finish
A=/home/ec2-user/ukg-graph-audit
DATA=$A/runs/s8000/cache/pipeline-6b17b8fc-20261211_134223_f97079/visualization/visualization_data.json
while [ ! -e $W/render-baseline.done ]; do sleep 10; done
mkdir -p $W/render-candidate
for i in 1 2 3; do
  echo "$(date -u +%FT%TZ) start render-candidate $i" >> $W/timeline.log
  PYTHONPATH=$A/after-i1-sparse OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 /usr/bin/time -v taskset -c 20 $A/repo/.venv/bin/run-visualization --config-path $A/runs/s8000/config.yaml --data-path $DATA --renderers static --output-directory $W/render-candidate/viz$i > $W/render-candidate/out$i.txt 2> $W/render-candidate/err$i.txt
  echo "$(date -u +%FT%TZ) end   render-candidate $i rc=$?" >> $W/timeline.log
  sha256sum $W/render-candidate/viz$i/*.html > $W/render-candidate/sha256-$i.txt
done
touch $W/render-candidate.done
