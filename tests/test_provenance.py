"""可复现性档案的断言。

跑法：
    python -m unittest discover -s tests -v

测什么：一份档案是不是真的能证明「这张图是这么来的」。
"""

import json
import os
import sys
import tempfile
import unittest

import matplotlib
matplotlib.use("Agg")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oplot._provenance import (        # noqa: E402
    dep_versions,
    sha256_file,
    snapshot,
    verify,
    write_manifest,
)
from oplot.cli import main as cli_main   # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPR = os.path.join(REPO, "examples", "expression.csv")


class TestHash(unittest.TestCase):
    def test_sha256_matches_known_vector(self):
        """空文件的 SHA256 是个常数——用它验证算法没接错。"""
        with tempfile.NamedTemporaryFile(delete=False) as f:
            path = f.name
        try:
            self.assertEqual(
                sha256_file(path),
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            )
        finally:
            os.unlink(path)

    def test_sha256_of_missing_file_is_none(self):
        """文件不存在时返回 None，而不是抛异常——档案不该因为缺文件就写不出来。"""
        self.assertIsNone(sha256_file("/nonexistent/no/such/file.csv"))

    def test_same_content_same_hash(self):
        """同内容同哈希；改一个字节就变。"""
        with tempfile.TemporaryDirectory() as d:
            a = os.path.join(d, "a.csv")
            b = os.path.join(d, "b.csv")
            with open(a, "w") as f:
                f.write("x,y\n1,2\n")
            with open(b, "w") as f:
                f.write("x,y\n1,2\n")
            self.assertEqual(sha256_file(a), sha256_file(b))
            with open(b, "a") as f:
                f.write("3,4\n")
            self.assertNotEqual(sha256_file(a), sha256_file(b))


class TestManifest(unittest.TestCase):
    def test_manifest_records_input_and_output(self):
        """核心承诺：档案里能查到输入的哈希、产物的哈希、命令。"""
        with tempfile.TemporaryDirectory() as d:
            before = snapshot(d)
            out_png = os.path.join(d, "heatmap.png")
            with open(out_png, "wb") as f:
                f.write(b"fake png bytes")

            dest = write_manifest(d, "heatmap", EXPR, before,
                                  argv=["heatmap", EXPR, d])
            self.assertTrue(os.path.exists(dest))

            with open(dest, encoding="utf-8") as f:
                m = json.load(f)
            self.assertEqual(m["command"], "heatmap")
            self.assertEqual(m["tool"], "oplot")
            self.assertTrue(m["version"])
            self.assertTrue(m["generated_at"])
            self.assertTrue(m["python"])
            # 输入的哈希必须和独立算出来的一致
            self.assertEqual(m["input"]["sha256"], sha256_file(EXPR))
            # 产物要被记下来，且哈希对得上
            names = [os.path.basename(o["path"]) for o in m["outputs"]]
            self.assertIn("heatmap.png", names)
            entry = [o for o in m["outputs"] if os.path.basename(o["path"]) == "heatmap.png"][0]
            self.assertEqual(entry["sha256"], sha256_file(out_png))

    def test_manifest_does_not_list_itself(self):
        """档案不把自己算成产物——否则每次重跑哈希都变，档案就不稳定了。"""
        with tempfile.TemporaryDirectory() as d:
            before = snapshot(d)
            with open(os.path.join(d, "roc.png"), "wb") as f:
                f.write(b"x")
            write_manifest(d, "roc", EXPR, before, argv=["roc"])
            with open(os.path.join(d, "provenance-roc.json"), encoding="utf-8") as f:
                m = json.load(f)
            names = [os.path.basename(o["path"]) for o in m["outputs"]]
            self.assertNotIn("provenance-roc.json", names)

    def test_manifest_only_lists_new_files(self):
        """上次就有的旧产物不该被算进这一次——不然「这次生成了什么」就说不清了。"""
        with tempfile.TemporaryDirectory() as d:
            old = os.path.join(d, "old.png")
            with open(old, "wb") as f:
                f.write(b"old")
            before = snapshot(d)

            new = os.path.join(d, "new.png")
            with open(new, "wb") as f:
                f.write(b"new")

            write_manifest(d, "pca", EXPR, before, argv=["pca"])
            with open(os.path.join(d, "provenance-pca.json"), encoding="utf-8") as f:
                m = json.load(f)
            names = [os.path.basename(o["path"]) for o in m["outputs"]]
            self.assertIn("new.png", names)
            self.assertNotIn("old.png", names)

    def test_manifest_is_valid_json_utf8(self):
        """中文路径/中文内容不能把档案写坏。"""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "中文图.png")
            with open(p, "wb") as f:
                f.write(b"x")
            before = snapshot(d)
            with open(p, "wb") as f:
                f.write(b"xy")       # 改动一下，让它算「这次产生的」
            write_manifest(d, "violin", EXPR, before, argv=["violin"])
            with open(os.path.join(d, "provenance-violin.json"), encoding="utf-8") as f:
                m = json.load(f)
            self.assertTrue(any("中文图.png" in o["path"] for o in m["outputs"]))


