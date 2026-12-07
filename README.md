# oplot

**给科研人用的出图工具：热图 / 火山图 / 箱线图 / 核密度 / 熵值法 TOPSIS / PCA / ROC / 小提琴。**

一条命令出一张能投稿的图（300 DPI PNG），不需要记 matplotlib 的细节。

**完全本地。** 不出网、不上传、不要账号 —— 未发表的数据不必交给任何网页工具，图生成完就躺在你自己的硬盘里。

![showcase](showcase.png)

（这张图不是手工拼的。改了绘图代码之后跑一遍 `./demo.sh out && python tools/make_showcase.py` 就不会过期 —— 以前它是手工做的，README 上挂了三天前的旧图。）

![test](https://github.com/hyEustia/oplot/actions/workflows/test.yml/badge.svg)

---

## 装

```bash
git clone https://github.com/hyEustia/oplot.git
cd oplot
pip install -e .
```

（numpy / pandas / matplotlib / scipy / scikit-image 会一起装上。建议放在 venv 里。）

装完会多一条 `oplot` 命令。**不想装也行**——克隆下来直接用 `python -m oplot.cli`，两个入口完全等价。

> **别 `pip install oplot`。** PyPI 上那个 `oplot`（i2mint/oplot，最后发布于 2022 年）是另一个项目。
> 本项目还没发布到 PyPI —— 请按上面的 `git clone` + `pip install -e .` 安装。

---

## 一键看效果

```bash
./demo.sh          # 输出到 out/
./demo.sh mydir/   # 输出到 mydir/
```

脚本会自动找带 numpy/pandas/matplotlib/scipy 的 python。

---

## 给 AI agent 用

`skills/scientific-figures/` 是一个符合 [Agent Skills](https://agentskills.io) 规范的技能包。

（把「什么样的图会被期刊退回来」这四条——分辨率、配色、字体、坐标轴——打包给 agent。它在出图时会自己检查，而不是生成完就交差。）

（放进支持 Agent Skills 的客户端（Claude Code / Cursor / Codex 等）的技能目录即可。**也不要求装 oplot**——技能里写了没有 oplot 时直接用 matplotlib 的等价做法。）


---

## 每张图都带一份「来历」

跑完命令，输出目录里除了 PNG，还会多一份 `provenance-<命令>.json`：

```json
{
  "command": "heatmap",
  "generated_at": "2026-11-30T10:46:10+08:00",
  "version": "0.1.0",
  "git_commit": "0cd803c1099ddc6dcf75310458b1f34b3165d17a",
  "python": "3.14.4",
  "dependencies": {"numpy": "2.5.5", "matplotlib": "3.11.2", ...},
  "input":   {"path": "expression.csv", "sha256": "3620d5c2…", "bytes": 898},
  "outputs": [{"path": "heatmap.png", "sha256": "35274a64…", "bytes": 76744}]
}
```

**为什么要这个。**

（期刊现在用自动化工具查图——ASM 从 2023 年就把 Imagetwin 装进了编辑流程，IOVS 2026 也引入了。这些工具抓的是**重复和拼接**。）

（而另一方面，生成模型已经能造出**连专家都看不出来**的假图：2026 年的一项研究里，24 位博士级审稿人判别真伪的准确率是 **50.5%**——等于抛硬币。）

（**在这个环境里，「看起来没问题」已经不是证据了，可复现性才是。**）

（这份 json 就是「这张图可以用这个输入、这些版本重新算出来」的凭据。**别人质疑的时候，把 PNG 和它一起给出去。**）


**而且能验。**

```bash
oplot verify out/provenance-heatmap.json
```

（它会重跑一遍，逐字节对哈希：）

```
✓ 输入文件未变：expression.csv  3620d5c2…
✓ 依赖版本一致
✓ heatmap.png 逐字节相同

结论：✓ 这张图能用同样的输入重新生成。
```

（输入被改过、版本变了、图被人动过——都会报出来，退出码 1。）

（**这才是「可复现」的意思**：不是「我是用代码画的」，是「你现在就能验证一遍」。）

**说清楚它保证什么、不保证什么：**

（**它保证的是「可复现」（reproducibility）**——同一批数据、同一套代码、同一批版本，重新算出同一张图。）

（**它不保证「可重复」（replication）**——那要拿新的、独立的数据重做实验，看结论立不立得住。**provenance 管不了这个，也不该管。**）

（一张图本来就只该承担第一层。把这一层做实，已经不容易了。）


---

## 真数据

`examples/` 下是合成的小表——干净、行数少，只能证明代码跑得通。

`examples/real/` 不一样，**都是真数据**（有缺测、有异常值、量纲差几百倍）：

```bash
./demo_real.sh out_real/
```

| 数据 | 来源 | 图上能看到 |
|---|---|---|
| 三个物种的体重，342 只 | Palmer penguins（Gorman 2014, PLoS ONE，CC0） | 三组分布，Gentoo 明显最重 |
| 四个形态测量 | 同上 | PCA 的 PC1 占 **68.8%** |
| 喙长 × 体重 | 同上 | 二维密度出现两个峰 |
| 良恶性 + 平均半径，569 例 | WDBC（UCI） | ROC 的 **AUC = 0.776** |

（出处、许可、以及「从原始数据到这里做了哪些筛选」都写在 `examples/real/README.md`，转换脚本是 `tools/make_real_examples.py`。）

（**为什么不直接扔原始 CSV 进仓库**：改过哪些列名、删了哪些缺测行、标签怎么映射——这些得能追。跟 oplot 自己写 provenance 是同一个道理。）


---

## 尺寸：默认就够单栏

（**八种图印出来都在 8.97 cm 以上**，单栏标准是 8.5 cm。）

（这条是量出来的，不是拍脑袋：2026-12-01 本鱼量了全部八张，**五张不到 8.5 cm**——boxplot 只有 6.93 cm，roc 7.48 cm。原因是 figsize 偏小，`bbox_inches='tight'` 一裁就掉下去了。）

（现在这条有断言守着：`tests/test_provenance.py::TestPrintSize`。**谁把图改小了，CI 会红。**）

（自己检查任何一张图：）

```bash
python -c "from oplot._provenance import print_width_cm; print(f'{print_width_cm(\"out/roc.png\"):.2f} cm')"
```

---

## 图检查（浏览器里跑，图不上传）

`tools/figcheck.html` —— **单文件网页**，拖一张图进去，它告诉你：

（尺寸、DPI、按 300 DPI 印出来多宽、配色在色盲眼里会不会糊成一片。）

（还有一条本鱼觉得最实用的：**「如果期刊把它印成 X cm」**——因为最常见的翻车不是图做得小，是**图做得太大、期刊一缩，所有的字跟着缩**。）

（实测：一张 59.2 cm 宽的拼图印成 8.5 cm 单栏 → 缩放 0.14×，7 pt 的字印出来只有 1 pt。**这个数是算的，不是猜的。**）

（**没有服务器，没有任何网络请求**，所有计算都在浏览器里。图不会离开你的电脑。）

（这个工具是反过来验 oplot 的——本鱼就是用它量出「五张图不到 8.5 cm」的。）


---

## 测

```bash
python -m unittest discover -s tests -v
```

（22 个断言，只管「算得对不对」：熵值法权重和为 1、TOPSIS 贴近度在 [0,1]、KDE 密度积分≈1、ROC 的 AUC 与秩和定义一致、火山图标注不互相压住，以及**输出真的是 300 DPI**（外面所有文案都这么写）。图画得好不好看归 `./demo.sh` 管。）

---

## 用

```bash
oplot heatmap examples/expression.csv out/
oplot volcano examples/deg.csv        out/
oplot boxplot examples/groups.csv     out/
oplot kde     examples/points.csv     out/
oplot entropy examples/matrix.csv     out/
oplot pca     examples/pca.csv        out/
oplot roc     examples/roc.csv        out/
oplot violin  examples/groups.csv     out/
```

（没 `pip install` 的话，把 `oplot` 换成 `python -m oplot.cli`，参数一模一样。）

输出：

| 命令 | 文件 |
|---|---|
| `heatmap` | `heatmap.png` |
| `volcano` | `volcano.png` |
| `boxplot` | `boxplot.png` |
| `kde` | `kde2d.png`（三列时还有 `kde3d.png`） |
| `entropy` | `entropy.png` / `weights.csv` / `scores.csv` |
| `pca` | `pca.png` |
| `roc` | `roc.png` |
| `violin` | `violin.png` |

---

## 脏数据怎么办

真实 CSV 不会像 `examples/` 那么干净。现在的约定是：**能画就画，不能画就说清楚，绝不安安静静给一张空图。**

- 空文件、只有表头、文件不存在、列名写错 → 直接报错并说明原因
- 热图里缺的格子 → 画成**灰色**，和 z-score = 0 的白色区分开
- 热图里整行没数据、或只剩一个值（算不出 z-score）的行 → 丢掉并打印提示
- Excel 导出的 UTF-8 BOM → 正常读

（以前「只有表头」的 deg.csv 会安静地画出一张 Up 0 / Down 0 / NS 0 的空火山图。）

---

## 输入格式

**heatmap** — 行=基因，列=样本，第一列是行名：

```csv
, Ctrl_1, Ctrl_2, Treat_1, Treat_2
GENE01, 8.2, 7.9, 9.4, 9.1
GENE02, 7.5, 8.0, 8.8, 9.3
```

**volcano** — 要有 `log2FC` 和 `pvalue`（或 `padj`）：

```csv
gene, log2FC, pvalue
G001, 1.82, 0.0003
G002, -1.24, 0.0021
```

**boxplot** — 要有 `group` 和 `value`：

```csv
group, value
Ctrl, 1.02
Treat, 0.61
```

**kde** — 两列 `x,y`（二维），或三列 `x,y,z`（三维）：

```csv
x, y
0.12, -0.35
1.87, 1.42
```

**entropy** — 第一列是方案名，其余列是指标（默认全部正向）：

```csv
方案, 成本, 效率, 稳定性
方案1, 62.3, 48.1, 55.0
方案2, 41.8, 66.2, 51.3
```

**pca** — 行=样本，列=特征；非数值列（优先叫 `group`/`cluster`/`label`）自动当分组上色：

```csv
sample, group, F1, F2, F3
S1, Ctrl, 0.21, -1.02, 0.88
S2, Treat, 2.11, 0.44, 1.92
```

**roc** — 两列 `y_true`(0/1) 和 `y_score`；AUC 手算，不依赖 sklearn：

```csv
y_true, y_score
0, 0.21
1, 0.87
```


---

## 速度

每个命令跑三次取平均（`./bench.sh`，本机 Python 3.14，无 GPU）：

| 命令 | 平均 |
|---|---|
| `heatmap` | 1.37 s |
| `volcano` | 1.38 s |
| `boxplot` | 1.20 s |
| `kde` | 1.63 s |
| `entropy` | 1.33 s |
| `pca` | 1.23 s |
| `roc` | 1.22 s |
| `violin` | 1.20 s |

八条都在 1.2–1.6 秒。`kde` 最慢（等高线 + 高斯核）。

（大部分时间花在 `import matplotlib` 上，不是画图本身。）

---

## 图形风格

- **色盲友好**：Okabe-Ito 配色（蓝 `#0072B2` / 橙 `#E69F00` / 绿 `#009E73` / 红 `#D55E00`）
- **打印友好**：无衬线字体、内向刻度、细轴线
- **300 DPI**：`bbox_inches='tight'` + 白底
- **中文**：自动用 `Noto Sans CJK SC`（没装会 fallback）

---

## 当库用

```python
from oplot.omics import heatmap, volcano, boxplot
from oplot.kde import kde2d, kde3d
from oplot.entropy import entropy_weight, topsis

heatmap('expression.csv', 'my_heatmap.png', top=50)
```

---

## 为什么会有这个

写论文的时候，每次都要重新调字体、配色、边距、DPI。

这套脚本是那些调参的**沉淀**：颜色定死、尺寸定死、能跑就行。

---

## License

MIT
