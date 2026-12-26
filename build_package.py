# -*- coding: utf-8 -*-
"""Build a portable Windows package and a small update zip.

Usage:
    python build_package.py
    python build_package.py --no-runtime   # only refresh app/update files
"""
from __future__ import print_function

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
VERSION = (ROOT / "version.txt").read_text(encoding="utf-8").strip()
PKG_NAME = "秦时明月小助手_v" + VERSION
TOOLKIT = Path(r"C:\Users\24222\Desktop\AzurLaneAutoScript\toolkit")
ADB_BIN = TOOLKIT / "Lib" / "site-packages" / "adbutils" / "binaries"

APP_FILES = [
    "control_panel.py",
    "panel_html.py",
    "run.py",
    "soul_road.py",
    "wending.py",
    "wending_nav.py",
    "month_card.py",
    "daixing.py",
    "hunpo.py",
    "treasure_nav.py",
    "scheduler_runner.py",
    "automation.py",
    "updater.py",
    "desktop.py",
    "启动小助手.exe",
    "启动小助手.bat",
    "启动桌面版.bat",
    "启动网页版.bat",
    "安装小助手.bat",
    "卸载小助手.bat",
    "install.ps1",
    "uninstall.ps1",
    "stop.ps1",
    "检查更新.bat",
    "config.yaml",
    "config.default.yaml",
    "version.txt",
    "update_config.json",
    "使用教程.html",
    "首次使用.txt",
]
APP_DIRS = ["bot", "assets", "desktop_app"]
ELECTRON_SRC = Path(r"C:\Users\24222\.dsh\electron")
DOC_FILES = [
    "control_panel.png",
    "adb_page.png",
    "control_panel_settings.png",
    "control_panel_soul.png",
]
RUNTIME_ROOT_FILES = [
    "python.exe", "pythonw.exe", "python37.dll", "python3.dll",
    "concrt140.dll", "msvcp140.dll", "vccorlib140.dll",
    "vcomp140.dll", "vcruntime140.dll",
]
SITE_PACKAGES = ["cv2", "numpy", "PIL", "yaml", "_yaml", "pystray", "six"]
SITE_FILES = ["six.py"]


def log(msg):
    print("[build] " + msg)


def ignore_junk(directory, names):
    return [n for n in names if n in ("__pycache__", ".pytest_cache") or n.endswith(".pyc")]


def copy_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(src), str(dst))


def copy_tree(src, dst):
    if not src.exists():
        return
    for item in src.rglob("*"):
        if item.is_file() and "__pycache__" not in item.parts and item.suffix != ".pyc":
            copy_file(item, dst / item.relative_to(src))


def build_runtime(dest):
    dest = Path(dest)
    log("复制 Python 运行时…")
    dest.mkdir(parents=True, exist_ok=True)
    for name in RUNTIME_ROOT_FILES:
        src = TOOLKIT / name
        if src.exists():
            copy_file(src, dest / name)
    log("复制标准库…")
    copy_tree(TOOLKIT / "DLLs", dest / "DLLs")
    lib = TOOLKIT / "Lib"
    for item in lib.iterdir():
        if item.name == "site-packages":
            continue
        if item.is_dir():
            copy_tree(item, dest / "Lib" / item.name)
        elif item.is_file():
            copy_file(item, dest / "Lib" / item.name)
    log("复制 cv2 / numpy / Pillow / PyYAML…")
    site = dest / "Lib" / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    for name in SITE_PACKAGES:
        copy_tree(lib / "site-packages" / name, site / name)
    for name in SITE_FILES:
        src = lib / "site-packages" / name
        if src.exists():
            copy_file(src, site / name)


def build_app(dest, with_runtime=True):
    dest = Path(dest)
    if dest.exists():
        log("清理旧目录 %s" % dest)
        shutil.rmtree(str(dest))
    dest.mkdir(parents=True)
    log("复制程序文件…")
    for name in APP_FILES:
        src = ROOT / name
        if src.exists():
            copy_file(src, dest / name)
    for name in APP_DIRS:
        copy_tree(ROOT / name, dest / name)
    if os.environ.get("QSM_WITH_ELECTRON") == "1" and ELECTRON_SRC.exists():
        log("复制 Electron 运行时…")
        copy_tree(ELECTRON_SRC, dest / "desktop_app" / "electron")
    docs_dst = dest / "docs"
    for name in DOC_FILES:
        src = ROOT / "docs" / name
        if src.exists():
            copy_file(src, docs_dst / name)
    # Bundle adb so the package does not depend on ALAS/MuMu paths.
    adb_dst = dest / "tools" / "adb"
    adb_dst.mkdir(parents=True, exist_ok=True)
    for name in ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll"):
        if (ADB_BIN / name).exists():
            copy_file(ADB_BIN / name, adb_dst / name)
    (dest / "logs").mkdir(exist_ok=True)
    if with_runtime:
        build_runtime(dest / "python")
    return dest


