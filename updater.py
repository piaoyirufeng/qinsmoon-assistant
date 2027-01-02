# -*- coding: utf-8 -*-
"""Portable updater for 秦时明月小助手.

The package keeps user data in the program folder.  When applying an update
these paths are never overwritten:
  config.yaml, gui_settings.json, logs/, update_config.json, python/, tools/adb/
"""
from __future__ import print_function

import argparse
import hashlib
import json
import os
import shutil
import sys
import re
import tempfile
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROTECTED = {
    "config.yaml",
    "gui_settings.json",
    "logs",
    "update_config.json",
    "python",
    "tools/adb",
}
VERSION_FILE = "version.txt"
UPDATE_CONFIG = "update_config.json"
# Files shipped by <= 1.6.3 for automatic navigation / scheduling. They are
# no longer part of the application after the manual-positioning switch, so
# an in-place update removes them instead of leaving dead entry points behind.
OBSOLETE_FILES = (
    "scheduler_runner.py",
    "automation.py",
    "treasure_nav.py",
    "wending_nav.py",
    "bot/navigation.py",
    "bot/modules.py",
    "bot/scheduler.py",
    "bot/tasks_impl.py",
)


def read_version():
    try:
        return (ROOT / VERSION_FILE).read_text(encoding="utf-8-sig").strip()
    except OSError:
        return "unknown"


DEFAULT_DOWNLOAD_MIRRORS = [
    "https://ghproxy.net",
    "https://gh-proxy.com",
    "https://ghfast.top",
    "https://github.moeyy.xyz",
]


def read_update_config():
    try:
        cfg = json.loads((ROOT / UPDATE_CONFIG).read_text(encoding="utf-8-sig"))
    except Exception:
        cfg = {}
    # Older installed update_config.json files predate the mirror fields.
    # Fill them in memory so existing installations get mirror fallback too.
    if not cfg.get("download_mirrors"):
        cfg["download_mirrors"] = list(DEFAULT_DOWNLOAD_MIRRORS)
    cfg.setdefault("prefer_mirrors", False)
    cfg.setdefault("download_timeout_seconds", 45)
    return cfg


def _download_one(url, dest, timeout=30, idle_timeout=45):
    """Download or resume a partial file using HTTP Range.

    idle_timeout is a no-progress timeout, not a total download limit: every
    received chunk extends the deadline, so a slow link that is still making
    progress can finish while a dead mirror is abandoned quickly.
    """
    dest = Path(dest)
    offset = dest.stat().st_size if dest.exists() else 0
    headers = {"User-Agent": "QinsmoonAssistantUpdater"}
    if offset:
        headers["Range"] = "bytes=%d-" % offset
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", resp.getcode())
        if offset and status != 206:
            # Server ignored Range; restart from zero.
            offset = 0
        mode = "ab" if offset else "wb"
        deadline = time.time() + max(10.0, float(idle_timeout))
        with open(dest, mode) as f:
            while True:
                if time.time() > deadline:
                    raise TimeoutError("下载长时间没有进度，保留已下载部分")
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                deadline = time.time() + max(10.0, float(idle_timeout))


