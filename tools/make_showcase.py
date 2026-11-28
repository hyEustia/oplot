#!/usr/bin/env python3
"""把 out/ 里那八张图拼成 README 顶部的 showcase.png。

用法：
    ./demo.sh out
    python tools/make_showcase.py          # 读 out/，写 showcase.png

为什么要脚本：这张图是 README 的第一眼。以前它是手工拼的，
改了绘图代码之后不会自动更新 —— 结果 README 上挂了三天前的旧图，
连已经修掉的 bug 都还印在上面。
"""

import argparse
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt

# (显示标题, 文件名去掉 .png)
PANELS = [
    ("heatmap",        "heatmap"),
    ("volcano",        "volcano"),
    ("boxplot",        "boxplot"),
    ("kde (2D)",       "kde2d"),
    ("PCA",            "pca"),
    ("ROC",            "roc"),
    ("violin",         "violin"),
    ("entropy + TOPSIS", "entropy"),
]

COLS, ROWS = 4, 2
FIG_W, FIG_H = 23.3, 10.6   # 英寸，dpi=100 → 2330x1060


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="?", default="out", help="图所在目录")
    ap.add_argument("-o", "--out", default="showcase.png")
    args = ap.parse_args()

    missing = [f for _, f in PANELS
               if not os.path.isfile(os.path.join(args.src, f + ".png"))]
    if missing:
        sys.exit(f"缺图：{', '.join(missing)}（先跑 ./demo.sh {args.src}）")

    fig, axes = plt.subplots(ROWS, COLS, figsize=(FIG_W, FIG_H), dpi=100)
    fig.patch.set_facecolor("white")
    for ax in axes.ravel():
        ax.axis("off")

    for i, (title, stem) in enumerate(PANELS):
        ax = axes[i // COLS][i % COLS]
        ax.imshow(mpimg.imread(os.path.join(args.src, stem + ".png")))
        ax.set_title(title, fontsize=13, loc="left", color="#333333", pad=6)
        ax.axis("off")

    fig.subplots_adjust(left=0.008, right=0.992, top=0.955, bottom=0.02,
                        wspace=0.06, hspace=0.02)
    fig.savefig(args.out, dpi=100, facecolor="white")
    print(f"→ {args.out}")


if __name__ == "__main__":
    main()
