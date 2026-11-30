"""统一的绘图样式。

四个模块（entropy / kde / ml / omics）原来各自抄了一份 rcParams，
只有字号不一样（8 或 9）。抄出来的问题是：
- kde.py 里 'Noto Sans CJK SC' 写了两遍
- 字体候选只列了一两个，换个环境就找不到

第二个是真 bug：CI 的 Python 3.10 job 上，老版本 matplotlib 读不全
`.ttc` 字体集合里的各个字面，`Noto Sans CJK SC` 认不出来，于是退回
DejaVu Sans，中文全变方框。3.12 job（新版 matplotlib）反而是好的。

所以候选表要列得宽一点，而且要**按字面名逐个列**——CJK 字体通常是
一个 .ttc 里装 JP/KR/SC/TC/HK 五个字面，老版本可能只认得出其中一个。
"""
import matplotlib.pyplot as plt

# 按优先级排。老版本 matplotlib 认不全 .ttc 时，靠后面的兜底。
CJK_FONT_CANDIDATES = [
    "Noto Sans CJK SC",
    "Noto Sans CJK JP",
    "Noto Sans CJK TC",
    "Noto Sans CJK HK",
    "Noto Sans CJK KR",
    "Noto Sans CJK",
    "Source Han Sans SC",
    "WenQuanYi Zen Hei",
    "WenQuanYi Micro Hei",
    "Droid Sans Fallback",
    "Microsoft YaHei",
    "SimHei",
    "PingFang SC",
    "Hiragino Sans GB",
    "DejaVu Sans",          # 兜底：没有中文时至少不出错，但中文会缺字
]

BASE = {
    "font.sans-serif": CJK_FONT_CANDIDATES,
    "axes.unicode_minus": False,      # 负号别变成方框
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "figure.dpi": 300,
    "savefig.dpi": 300,
}


def apply(font_size=9):
    """把统一样式套上去。font_size 是目前唯一各模块不一样的地方。"""
    style = dict(BASE)
    style["font.size"] = font_size
    plt.rcParams.update(style)
    return style
