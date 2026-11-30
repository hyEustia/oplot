#!/usr/bin/env python3
"""核密度图：二维（散点+等高线+色带）与三维（曲面）。

输入 CSV：两列（x, y），或三列（x, y, z，用于三维）。
输出：kde2d.png / kde3d.png
"""
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from scipy.stats import gaussian_kde
from skimage import measure

try:
    from ._io import read_table
except ImportError:        # 允许 python oplot/kde.py 这种直接跑
    from _io import read_table

from ._style import apply as _apply_style
_apply_style(font_size=9)

# 蓝→白→橙（色盲友好、打印友好）
CMAP = LinearSegmentedColormap.from_list('bwo', ['#08306B', '#4292C6', '#FFFFFF', '#FDAE6B', '#A63603'])


def column_names(path):
    """取列名——图上该写真名字，不该写 X/Y。

    （用了真数据才发现：真是有意义的列名，图上却写着 'X' 'Y'，
    读者根本不知道这两个轴是什么量。）
    """
    df = read_table(path)
    return [str(c) for c in df.columns]


def load(path):
    df = read_table(path)
    ncol = df.shape[1]
    if ncol < 2:
        raise SystemExit('至少两列（x, y）')
    cols = df.columns[:3] if ncol >= 3 else df.columns[:2]
    return df[cols].astype(float).values


def kde_grid(pts, n=220, bw=0.35):
    """二维核密度：返回 (xc, yc, ZZ)。ZZ 已归一化成概率密度（积分≈1）。"""
    from scipy import ndimage

    x, y = pts[:, 0], pts[:, 1]
    xi = np.linspace(x.min() - 0.1 * np.ptp(x), x.max() + 0.1 * np.ptp(x), n)
    yi = np.linspace(y.min() - 0.1 * np.ptp(y), y.max() + 0.1 * np.ptp(y), n)
    # 落格 + 高斯平滑，替代逐点求 gaussian_kde：
    # 220x220 网格 × N 个核，一万点要 6 秒；落格只要几十毫秒。
    H, _, _ = np.histogram2d(x, y, bins=[xi, yi])
    dx, dy = xi[1]-xi[0], yi[1]-yi[0]
    sx = max(bw*float(np.nan_to_num(x.std(ddof=1)))/dx, 0.6)
    sy = max(bw*float(np.nan_to_num(y.std(ddof=1)))/dy, 0.6)
    ZZ = ndimage.gaussian_filter(H, sigma=(sx, sy))
    # 归一化成真正的概率密度（积分=1）：
    # 否则色条上的数就是"平滑后的点数"，换个样本量图就换了个颜色。
    ZZ = ZZ / (len(x) * dx * dy)
    # 密度现在是格心，坐标也要跟着挪半格
    return xi[:-1]+dx/2, yi[:-1]+dy/2, ZZ


def kde2d(pts, out='kde2d.png', n=220, bw=0.35, labels=None):
    xc, yc, ZZ = kde_grid(pts, n, bw)
    x, y = pts[:, 0], pts[:, 1]
    XX, YY = np.meshgrid(xc, yc)

    fig, ax = plt.subplots(figsize=(3.4, 3.0))
    cf = ax.contourf(XX, YY, ZZ, levels=14, cmap=CMAP, alpha=.92)
    # 等值线最低层要抬离 0：数据范围外密度恒为 0，自动分层会
    # 沿着网格边界画出一圈白色阶梯，看着像脏点。
    lv = np.linspace(ZZ.max()*0.05, ZZ.max()*0.90, 8)
    ax.contour(XX, YY, ZZ, levels=lv, colors='white', linewidths=.45, alpha=.85)
    ax.scatter(x, y, s=5, c='black', alpha=.35, linewidths=0)
    xlab, ylab = (labels or ('X', 'Y'))[:2]
    ax.set_xlabel(xlab, fontsize=9)
    ax.set_ylabel(ylab, fontsize=9)
    cb = fig.colorbar(cf, ax=ax, fraction=.046, pad=.03)
    cb.set_label('Density', fontsize=8)
    cb.ax.tick_params(labelsize=7)
    fig.tight_layout()
    fig.savefig(out, bbox_inches='tight', facecolor='white')
    print('→', out)