def download(url, dest, sha256=""):
    """Download with CDN mirrors, resumable retries and SHA256 checks.

    Like ALAS GitOverCdn, prefer nearby CDN mirrors locally, but keep the
    official GitHub URL as a fallback.  A mirror is only accepted when the
    release asset's SHA256 matches.  Without a hash (Atom fallback), use the
    official GitHub URL first.
    """
    cfg = read_update_config()
    mirrors = []
    mirror = str(cfg.get("mirror_prefix") or "").strip().rstrip("/")
    if mirror:
        mirrors.append(mirror)
    for prefix in cfg.get("download_mirrors", []) or []:
        prefix = str(prefix or "").strip().rstrip("/")
        if prefix:
            mirrors.append(prefix)

    def mirror_url(prefix, original):
        return prefix + "/" + original

    official = url
    mirror_urls = []
    for prefix in mirrors:
        if not official.startswith(prefix + "/"):
            mirror_urls.append(mirror_url(prefix, official))
    expected = str(sha256 or "").strip().lower()
    if expected.startswith("sha256:"):
        expected = expected.split(":", 1)[1]
    # A previous update attempt may have left a complete, verified file.
    if expected and os.path.exists(dest):
        try:
            if hashlib.sha256(Path(dest).read_bytes()).hexdigest().lower() == expected:
                print("使用已下载完成的更新包：%s" % dest)
                return
        except OSError:
            pass
    # Default to the official release first.  Users behind a slow GitHub
    # route can set prefer_mirrors=true; a verified mirror may also be tried
    # after the official attempt.  Never put an unverified mirror first.
    prefer_mirrors = bool(cfg.get("prefer_mirrors", False)) and bool(expected)
    urls = (mirror_urls + [official]) if prefer_mirrors else ([official] + mirror_urls)
    # Preserve order while removing duplicates.
    seen = set()
    urls = [u for u in urls if not (u in seen or seen.add(u))]
    per_url_deadline = max(10.0, float(cfg.get("download_timeout_seconds", 45)))
    last_error = None
    for candidate in urls:
        for attempt in range(1, 3):
            try:
                print("下载更新包：%s" % candidate)
                _download_one(candidate, dest, timeout=25,
                              idle_timeout=per_url_deadline)
                if expected:
                    actual = hashlib.sha256(Path(dest).read_bytes()).hexdigest().lower()
                    if actual != expected:
                        if os.path.exists(dest):
                            os.remove(dest)
                        raise RuntimeError("更新包校验失败（sha256 不匹配）")
                print("下载完成：%.1f MB" % (os.path.getsize(dest) / 1024.0 / 1024.0))
                return
            except Exception as exc:
                last_error = exc
                print("下载中断：%s（已下载 %d 字节，准备续传）"
                      % (exc, os.path.getsize(dest) if os.path.exists(dest) else 0))
                if isinstance(exc, RuntimeError) and "校验失败" in str(exc):
                    # A wrong mirror must not poison later resumable attempts.
                    break
                if attempt < 2:
                    time.sleep(1.5)
    raise RuntimeError(
        "更新包下载失败：%s。已尝试 GitHub 与镜像地址；请检查网络后重试。" % last_error
    )


def payload_root(extract_dir):
    """Support both a flat zip and a zip with a single top-level folder."""
    extract_dir = Path(extract_dir)
    if (extract_dir / "control_panel.py").exists():
        return extract_dir
    children = [p for p in extract_dir.iterdir() if p.is_dir()]
    if len(children) == 1 and (children[0] / "control_panel.py").exists():
        return children[0]
    for p in extract_dir.rglob("control_panel.py"):
        return p.parent
    raise RuntimeError("更新包里没有找到 control_panel.py，可能不是小助手更新包")


def is_protected(rel):
    rel = rel.replace("\\", "/").strip("/")
    for item in PROTECTED:
        if rel == item or rel.startswith(item + "/"):
            return True
    return False


def copy_tree(src_root, dst_root):
    copied = 0
    for src in sorted(Path(src_root).rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(src_root)
        if is_protected(str(rel)):
            continue
        dst = Path(dst_root) / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src), str(dst))
        copied += 1
    return copied


def remove_obsolete_files(root):
    """Delete modules removed in 1.6.4 from an existing installation."""
    removed = []
    root = Path(root)
    for rel in OBSOLETE_FILES:
        target = root / rel
        if target.is_file():
            try:
                target.unlink()
                removed.append(rel)
            except OSError:
                pass
        cache = target.parent / "__pycache__"
        if cache.is_dir():
            for pyc in cache.glob(target.stem + ".*.pyc"):
                try:
                    pyc.unlink()
                except OSError:
                    pass
    return removed


def apply_zip(zip_path):
    zip_path = Path(zip_path)
    if not zip_path.exists():
        raise RuntimeError("找不到更新包：%s" % zip_path)
    print("当前版本：%s" % read_version())
    with tempfile.TemporaryDirectory(prefix="qsm_update_") as tmp:
        tmp_path = Path(tmp).resolve()
        with zipfile.ZipFile(str(zip_path)) as zf:
            for name in zf.namelist():
                target = (tmp_path / name).resolve()
                if not str(target).startswith(str(tmp_path) + os.sep) and target != tmp_path:
                    raise RuntimeError("更新包包含非法路径：%s" % name)
            zf.extractall(str(tmp_path))
        src = payload_root(tmp)
        new_version = "unknown"
        try:
            new_version = (src / VERSION_FILE).read_text(encoding="utf-8-sig").strip()
        except OSError:
            pass
        print("更新包版本：%s" % new_version)
        copied = copy_tree(src, ROOT)
        removed = remove_obsolete_files(ROOT)
        if new_version != "unknown":
            (ROOT / VERSION_FILE).write_text(new_version + "\n", encoding="utf-8")
        print("已替换 %d 个文件；配置、日志、设置、Python 运行环境已保留。" % copied)
        if removed:
            print("已移除 %d 个旧版导航/调度文件：%s" % (len(removed), "、".join(removed)))
    print("更新完成。请重新双击“启动小助手.bat”。")


