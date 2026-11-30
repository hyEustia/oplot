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