def kde3d(pts, out='kde3d.png', n=90, bw=0.45):
    from scipy import ndimage
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    kde = gaussian_kde(np.vstack([x, y, z]), bw_method=bw)

    pad = 0.12
    xi = np.linspace(x.min() - pad*np.ptp(x), x.max() + pad*np.ptp(x), n)
    yi = np.linspace(y.min() - pad*np.ptp(y), y.max() + pad*np.ptp(y), n)
    zi = np.linspace(z.min() - pad*np.ptp(z), z.max() + pad*np.ptp(z), n)
    # 不逐点求 gaussian_kde：90^3 = 72.9 万个网格点 × N 个核，
    # 点一多就是几十秒。改成「落格 + 高斯平滑」，视觉等价、快一个量级。
    H, _ = np.histogramdd(pts[:, :3], bins=[xi, yi, zi])
    dx, dy, dz = xi[1]-xi[0], yi[1]-yi[0], zi[1]-zi[0]
    sig = [max(bw * float(pts[:, k].std(ddof=1)) / d, 0.6)
           for k, d in enumerate((dx, dy, dz))]
    D = ndimage.gaussian_filter(H, sigma=sig)
    if D.max() <= 0:
        print('→ 跳过 kde3d（点位太集中，密度面退化）')
        return

    fig = plt.figure(figsize=(3.6, 3.2))
    ax = fig.add_subplot(111, projection='3d')

    # 两层等值面：外层淡、内层深
    for lvl, alpha, col in [(0.22, 0.13, '#9ECAE1'), (0.48, 0.26, '#4292C6')]:
        try:
            verts, faces, _, _ = measure.marching_cubes(D, level=lvl*D.max())
        except Exception:
            continue
        # marching_cubes 返回的是体素索引，映射回真实坐标
        v = verts.copy()
        # +0.5：marching_cubes 给的是格心索引，不是网格节点
        v[:, 0] = xi[0] + (v[:, 0]+0.5)*dx
        v[:, 1] = yi[0] + (v[:, 1]+0.5)*dy
        v[:, 2] = zi[0] + (v[:, 2]+0.5)*dz
        mesh = Poly3DCollection(v[faces], alpha=alpha, facecolor=col, edgecolor='none')
        ax.add_collection3d(mesh)

    ax.scatter(x, y, z, s=2.5, c='#222222', alpha=0.22, linewidths=0, depthshade=False)
    ax.set_xlim(xi[0], xi[-1]); ax.set_ylim(yi[0], yi[-1]); ax.set_zlim(zi[0], zi[-1])
    ax.set_xlabel('X', fontsize=7, labelpad=-8)
    ax.set_ylabel('Y', fontsize=7, labelpad=-8)
    ax.set_zlabel('Z', fontsize=7, labelpad=-8)
    ax.tick_params(labelsize=6, pad=-3)
    ax.view_init(elev=22, azim=-56)
    fig.tight_layout()
    fig.savefig(out, bbox_inches='tight', facecolor='white')
    print('→', out)


def run(path, outdir='out'):
    import os
    os.makedirs(outdir, exist_ok=True)
    P = load(path)
    names = column_names(path)
    kde2d(P[:, :2], os.path.join(outdir, 'kde2d.png'), labels=names[:2])
    if P.shape[1] >= 3:
        kde3d(P, os.path.join(outdir, 'kde3d.png'))


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else 'demo_kde.csv'
    P = load(path)
    kde2d(P[:, :2], labels=column_names(path)[:2])
    if P.shape[1] >= 3:
        kde3d(P)
