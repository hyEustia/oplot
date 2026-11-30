# 真数据示例

`examples/` 下的 CSV 是合成的小表，数据干净、行数少。这几个不一样——**都是真的。**

（合成的表能证明「代码跑得通」，证明不了「真数据进来会怎样」：有缺失值、有异常值、分组不均匀、量纲差几百倍。）

---

## 有什么

| 文件 | 内容 | 用来演示 |
|---|---|---|
| `penguins_mass.csv` | 三个物种的体重（g），342 只 | `boxplot` / `violin` |
| `penguins_pca.csv` | 物种 + 四个形态测量 | `pca`（按物种着色） |
| `penguins_kde.csv` | 喙长 × 体重，二维分布 | `kde` |
| `wdbc_roc.csv` | 乳腺细针穿刺：良恶性 + 平均半径 | `roc` |

跑一遍：

```bash
./demo_real.sh out_real/
```

（实测输出：PCA 的 PC1 占 68.8%、PC2 占 19.3%；ROC 的 AUC = 0.776——只用「平均半径」这一个特征，这个数值是合理的。）

---

## 数据来源

**Palmer Penguins**

- 原始文献：Gorman KB, Williams TD, Fraser WR. *Ecological Sexual Dimorphism and Environmental Variability within a Community of Antarctic Penguins (Genus Pygoscelis)*. **PLoS ONE** 9(3): e90081, 2014.
- 数据仓库：<https://github.com/allisonhorst/palmerpenguins>
- 许可：**CC0**（公共领域）

**WDBC（Breast Cancer Wisconsin Diagnostic）**

- 原始文献：Street WN, Wolberg WH, Mangasarian OL. *Nuclear feature extraction for breast tumor diagnosis*. **IS&T/SPIE 1993**.
- 数据仓库：UCI Machine Learning Repository
- 数据来自 569 例细针穿刺（FNA）的数字化图像，特征由图像计算得出

---

## 怎么从原始数据变成这里的 CSV

```bash
python tools/make_real_examples.py          # 下载 + 转换
python tools/make_real_examples.py --check  # 只校验，不联网
```

（**不直接扔原始 CSV 进仓库，是有意的**：改过哪些列名、删了哪些缺测的行、标签怎么映射——都在那个脚本里写着。）

（这跟 oplot 自己写 `provenance-*.json` 是一回事：**图要能重新算出来，图背后的数据也一样。**）

---

## 转换时做了哪些处理

**penguins_mass.csv**
- 只保留 `body_mass_g` 非缺测的行（原始 344 → 342）
- 列名保留 `body_mass_g` —— oplot 会拿它当 y 轴标签，所以**别改成 `value`**

**penguins_pca.csv**
- 四个特征**全部非缺测**的行才留（缺失的行整行丢掉，不做插补）
- **`species` 这一列要留着**：`pca()` 会自动把非数值列当分组，按组分色并出图例。
  （第一版把它丢了，图上两团分不出是哪个物种。）

**penguins_kde.csv**
- 两个维度都非缺测的行

**wdbc_roc.csv**
- `y_true`：`M`（恶性）→ 1，`B`（良性）→ 0
- `y_score`：直接用**平均半径**（原始数据的第 4 列），不训模型

---

🐟