def test_runtime(pkg):
    py = Path(pkg) / "python" / "python.exe"
    if not py.exists():
        raise RuntimeError("没有生成 python\\python.exe")
    code = "import sys,cv2,numpy,PIL,yaml; print(sys.version.split()[0], cv2.__version__, numpy.__version__)"
    log("测试运行时…")
    cp = subprocess.run(
        [str(py), "-B", "-c", code],
        cwd=str(pkg),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True,
        encoding="utf-8",
        errors="replace",
    )
    print(cp.stdout.strip())
    if cp.returncode != 0:
        raise RuntimeError("运行时测试失败")


def build_update_zip(pkg):
    out = DIST / ("update_v%s.zip" % VERSION)
    if out.exists():
        out.unlink()
    log("生成更新包…")
    skip = {"python", "logs", "config.yaml", "gui_settings.json", "update_config.json", "update.zip"}
    with zipfile.ZipFile(str(out), "w", zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(Path(pkg).rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(pkg)
            top = rel.parts[0]
            rel_text = str(rel).replace("\\", "/")
            if top in skip or "tools/adb" in rel_text or "desktop_app/electron" in rel_text:
                continue
            if "__pycache__" in rel.parts or item.suffix == ".pyc":
                continue
            zf.write(str(item), str(rel))
    return out


def _version_key(text):
    parts = []
    for part in str(text).lstrip("vV").split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def build_update_patch(update_zip):
    """Create a small file-level patch from the nearest older update zip."""
    current = _version_key(VERSION)
    candidates = []
    for path in DIST.glob("update_v*.zip"):
        name = path.name[len("update_v"):-len(".zip")]
        if _version_key(name) < current:
            candidates.append((_version_key(name), path))
    if not candidates:
        return None
    _, previous = max(candidates, key=lambda item: item[0])
    with zipfile.ZipFile(str(previous)) as zf:
        old = {name: zf.read(name) for name in zf.namelist() if not name.endswith("/")}
    with zipfile.ZipFile(str(update_zip)) as zf:
        new = {name: zf.read(name) for name in zf.namelist() if not name.endswith("/")}
    changed = [name for name, data in new.items() if old.get(name) != data]
    if not changed:
        return None
    old_ver = previous.stem[len("update_v"):]
    out = DIST / ("patch_v%s_to_v%s.zip" % (old_ver, VERSION))
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(str(out), "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(changed):
            zf.writestr(name, new[name])
    log("增量补丁: %s (%.1f KB，%d 个文件)" % (out, out.stat().st_size / 1024.0, len(changed)))
    return out


def build_full_zip(pkg):
    out = DIST / (PKG_NAME + ".zip")
    if out.exists():
        out.unlink()
    log("压缩整合包（可能需要几十秒）…")
    with zipfile.ZipFile(str(out), "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for item in sorted(Path(pkg).rglob("*")):
            if not item.is_file():
                continue
            if "__pycache__" in item.parts or item.suffix == ".pyc":
                continue
            zf.write(str(item), str(Path(PKG_NAME) / item.relative_to(pkg)))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-runtime", action="store_true", help="只生成不含 python 的目录，用于快速调试")
    parser.add_argument("--no-zip", action="store_true", help="不压缩")
    args = parser.parse_args()
    DIST.mkdir(exist_ok=True)
    pkg = build_app(DIST / PKG_NAME, with_runtime=not args.no_runtime)
    if not args.no_runtime:
        test_runtime(pkg)
    update = build_update_zip(pkg)
    patch = build_update_patch(update)
    latest = DIST / "latest.json"
    repo = ""
    try:
        repo = str(json.loads((ROOT / "update_config.json").read_text(encoding="utf-8-sig")).get("github_repo") or "").strip().strip("/")
    except Exception:
        repo = ""
    if repo:
        update_url = "https://github.com/%s/releases/download/v%s/update_v%s.zip" % (
            repo, VERSION, VERSION)
    else:
        update_url = ""
    latest.write_text(json.dumps({
        "version": VERSION,
        "url": update_url,
        "notes": "秦时明月小助手 v%s" % VERSION,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    log("更新包: %s (%.1f MB)" % (update, update.stat().st_size / 1024.0 / 1024.0))
    if not args.no_zip:
        full = build_full_zip(pkg)
        log("整合包: %s (%.1f MB)" % (full, full.stat().st_size / 1024.0 / 1024.0))
    log("完成。目录: %s" % pkg)


if __name__ == "__main__":
    sys.exit(main())