class TestDeps(unittest.TestCase):
    def test_dependency_versions_are_strings_or_none(self):
        """记版本是为了「同样的版本才该得到同样的图」，所以至少要有这一项。"""
        deps = dep_versions()
        self.assertIn("matplotlib", deps)
        self.assertIsInstance(deps["matplotlib"], str)


class TestVerify(unittest.TestCase):
    """verify 是这套东西的意义所在：承诺必须能被检查，否则只是一张纸。"""

    def _make(self, tmp):
        """在 tmp 里跑一次 roc，返回档案路径。"""
        import shutil
        csv = os.path.join(tmp, "roc.csv")
        shutil.copy(os.path.join(REPO, "examples", "roc.csv"), csv)
        rc = cli_main(["roc", csv, os.path.join(tmp, "out")])
        self.assertEqual(rc, 0)
        return os.path.join(tmp, "out", "provenance-roc.json"), csv

    def test_verify_passes_on_untouched_input(self):
        """同样的输入、同样的环境，重跑必须逐字节相同——否则 oplot 就不算可复现。"""
        with tempfile.TemporaryDirectory() as d:
            manifest, _csv = self._make(d)
            ok, report = verify(manifest, reimplement=True)
            joined = "\n".join(report)
            if not ok:
                self.fail("verify 应该是通过的，报告：\n" + joined)
            self.assertTrue(any("逐字节相同" in line for line in report))

    def test_verify_catches_tampered_input(self):
        """改了输入还想过关，是不行的。"""
        with tempfile.TemporaryDirectory() as d:
            manifest, csv = self._make(d)
            with open(csv, "a") as f:
                f.write("0,0.5\n")
            ok, report = verify(manifest, reimplement=False)
            self.assertFalse(ok)
            self.assertTrue(any("输入文件被改过" in line for line in report))

    def test_verify_reports_missing_manifest_cleanly(self):
        """档案不存在时要说人话，不能甩 traceback——CI 和人都靠这条信息。"""
        ok, report = verify("/nonexistent/manifest.json", reimplement=False)
        self.assertFalse(ok)
        self.assertTrue(any("找不到档案" in line for line in report))

    def test_verify_reports_bad_json_cleanly(self):
        """档案被写坏了也要说清楚，而不是让 JSONDecodeError 冒出来。"""
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            f.write("not json at all")
            bad = f.name
        try:
            ok, report = verify(bad, reimplement=False)
            self.assertFalse(ok)
            self.assertTrue(any("不是合法 JSON" in line for line in report))
        finally:
            os.unlink(bad)

    def test_verify_detects_missing_input(self):
        """输入被删了要说清楚，不能默默通过。"""
        with tempfile.TemporaryDirectory() as d:
            manifest, csv = self._make(d)
            os.unlink(csv)
            ok, report = verify(manifest, reimplement=False)
            self.assertFalse(ok)
            self.assertTrue(any("不在了" in line for line in report))


if __name__ == "__main__":
    unittest.main()
