"""oplot 的数学断言。

跑法：
    python -m unittest discover -s tests -v

只测「算得对不对」，不测「图好不好看」——后者 demo.sh + CI 的产物检查已经覆盖。
"""

import os
import sys
import tempfile
import unittest

import matplotlib
matplotlib.use("Agg")

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oplot.entropy import entropy_weight, topsis   # noqa: E402
from oplot.kde import kde_grid                     # noqa: E402
from oplot.ml import roc                           # noqa: E402
from oplot.omics import pick_label_idx             # noqa: E402


# ---------------------------------------------------------------- 熵值法
class TestEntropyWeight(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(0)

    def test_weights_sum_to_one(self):
        X = self.rng.random((6, 4)) + 1e-6
        w, _, _ = entropy_weight(X)
        self.assertAlmostEqual(float(w.sum()), 1.0, places=10)

    def test_weights_are_nonnegative(self):
        X = self.rng.random((8, 5)) + 1e-6
        w, _, _ = entropy_weight(X)
        self.assertTrue((w >= 0).all(), f'出现负权重: {w}')

    def test_entropy_in_unit_interval(self):
        # E = -1/ln(n) * Σ p ln p，理论上落在 [0, 1]
        X = self.rng.random((7, 5)) + 1e-6
        _, E, _ = entropy_weight(X)
        self.assertTrue(((E >= -1e-9) & (E <= 1 + 1e-9)).all(), f'E={E}')

    def test_constant_indicator_gets_zero_weight(self):
        # 一整列都是同一个数 = 没有区分度 = 权重必须是 0
        X = self.rng.random((6, 3)) + 0.1
        X = np.column_stack([X, np.full(6, 5.0)])
        w, E, _ = entropy_weight(X)
        self.assertAlmostEqual(float(w[3]), 0.0, places=6)
        self.assertAlmostEqual(float(E[3]), 1.0, places=6)

    def test_all_constant_raises_instead_of_nan(self):
        # 全常数时 d.sum()==0，旧代码会静默返回 nan
        with self.assertRaises(ValueError):
            entropy_weight(np.ones((4, 3)))


# ---------------------------------------------------------------- TOPSIS
class TestTopsis(unittest.TestCase):
    def test_scores_in_unit_interval(self):
        rng = np.random.default_rng(3)
        X = rng.random((7, 4))
        C = topsis(X, np.full(4, 0.25))
        self.assertTrue(((C >= -1e-12) & (C <= 1 + 1e-12)).all(), f'C={C}')

    def test_dominated_scheme_scores_lower(self):
        # 第 0 行在每个指标上都 >= 第 1 行 → 贴近度必须严格更高
        X = np.array([[1.0, 1.0, 1.0],
                      [0.0, 0.0, 0.0],
                      [1.0, 1.0, 0.0]])
        C = topsis(X, np.full(3, 1 / 3))
        self.assertGreater(float(C[0]), float(C[1]))

    def test_ideal_point_scores_one(self):
        # 全指标都取到最好值的那一行，贴近度应该是 1
        X = np.array([[1.0, 1.0],
                      [0.0, 0.5],
                      [0.2, 0.0]])
        C = topsis(X, np.array([0.5, 0.5]))
        self.assertAlmostEqual(float(C[0]), 1.0, places=10)


# ---------------------------------------------------------------- KDE
class TestKdeGrid(unittest.TestCase):
    def test_density_integrates_to_one(self):
        # 归一化是 2026-11-28 修的：不归一化的话色条上的数随样本量变，
        # 两张不同 N 的图放一起就没法比。
        rng = np.random.default_rng(4)
        pts = rng.normal(0, 1, (2000, 2))
        xc, yc, ZZ = kde_grid(pts, n=160, bw=0.35)
        dx = float(xc[1] - xc[0])
        dy = float(yc[1] - yc[0])
        mass = float(ZZ.sum()) * dx * dy
        self.assertAlmostEqual(mass, 1.0, delta=0.03)

    def test_grid_shapes_line_up(self):
        rng = np.random.default_rng(5)
        pts = rng.normal(0, 1, (300, 2))
        xc, yc, ZZ = kde_grid(pts, n=80, bw=0.35)
        self.assertEqual(ZZ.shape, (len(yc), len(xc)))

    def test_density_is_nonnegative(self):
        rng = np.random.default_rng(6)
        pts = rng.normal(0, 1, (300, 2))
        _, _, ZZ = kde_grid(pts, n=60, bw=0.35)
        self.assertTrue((ZZ >= 0).all())


# ---------------------------------------------------------------- 火山图标注
class TestPickLabelIdx(unittest.TestCase):
    def test_clustered_top_does_not_collapse_to_one(self):
        """回归测试：修复前会削到只剩 1 个标签。

        构造要点：最显著的 8 个点 y 全挤在 5.00–5.07（簇内 Δy≈0.01），
        另放两个 y=0.1 的点把 y 的量程撑到 4.97 —— 这样去重的 y 阈值
        才真的有杀伤力（0.06×4.97≈0.30 > 0.01）。

        这 8 个点的 x 间隔 1.0，x 量程 8.0 → x 阈值 0.80 < 1.0，
        所以「x 上分得开」，应当全部保留。

        旧逻辑只看 |Δy| < 0.12×max(y)≈0.61，这 8 个点会互相判重 → 只剩 1 个。
        """
        x = np.array([-4., -3., -2., -1., 1., 2., 3., 4., 0., 0.5])
        y = np.array([5.00, 5.01, 5.02, 5.03, 5.04, 5.05, 5.06, 5.07,
                      0.10, 0.10])
        idx = pick_label_idx(x, y, np.ones(len(x), dtype=bool), n_label=8)
        self.assertEqual(len(idx), 8, f'只挑到 {len(idx)} 个，应为 8')

    def test_requested_count_is_respected(self):
        n = 20
        x = np.linspace(-4, 4, n)
        y = np.linspace(2.0, 5.0, n)
        idx = pick_label_idx(x, y, np.ones(n, dtype=bool), n_label=8)
        self.assertEqual(len(idx), 8)

    def test_chosen_labels_do_not_overlap(self):
        rng = np.random.default_rng(7)
        n = 3000
        x = rng.normal(0, 1.2, n)
        y = np.abs(rng.normal(0, 1.0, n)) + 0.5
        mask = (np.abs(x) > 1.0) & (y > 1.3)
        idx = pick_label_idx(x, y, mask, n_label=8)
        xr = float(x.max() - x.min())
        yr = float(y.max() - y.min())
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                i, j = idx[a], idx[b]
                too_close = (abs(x[i] - x[j]) < 0.10 * xr
                             and abs(y[i] - y[j]) < 0.06 * yr)
                self.assertFalse(too_close,
                                 f'第 {i} 和第 {j} 个标签会压住')

    def test_empty_mask_returns_empty(self):
        x = np.arange(10.0)
        y = np.arange(10.0)
        self.assertEqual(pick_label_idx(x, y, np.zeros(10, dtype=bool)), [])

    def test_respects_mask(self):
        x = np.arange(10.0)
        y = np.arange(10.0)
        mask = np.zeros(10, dtype=bool)
        mask[[2, 5]] = True
        idx = pick_label_idx(x, y, mask, n_label=8)
        self.assertEqual(sorted(idx), [2, 5])


# ---------------------------------------------------------------- ROC
class TestRoc(unittest.TestCase):
    @staticmethod
    def _mann_whitney(y, s):
        """AUC 的秩和定义：(正例秩和 - P(P+1)/2) / (P*N)，与并列无关。"""
        y = np.asarray(y)
        s = np.asarray(s, dtype=float)
        order = np.argsort(s, kind='mergesort')
        ranks = np.empty(len(s), dtype=float)
        ranks[order] = np.arange(1, len(s) + 1)
        # 并列取平均秩
        for v in np.unique(s):
            hit = s == v
            if hit.sum() > 1:
                ranks[hit] = ranks[hit].mean()
        P = int((y == 1).sum())
        N = int((y == 0).sum())
        return (ranks[y == 1].sum() - P * (P + 1) / 2) / (P * N)

    def _write_and_run(self, y, s):
        tmp = tempfile.mkdtemp()
        path = os.path.join(tmp, 'roc.csv')
        with open(path, 'w', encoding='utf-8') as f:
            f.write('y_true,y_score\n')
            for a, b in zip(y, s):
                f.write(f'{a},{b}\n')
        return roc(path, os.path.join(tmp, 'roc.png'))

    def test_auc_matches_rank_definition(self):
        y = np.array([1, 1, 0, 1, 0, 0, 1, 0])
        s = np.array([.9, .8, .7, .6, .55, .4, .3, .2])
        got = self._write_and_run(y, s)
        want = self._mann_whitney(y, s)
        self.assertAlmostEqual(got, want, places=6)

    def test_perfect_separation_gives_auc_one(self):
        y = np.array([1, 1, 1, 0, 0, 0])
        s = np.array([.9, .8, .7, .3, .2, .1])
        self.assertAlmostEqual(self._write_and_run(y, s), 1.0, places=9)

    def test_reversed_scores_give_auc_zero(self):
        y = np.array([1, 1, 1, 0, 0, 0])
        s = np.array([.1, .2, .3, .7, .8, .9])
        self.assertAlmostEqual(self._write_and_run(y, s), 0.0, places=9)

    def test_single_class_raises(self):
        y = np.array([1, 1, 1])
        s = np.array([.9, .5, .1])
        with self.assertRaises(ValueError):
            self._write_and_run(y, s)


# ---------------------------------------------------------------- 输出格式
class TestOutputFormat(unittest.TestCase):
    """对外所有文案都说「300 DPI 的图」——核心卖点，必须有断言盯着。

    README、两篇小红书稿、知乎稿里都写了这句。哪天 rcParams 或 savefig
    被人改掉，这里会先喊。
    """

    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    @staticmethod
    def _dpi(path):
        from PIL import Image          # matplotlib 的依赖，一定装得上
        return Image.open(path).info.get('dpi')

    def _render(self, fn, src, name):
        out = os.path.join(tempfile.mkdtemp(), name)
        fn(os.path.join(self.ROOT, 'examples', src), out)
        return out

    def test_heatmap_is_300_dpi(self):
        from oplot.omics import heatmap
        out = self._render(heatmap, 'expression.csv', 'heatmap.png')
        dpi = self._dpi(out)
        self.assertIsNotNone(dpi, 'PNG 里没有 DPI 信息')
        self.assertAlmostEqual(float(dpi[0]), 300, delta=1.0)

    def test_volcano_is_300_dpi(self):
        from oplot.omics import volcano
        out = self._render(volcano, 'deg.csv', 'volcano.png')
        dpi = self._dpi(out)
        self.assertAlmostEqual(float(dpi[0]), 300, delta=1.0)


# ---------------------------------------------------------------- 脏输入
class TestDirtyInput(unittest.TestCase):
    """真实用户的 CSV 不会像 examples/ 那么干净。

    这组测的不是「算得对不对」，是「出问题时有没有一句人话」——
    尤其是「只有表头」和「空文件」：以前会静默产出一张空图。
    """

    @staticmethod
    def _csv(text):
        d = tempfile.mkdtemp()
        path = os.path.join(d, 'in.csv')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    @staticmethod
    def _out(name='x.png'):
        return os.path.join(tempfile.mkdtemp(), name)

    def test_header_only_raises(self):
        from oplot.omics import volcano
        path = self._csv('gene,log2FC,pvalue\n')
        with self.assertRaises(SystemExit):
            volcano(path, self._out('volcano.png'))

    def test_empty_file_raises(self):
        from oplot.omics import volcano
        with self.assertRaises(SystemExit):
            volcano(self._csv(''), self._out('volcano.png'))

    def test_missing_file_raises(self):
        from oplot.omics import volcano
        with self.assertRaises(SystemExit):
            volcano('/definitely/not/here.csv', self._out('volcano.png'))

    def test_bom_from_excel_is_fine(self):
        # Excel 存 UTF-8 会带 BOM，中文用户十有八九这么导出
        from oplot.omics import volcano
        text = '\ufeffgene,log2FC,pvalue\nG1,1.5,0.01\nG2,-2.0,0.02\n'
        out = self._out('volcano.png')
        volcano(self._csv(text), out)
        self.assertGreater(os.path.getsize(out), 0)

    def test_heatmap_partial_missing_still_draws(self):
        # 缺一格 → 仍出图（那一格画成灰色），不是整行丢掉
        from oplot.omics import heatmap
        out = self._out('heatmap.png')
        heatmap(self._csv(',C1,C2,C3\nG1,1,2,3\nG2,4,,6\nG3,7,8,9\n'), out)
        self.assertGreater(os.path.getsize(out), 0)

    def test_heatmap_all_text_raises(self):
        # 全是非数值 → 一行都画不了，必须报错而不是画一张灰图
        from oplot.omics import heatmap
        with self.assertRaises(SystemExit):
            heatmap(self._csv(',C1,C2\nG1,abc,def\n'), self._out('heatmap.png'))

    def test_heatmap_drops_rows_with_one_value(self):
        # 只剩一个有效值算不出 z-score，该整行丢掉
        from oplot.omics import heatmap
        with self.assertRaises(SystemExit):
            heatmap(self._csv(',C1,C2\nG1,1,NA\n'), self._out('heatmap.png'))


# ---------------------------------------------------------------- 中文字体
class TestChineseFont(unittest.TestCase):
    """CI 里装了 fonts-noto-cjk，但如果装了没生效，中文会变成方框。

    而 CI 原来的产物检查只看「文件存在且非空」—— 一张全是豆腐块的图
    照样能过。matplotlib 缺字时会发 'Glyph ... missing from font(s)'，
    所以把「没有缺字警告」变成一条断言。

    （实测：本机 0 条；把 font.sans-serif 换成 DejaVu Sans 之后 50 条。）
    """

    def test_entropy_chinese_has_no_missing_glyphs(self):
        import contextlib
        import io as _io
        import warnings
        from oplot.entropy import run

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        buf = _io.StringIO()          # run() 会打一堆表，别污染测试输出
        with warnings.catch_warnings(record=True) as caught, \
                contextlib.redirect_stdout(buf):
            warnings.simplefilter('always')
            run(os.path.join(root, 'examples', 'matrix.csv'),
                tempfile.mkdtemp())

        missing = [str(w.message) for w in caught
                   if 'Glyph' in str(w.message) and 'missing from font' in str(w.message)]
        self.assertEqual(
            missing, [],
            f'中文字体没生效，图里会是方框（缺 {len(missing)} 个字形）。'
            f'CI 里装 fonts-noto-cjk 那一步可能没起作用。例如：{missing[:3]}')


class TestStyle(unittest.TestCase):
    """统一样式。

    加这个是因为一个真 bug：CI 的 Python 3.10 job 上中文变方框，
    3.12 上却是好的。原因是老版本 matplotlib 读不全 .ttc 里的各个字面，
    而我们只列了 'Noto Sans CJK SC' 一个候选——认不出来就退回 DejaVu。
    """

    def test_cjk_candidates_cover_multiple_faces(self):
        """候选里必须有多个 CJK 字面，不能只押一个。"""
        from oplot._style import CJK_FONT_CANDIDATES as C
        cjk = [n for n in C if "CJK" in n or "WenQuanYi" in n or "Hei" in n]
        self.assertGreaterEqual(len(cjk), 4,
                                f"中文字体候选太少，老版本 matplotlib 会认不出来：{cjk}")
        self.assertIn("Noto Sans CJK SC", C)
        # SC 认不出来时，至少还有别的 CJK 字面兜底
        self.assertTrue(any(n != "Noto Sans CJK SC" and "CJK" in n for n in C))

    def test_apply_sets_font_size_and_minus(self):
        """负数别变成方框——这条是中文图最常见的坑之一。"""
        from oplot._style import apply
        apply(font_size=8)
        self.assertEqual(matplotlib.rcParams["font.size"], 8)
        self.assertFalse(matplotlib.rcParams["axes.unicode_minus"])
        apply(font_size=9)
        self.assertEqual(matplotlib.rcParams["font.size"], 9)


class TestKdeLabels(unittest.TestCase):
    """KDE 的轴标签该用真实列名，不是 'X'/'Y'。

    这是用真数据才发现的：数据里写着 bill_length_mm，图上却写着 X，
    读者根本不知道这个轴是什么量。
    """

    def test_column_names_reads_header(self):
        from oplot.kde import column_names
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        names = column_names(os.path.join(root, 'examples', 'real', 'penguins_kde.csv'))
        self.assertEqual(names, ['bill_length_mm', 'body_mass_g'])

    def test_kde2d_accepts_labels_and_falls_back(self):
        from oplot.kde import kde2d
        import numpy as np
        pts = np.random.default_rng(0).normal(size=(60, 2))
        with tempfile.TemporaryDirectory() as d:
            # 给了标签
            out1 = os.path.join(d, 'a.png')
            kde2d(pts, out1, labels=['重量 (g)', '长度 (mm)'])
            self.assertTrue(os.path.getsize(out1) > 0)
            # 没给标签也要能跑（兼容旧调用）
            out2 = os.path.join(d, 'b.png')
            kde2d(pts, out2)
            self.assertTrue(os.path.getsize(out2) > 0)


class TestRealExamples(unittest.TestCase):
    """真数据示例必须一直在，而且行数够。

    合成的小表证明不了「真数据进来会怎样」——缺测、异常值、量纲差几百倍。
    """

    EXPECT = {
        'penguins_mass.csv': 300,
        'penguins_pca.csv': 300,
        'penguins_kde.csv': 300,
        'wdbc_roc.csv': 500,
    }

    def test_real_examples_present_and_large_enough(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        real = os.path.join(root, 'examples', 'real')
        for name, least in self.EXPECT.items():
            path = os.path.join(real, name)
            self.assertTrue(os.path.exists(path), f'缺 {name}')
            with open(path, encoding='utf-8') as f:
                n = sum(1 for _ in f) - 1     # 减去表头
            self.assertGreaterEqual(n, least, f'{name} 只有 {n} 行，至少该有 {least}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