def _get_json(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": "QinsmoonAssistantUpdater",
        "Accept": "application/vnd.github+json, application/json",
    })
    last_error = None
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8-sig"))
        except Exception as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(attempt * 1.0)
    raise last_error


def _normalize_remote(data, base_url=""):
    version = str(data.get("version") or data.get("tag_name") or "").strip().lstrip("vV")
    notes = data.get("notes") or data.get("body") or ""
    url = data.get("url") or data.get("download_url") or ""
    sha256 = data.get("sha256") or ""
    assets = data.get("assets") or []
    asset_url = ""
    asset_size = 0
    patch_assets = {}
    if assets:
        candidates = [a for a in assets if a.get("name", "").lower().endswith(".zip")]
        preferred = [a for a in candidates if "update" in a.get("name", "").lower()]
        asset = (preferred or candidates or [None])[0]
        if asset:
            asset_url = asset.get("browser_download_url") or asset.get("url") or ""
            # GitHub now exposes an asset digest (e.g. sha256:...).
            digest = str(asset.get("digest") or "")
            if not sha256 and digest.startswith("sha256:"):
                sha256 = digest.split(":", 1)[1]
            try:
                asset_size = int(asset.get("size") or 0)
            except (TypeError, ValueError):
                asset_size = 0
        for item in assets:
            name = str(item.get("name") or "")
            if not (name.startswith("patch_v") and name.endswith(".zip")):
                continue
            digest = str(item.get("digest") or "")
            patch_assets[name] = {
                "url": item.get("browser_download_url") or item.get("url") or "",
                "sha256": digest.split(":", 1)[1] if digest.startswith("sha256:") else "",
                "size": int(item.get("size") or 0),
            }
    if asset_url:
        # GitHub release JSON has "url" pointing at the API object; the real
        # download is in assets[].browser_download_url.
        url = asset_url
    if url and base_url:
        url = urllib.parse.urljoin(base_url, url)
    return {
        "version": version,
        "url": url,
        "notes": notes,
        "sha256": sha256,
        "size": asset_size,
        "patch_assets": patch_assets,
    }


