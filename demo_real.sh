#!/usr/bin/env bash
# 用真数据跑一遍——不是合成的干净小表。
#
#   ./demo_real.sh            # 输出到 out_real/
#   ./demo_real.sh mydir/     # 输出到 mydir/
#
# 数据来源见 examples/real/README.md
set -euo pipefail

OUT=${1:-out_real}
cd "$(dirname "$0")"

# 跟 demo.sh 用同一套找解释器的办法
pick_python() {
  for cand in "${PYTHON:-}" "$HOME/.venv/pptenv/bin/python" python3 python; do
    [ -z "$cand" ] && continue
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -c 'import numpy,pandas,matplotlib,scipy' >/dev/null 2>&1; then
      echo "$cand"; return 0
    fi
  done
  echo "python3"; return 1
}
PY=$(pick_python) || { echo "没找到带 numpy/pandas/matplotlib/scipy 的 python"; exit 1; }
mkdir -p "$OUT"

echo "→ boxplot  三个物种的体重        (Palmer penguins)"
$PY -m oplot.cli boxplot examples/real/penguins_mass.csv "$OUT"

echo "→ violin   同样的数据，换个看法"
$PY -m oplot.cli violin  examples/real/penguins_mass.csv "$OUT"

echo "→ pca      四个形态测量          (Palmer penguins)"
$PY -m oplot.cli pca     examples/real/penguins_pca.csv  "$OUT"

echo "→ kde      喙长 × 体重           (Palmer penguins)"
$PY -m oplot.cli kde     examples/real/penguins_kde.csv  "$OUT"

echo "→ roc      良恶性 vs 平均半径    (WDBC, UCI)"
$PY -m oplot.cli roc     examples/real/wdbc_roc.csv      "$OUT"

echo
echo "产物在 $OUT/"
ls -1 "$OUT"/*.png
