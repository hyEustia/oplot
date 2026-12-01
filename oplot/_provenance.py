"""图的可复现性档案。

每跑一次命令，就在输出目录里留一份 `provenance-<命令>.json`，记录这张图
是怎么来的：输入文件的 SHA256、执行的命令、oplot 版本、Python 与依赖版本、
生成时间、每张产物的 SHA256。

理由：一张图被质疑的时候，光说「我是用代码画的」没有用——要能拿出
「跑这段、用这个输入、用这些版本，就能重新生成同一张图」的证据。
"""
import datetime
import hashlib
import json
import os
import platform
import sys


def sha256_file(path, chunk=1 << 20):
    """算文件的 SHA256。文件不存在返回 None。"""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(chunk), b""):
                h.update(block)
    except OSError:
        return None
    return h.hexdigest()


def dep_versions():
    """记录几个关键依赖的版本——版本不同，图可能就不一样。"""
    out = {}
    for name in ("numpy", "pandas", "matplotlib", "scipy", "skimage"):
        try:
            mod = __import__(name)
            out[name] = getattr(mod, "__version__", "unknown")
        except Exception:
            out[name] = None
    return out


def git_commit(start_dir=None):
    """有 git 就记下 commit，没有就返回 None。"""
    import subprocess
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=start_dir or os.getcwd(),
            capture_output=True, text=True, timeout=5,
        )
        return out.stdout.strip() if out.returncode == 0 else None
    except Exception:
        return None


def snapshot(outdir):
    """记下目录里每个文件的大小和 mtime，用来判断哪些是这次新产生的。"""
    seen = {}
    for root, _dirs, files in os.walk(outdir):
        for name in files:
            p = os.path.join(root, name)
            try:
                st = os.stat(p)
            except OSError:
                continue
            seen[p] = (st.st_size, st.st_mtime_ns)
    return seen


def write_manifest(outdir, cmd, src, before, argv=None):
    """写 provenance-<cmd>.json，返回文件路径。"""
    after = snapshot(outdir)
    produced = []
    for p, sig in sorted(after.items()):
        base = os.path.basename(p)
        if base.startswith("provenance-"):
            continue
        if before.get(p) != sig:
            produced.append(p)

    try:
        from . import __version__ as oplot_version
    except Exception:
        oplot_version = "unknown"

    now = datetime.datetime.now().astimezone()
    manifest = {
        "tool": "oplot",
        "version": oplot_version,
        "command": cmd,
        "argv": list(argv or []),
        "generated_at": now.isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "platform": f"{platform.system()} {platform.release()}",
        "git_commit": git_commit(),
        "dependencies": dep_versions(),
        "input": {
            "path": src,
            "sha256": sha256_file(src),
            "bytes": os.path.getsize(src) if os.path.exists(src) else None,
        },
        "outputs": [
            {
                "path": p,
                "sha256": sha256_file(p),
                "bytes": os.path.getsize(p),
            }
            for p in produced
        ],
    }

    dest = os.path.join(outdir, f"provenance-{cmd}.json")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return dest