def _atom_info(github_repo):
    """Read the latest release from the public Atom feed.

    This avoids GitHub's unauthenticated API limit (60 requests/hour),
    which is commonly hit by users sharing one public IP.
    """
    url = "https://github.com/%s/releases.atom" % github_repo
    req = urllib.request.Request(url, headers={"User-Agent": "QinsmoonAssistantUpdater"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        root = ET.fromstring(resp.read())
    ns = {"a": "http://www.w3.org/2005/Atom"}
    entries = root.findall("a:entry", ns)
    if not entries:
        raise RuntimeError("GitHub Releases Atom 为空")
    entry = entries[0]
    link = entry.find("a:link", ns)
    href = link.get("href") if link is not None else ""
    if "/releases/tag/" not in href:
        raise RuntimeError("无法从 Atom 解析最新版本")
    tag = href.rsplit("/releases/tag/", 1)[1].strip("/")
    version = tag.lstrip("vV")
    download = "https://github.com/%s/releases/download/%s/update_v%s.zip" % (
        github_repo, tag, version
    )
    notes = entry.findtext("a:content", default="", namespaces=ns)
    notes = re.sub(r"<[^>]+>", " ", notes or "")
    notes = unescape(notes)
    notes = re.sub(r"\s+", " ", notes).strip()
    return {
        "version": version,
        "url": download,
        "notes": notes[:600],
        "sha256": "",
        "source": "github-atom",
    }


def remote_info():
    """Return update info from manifest_url or github_repo, or None."""
    cfg = read_update_config()
    manifest_url = (cfg.get("manifest_url") or "").strip()
    github_repo = (cfg.get("github_repo") or "").strip().strip("/")
    if manifest_url:
        data = _get_json(manifest_url)
        info = _normalize_remote(data, manifest_url)
        info["source"] = "manifest"
    elif github_repo:
        api = "https://api.github.com/repos/%s/releases/latest" % github_repo
        try:
            data = _get_json(api)
            info = _normalize_remote(data, "https://github.com/%s/" % github_repo)
            info["source"] = "github"
        except Exception:
            # API rate limit / transient API failure: use the release feed.
            info = _atom_info(github_repo)
    else:
        return None
    info["current"] = read_version()
    info["has_update"] = _version_tuple(info.get("version")) > _version_tuple(info["current"])
    current = info["current"]
    target = info.get("version") or ""
    patch_name = "patch_v%s_to_v%s.zip" % (current, target)
    patch = (info.get("patch_assets") or {}).get(patch_name)
    if patch and patch.get("url"):
        info["patch_url"] = patch["url"]
        info["patch_sha256"] = patch.get("sha256", "")
        info["patch_size"] = patch.get("size", 0)
        info["patch_from"] = current
    return info


def _version_tuple(value):
    parts = []
    for part in str(value or "").strip().lstrip("vV").split("."):
        try:
            parts.append(int(re.match(r"\d+", part).group(0)))
        except Exception:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def check_update():
    info = remote_info()
    if not info:
        raise RuntimeError("未配置远程更新地址，请在 update_config.json 填写 manifest_url 或 github_repo")
    return info


def apply_remote(info):
    url = info.get("url") if isinstance(info, dict) else ""
    if not url:
        raise RuntimeError("更新信息里没有下载地址")
    # Keep a partial file across attempts so a slow link can resume after the
    # user closes the error dialog and presses 立即更新 again.
    cache_dir = Path(tempfile.gettempdir()) / "qinsmoon_update_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    patch_url = info.get("patch_url") if isinstance(info, dict) else ""
    use_patch = bool(patch_url and info.get("patch_from") == info.get("current"))
    if use_patch:
        update_url = patch_url
        expected = (info.get("patch_sha256") or "").lower()
        zip_path = cache_dir / "patch.zip"
        print("发现增量补丁，优先下载：%s" % patch_url)
    else:
        update_url = url
        expected = (info.get("sha256") or "").lower() if isinstance(info, dict) else ""
        zip_path = cache_dir / "update.zip"
    download(update_url, str(zip_path), expected)
    if expected:
        actual = hashlib.sha256(Path(zip_path).read_bytes()).hexdigest()
        if actual.lower() != expected:
            raise RuntimeError("更新包校验失败（sha256 不匹配）")
    try:
        apply_zip(zip_path)
    except Exception as exc:
        if not use_patch:
            raise
        print("增量补丁应用失败，回退完整更新包：%s" % exc)
        zip_path = cache_dir / "update.zip"
        expected = (info.get("sha256") or "").lower() if isinstance(info, dict) else ""
        download(url, str(zip_path), expected)
        apply_zip(zip_path)
    try:
        zip_path.unlink()
    except OSError:
        pass
    return read_version()


def interactive():
    try:
        info = remote_info()
        if info:
            print("当前版本：%s" % info["current"])
            print("最新版本：%s" % (info.get("version") or "unknown"))
            if info.get("notes"):
                print("更新说明：%s" % info["notes"])
            if info.get("has_update"):
                ans = input("发现新版本 %s，是否更新？[y/N] " % info["version"]).strip().lower()
                if ans == "y":
                    apply_remote(info)
                    return
            else:
                print("已经是最新版本。")
    except Exception as exc:
        print("远程检查失败：%s" % exc)
    local = ROOT / "update.zip"
    if local.exists():
        ans = input("发现本地 update.zip，是否用它更新？[y/N] ").strip().lower()
        if ans == "y":
            apply_zip(local)
            return
    else:
        print("没有找到 update.zip。")
    print("把新版本更新包改名为 update.zip 放在本文件夹，再运行本程序即可。")


def main():
    parser = argparse.ArgumentParser(description="秦时明月小助手更新工具")
    parser.add_argument("--apply", help="应用本地更新包 zip")
    parser.add_argument("--download", help="下载更新包 zip 后应用")
    parser.add_argument("--check", action="store_true", help="只检查远程版本")
    args = parser.parse_args()
    try:
        if args.apply:
            apply_zip(args.apply)
        elif args.download:
            with tempfile.TemporaryDirectory(prefix="qsm_dl_") as tmp:
                zip_path = Path(tmp) / "update.zip"
                download(args.download, str(zip_path))
                apply_zip(zip_path)
        elif args.check:
            info = check_update()
            print("当前版本：%s" % info["current"])
            print("最新版本：%s" % (info.get("version") or "unknown"))
            print("下载地址：%s" % (info.get("url") or ""))
            if info.get("notes"):
                print("更新说明：%s" % info["notes"])
        else:
            interactive()
    except KeyboardInterrupt:
        print("\n已取消")
        return 130
    except Exception as exc:
        print("\n[错误] %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
