#!/usr/bin/env bash
# 给 oplot 造一个 benchmark：每个命令跑三次，取平均。
set -e
cd "$(dirname "$0")"
PY=$(command -v python3)
for cand in "$HOME/.venv/pptenv/bin/python" python3; do
  if "$cand" -c 'import numpy,pandas,matplotlib,scipy,skimage' >/dev/null 2>&1; then PY="$cand"; break; fi
done
OUT=$(mktemp -d)
trap 'rm -rf "$OUT"' EXIT

printf '%-10s %8s %8s %8s %8s\n' 命令 第1次 第2次 第3次 平均
for name in heatmap volcano boxplot kde entropy pca roc violin; do
  case $name in
    heatmap) f=expression.csv ;;
    volcano) f=deg.csv ;;
    boxplot|violin) f=groups.csv ;;
    kde)     f=points.csv ;;
    entropy) f=matrix.csv ;;
    pca)     f=pca.csv ;;
    roc)     f=roc.csv ;;
  esac
  t=()
  for i in 1 2 3; do
    s=$(date +%s%N)
    "$PY" -m oplot.cli "$name" "examples/$f" "$OUT" >/dev/null 2>&1
    e=$(date +%s%N)
    t+=($(( (e - s) / 1000000 )))
  done
  avg=$(( (${t[0]} + ${t[1]} + ${t[2]}) / 3 ))
  printf '%-10s %7sms %7sms %7sms %7sms\n' "$name" "${t[0]}" "${t[1]}" "${t[2]}" "$avg"
done