def verify(manifest_path, workdir=None, reimplement=True):
    """拿一份档案，重跑一遍，对哈希。

    返回 (ok, report) —— report 是给人看的行列表。

    注意：只在**同一套环境**（同一个 oplot 版本、同一批依赖版本）下才应该
    逐字节相同。环境变了就可能在数学上等价、二进制上不同——所以报告里
    会把版本差异单独指出来，不要一看到 ✗ 就以为图被改过。
    """
    import json
    import subprocess
    import tempfile

    if not os.path.exists(manifest_path):
        return False, [f"✗ 找不到档案：{manifest_path}",
                       "  （先跑一次命令生成它，例如 oplot heatmap data.csv out/）"]
    try:
        with open(manifest_path, encoding="utf-8") as f:
            m = json.load(f)
    except json.JSONDecodeError as e:
        return False, [f"✗ 档案不是合法 JSON：{manifest_path}",
                       f"  {e}"]

    report = []
    ok = True

    # ① 输入文件还在不在、有没有被改过
    src = m.get("input", {}).get("path")
    want = m.get("input", {}).get("sha256")
    got = sha256_file(src) if src else None
    if src is None:
        report.append("✗ 档案里没记输入文件")
        ok = False
    elif got is None:
        report.append(f"✗ 输入文件不在了：{src}")
        ok = False
    elif want != got:
        report.append(f"✗ 输入文件被改过：{src}")
        report.append(f"   档案里：{want[:16]}…  现在：{got[:16]}…")
        ok = False
    else:
        report.append(f"✓ 输入文件未变：{os.path.basename(src)}  {got[:16]}…")

    # ② 环境
    here = dep_versions()
    there = m.get("dependencies", {})
    drift = [k for k in there if there.get(k) and here.get(k) and there[k] != here[k]]
    if drift:
        report.append("! 依赖版本不同（图可能在数学上等价、二进制上不同）：")
        for k in drift:
            report.append(f"   {k}: 档案 {there[k]} → 现在 {here[k]}")
    else:
        report.append("✓ 依赖版本一致")

    cur_ver = None
    try:
        from . import __version__ as cur_ver
    except Exception:
        pass
    if cur_ver and m.get("version") and cur_ver != m["version"]:
        report.append(f"! oplot 版本不同：档案 {m['version']} → 现在 {cur_ver}")
        ok = False

    if not reimplement:
        return ok, report

    # ③ 重跑
    tmp = workdir or tempfile.mkdtemp(prefix="oplot-verify-")
    argv = m.get("argv") or []
    if not argv:
        report.append("✗ 档案里没记命令，没法重跑")
        return False, report

    # 把输出目录换成临时目录：argv 形如 [cmd, src, outdir]
    replay = list(argv)
    if len(replay) >= 3:
        replay[2] = tmp
    elif len(replay) == 2:
        replay.append(tmp)

    try:
        r = subprocess.run(
            [sys.executable, "-m", "oplot.cli"] + replay,
            capture_output=True, text=True, timeout=180, cwd=os.getcwd(),
        )
    except Exception as e:
        report.append(f"✗ 重跑失败：{type(e).__name__}: {e}")
        return False, report

    if r.returncode != 0:
        report.append(f"✗ 重跑返回 {r.returncode}")
        report.append((r.stderr or r.stdout or "").strip()[:300])
        return False, report

    # ④ 对哈希
    for entry in m.get("outputs", []):
        name = os.path.basename(entry["path"])
        again = os.path.join(tmp, name)
        got2 = sha256_file(again)
        if got2 is None:
            report.append(f"✗ 重跑没生成 {name}")
            ok = False
        elif got2 == entry["sha256"]:
            report.append(f"✓ {name} 逐字节相同")
        else:
            report.append(f"✗ {name} 不一致")
            report.append(f"   档案：{entry['sha256'][:16]}…  重跑：{got2[:16]}…")
            ok = False

    return ok, report


def png_size(path):
    """读 PNG 的像素尺寸和 DPI。返回 (宽, 高, dpi 或 None)。

    用途：确认图印出来够不够大。期刊一般要单栏 ≥8.5 cm，
    所以「300 DPI」这句话单独没用——得看**印出来多宽**。
    """
    import struct
    with open(path, "rb") as f:
        head = f.read(1 << 18)
    w = h = dpi = None
    p = 8
    while p + 8 <= len(head):
        length = struct.unpack(">I", head[p:p + 4])[0]
        ctype = head[p + 4:p + 8].decode("latin1")
        if ctype == "IHDR":
            w, h = struct.unpack(">II", head[p + 8:p + 16])
        elif ctype == "pHYs" and length >= 9:
            xppu = struct.unpack(">I", head[p + 8:p + 12])[0]
            if head[p + 16] == 1 and xppu:
                dpi = xppu * 0.0254
        elif ctype in ("IDAT", "IEND"):
            break
        p += 12 + length
    return w, h, dpi


def print_width_cm(path, fallback_dpi=300):
    """这张图按 300 DPI 印出来有多宽（cm）。没记 DPI 就按 300 算。"""
    w, _h, dpi = png_size(path)
    if not w:
        return None
    return w / (dpi or fallback_dpi) * 2.54
