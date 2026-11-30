"""把两个公开数据集转成 oplot 的示例格式。

跑法：
    python tools/make_real_examples.py            # 下载并写进 examples/real/
    python tools/make_real_examples.py --check    # 只校验现有文件，不联网

为什么要留这个脚本，而不是直接把 CSV 扔进仓库：
    数据是从哪儿来的、怎么筛的、列名改过什么——**这些得能追**。
    这跟 oplot 自己写 provenance 是同一个道理：图要能被重新算出来，
    图背后的数据也一样。
"""
import csv
import math
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "examples", "real")

SOURCES = {
    "penguins": "https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv",
    "wdbc": "https://archive.ics.uci.edu/ml/machine-learning-databases/breast-cancer-wisconsin/wdbc.data",
}


def fetch(name, url, cache_dir="/tmp/oplot_real_src"):
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, os.path.basename(url) or name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    req = urllib.request.Request(url, headers={"User-Agent": "oplot-examples"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    with open(path, "wb") as f:
        f.write(data)
    print(f"  下载 {name}: {len(data)} 字节")
    return path


def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def write_csv(name, header, rows):
    path = os.path.join(OUT, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  → examples/real/{name}  {len(rows)} 行")


def build():
    os.makedirs(OUT, exist_ok=True)

    print("Palmer penguins（Gorman et al. 2014, PLoS ONE）")
    p = fetch("penguins", SOURCES["penguins"])
    rows = list(csv.DictReader(open(p, encoding="utf-8")))

    # ① 三物种体重 → boxplot / violin
    #    列名就用 body_mass_g，oplot 会拿它当 y 轴标签
    data = [[r["species"], v] for r in rows
            if r["species"] and (v := num(r["body_mass_g"])) is not None]
    write_csv("penguins_mass.csv", ["species", "body_mass_g"], data)

    # ② 四个形态测量 → PCA
    feats = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
    # species 要留着：pca() 会自动把非数值列当分组、按组分色并出图例。
    # 之前本鱼把它丢了，图上两团分不出是哪个物种——那是数据的问题，不是代码的。
    data = [[r["species"]] + [num(r[k]) for k in feats] for r in rows
            if all(num(r[k]) is not None for k in feats)]
    write_csv("penguins_pca.csv", ["species"] + feats, data)

    # ③ 喙长 × 体重 → 二维 KDE
    data = [[a, b] for r in rows
            if (a := num(r["bill_length_mm"])) is not None
            and (b := num(r["body_mass_g"])) is not None]
    write_csv("penguins_kde.csv", ["bill_length_mm", "body_mass_g"], data)

    print("WDBC 乳腺肿瘤（UCI，569 例细针穿刺影像特征）")
    p = fetch("wdbc", SOURCES["wdbc"])
    rows = list(csv.reader(open(p, encoding="utf-8")))
    # 列：id, diagnosis(M/B), radius_mean, texture_mean, ...
    data = [[1 if r[1].strip() == "M" else 0, float(r[3])] for r in rows if len(r) > 3]
    write_csv("wdbc_roc.csv", ["y_true", "y_score"], data)


def check():
    expect = {
        "penguins_mass.csv": 300,
        "penguins_pca.csv": 300,
        "penguins_kde.csv": 300,
        "wdbc_roc.csv": 500,
    }
    ok = True
    for name, least in expect.items():
        path = os.path.join(OUT, name)
        if not os.path.exists(path):
            print(f"  ✗ 缺 {name}"); ok = False; continue
        n = sum(1 for _ in open(path, encoding="utf-8")) - 1
        flag = "✓" if n >= least else "✗"
        if n < least: ok = False
        print(f"  {flag} {name}: {n} 行（至少 {least}）")
    return ok


if __name__ == "__main__":
    if "--check" in sys.argv:
        raise SystemExit(0 if check() else 1)
    build()
