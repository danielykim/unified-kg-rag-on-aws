#!/bin/sh
# Five fresh-process, interleaved rounds of the current and sparse I1 arms.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/.." && pwd)
data=${1:?usage: run_i1_rounds.sh VISUALIZATION_DATA.json OUTPUT.jsonl}
out=${2:?usage: run_i1_rounds.sh VISUALIZATION_DATA.json OUTPUT.jsonl}
: > "$out"

run_arm() {
    round=$1
    side=$2
    echo "round=$round side=$side started=$(date -u +%FT%TZ)" >&2
    taskset -c "${I1_CPU:-31}" "$root/repo/.venv/bin/python" \
        "$here/i1_arm.py" "$data" "$side" "$round" >> "$out"
    echo "round=$round side=$side finished=$(date -u +%FT%TZ)" >&2
}

round=1
while [ "$round" -le 5 ]; do
    if [ $((round % 2)) -eq 1 ]; then
        run_arm "$round" current
        run_arm "$round" sparse
    else
        run_arm "$round" sparse
        run_arm "$round" current
    fi
    round=$((round + 1))
done
