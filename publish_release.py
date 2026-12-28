# -*- coding: utf-8 -*-
"""Create/replace a GitHub Release for the current version.

Token lookup:
  1. GITHUB_TOKEN environment variable
  2. github_token.txt in the project root (never commit it)

Examples:
    python publish_release.py --dry-run
    python publish_release.py
    python publish_release.py --replace
    python publish_release.py --build
"""
from __future__ import print_function

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
README = ROOT / "update_config.json"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def version():
    return (ROOT / "version.txt").read_text(encoding="utf-8-sig").strip()


def token():
    t = (os.environ.get("GITHUB_TOKEN") or "").strip()
    if t:
        return t
    p = ROOT / "github_token.txt"
    if p.exists():
        return p.read_text(encoding="utf-8-sig").strip()
    return ""


def notes_from_changelog(ver):
    path = ROOT / "CHANGELOG.md"
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8-sig")
    m = re.search(r"^## \[%s\][^\n]*\n(.*?)(?=^## |\Z)" % re.escape(ver), text, re.M | re.S)
    return m.group(1).strip() if m else ""


def api(method, url, headers, data=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        return resp.status, json.loads(raw.decode("utf-8")) if raw else {}


def delete_asset(headers, repo, asset_id):
    api("DELETE", "https://api.github.com/repos/%s/releases/assets/%s" % (repo, asset_id), headers)


def upload_asset(headers, upload_url, path, name):
    url = upload_url.split("{", 1)[0] + "?" + urllib.parse.urlencode({"name": name})
    data = Path(path).read_bytes()
    req_headers = dict(headers)
    req_headers["Content-Type"] = "application/zip"
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description="发布当前版本到 GitHub Releases")
    parser.add_argument("--notes-file", help="发布说明文件；默认读取 CHANGELOG")
    parser.add_argument("--repo", help="覆盖 update_config.json 中的 github_repo")
    parser.add_argument("--replace", action="store_true", help="Release 已存在时删除同名附件并重新上传")
    parser.add_argument("--no-full", action="store_true", help="不附加完整包")
    parser.add_argument("--no-installer", action="store_true", help="不附加 Windows 安装器")
    parser.add_argument("--build", action="store_true", help="发布前运行 build_package.py")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    ver = version()
    tag = "v" + ver
    cfg = read_json(README) if README.exists() else {}
    repo = (args.repo or cfg.get("github_repo") or "").strip().strip("/")
    if not repo:
        print("未配置 github_repo，请编辑 update_config.json")
        return 2
    if args.build and not args.dry_run:
        cp = subprocess.run([sys.executable, str(ROOT / "build_package.py")])
        if cp.returncode != 0:
            return cp.returncode

    update_file = DIST / ("update_v%s.zip" % ver)
    full_file = DIST / ("秦时明月小助手_v%s.zip" % ver)
    patch_files = sorted(DIST.glob("patch_v*_to_v%s.zip" % ver))
    installer_name = "QinsmoonAssistant_Setup_v%s.exe" % ver
    installer_file = DIST / installer_name
    if not installer_file.exists():
        installer_file = DIST / ("秦时明月小助手_安装_v%s.exe" % ver)
    if not update_file.exists():
        print("找不到更新包: %s（先运行 python build_package.py）" % update_file)
        return 2
    if not args.no_full and not full_file.exists():
        print("找不到完整包: %s（或加 --no-full）" % full_file)
        return 2
    if not args.no_installer and not installer_file.exists():
        print("找不到安装器: %s（或加 --no-installer）" % installer_file)
        return 2

    notes = ""
    if args.notes_file:
        notes = Path(args.notes_file).read_text(encoding="utf-8-sig").strip()
    else:
        notes = notes_from_changelog(ver) or ("秦时明月小助手 v%s" % ver)

    print("仓库: %s" % repo)
    print("版本: %s    标签: %s" % (ver, tag))
    print("更新包: %s" % update_file)
    for patch_file in patch_files:
        print("增量补丁: %s" % patch_file)
    if not args.no_full:
        print("完整包: %s" % full_file)
    if not args.no_installer:
        print("安装器: %s" % installer_file)
    print("说明:\n%s" % notes)
    if args.dry_run:
        print("DRY-RUN：未调用 GitHub")
        return 0

    tok = token()
    if not tok:
        print("没有 GitHub Token。设置 GITHUB_TOKEN，或把 Token 放到 github_token.txt（不要提交）。")
        return 2
    headers = {
        "Authorization": "token " + tok,
        "User-Agent": "QinsmoonAssistant",
        "Accept": "application/vnd.github+json",
    }
    release_url = "https://api.github.com/repos/%s/releases/tags/%s" % (repo, tag)
    status = 0
    release = None
    try:
        status, release = api("GET", release_url, headers)
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            print("查询 Release 失败: HTTP %s" % exc.code)
            return 1
    if release and not args.replace:
        print("Release %s 已存在。需要替换附件请加 --replace。" % tag)
        return 1
    if release and args.replace:
        _, assets = api("GET", "https://api.github.com/repos/%s/releases/%s/assets?per_page=100" % (repo, release["id"]), headers)
        managed_names = (
            {"update_v%s.zip" % ver, "QinsmoonAssistant_v%s_full.zip" % ver,
             installer_name, "秦时明月小助手_安装_v%s.exe" % ver}
            | {p.name for p in patch_files}
        )
        for asset in assets:
            if asset.get("name") in managed_names:
                delete_asset(headers, repo, asset["id"])
                print("已删除旧附件: %s" % asset["name"])
    else:
        body = json.dumps({
            "tag_name": tag,
            "name": tag,
            "body": notes,
            "draft": False,
            "prerelease": False,
        }, ensure_ascii=False).encode("utf-8")
        req_headers = dict(headers)
        req_headers["Content-Type"] = "application/json; charset=utf-8"
        status, release = api("POST", "https://api.github.com/repos/%s/releases" % repo, req_headers, body)
        print("已创建 Release: %s" % release.get("html_url"))

    upload_url = release["upload_url"]
    a = upload_asset(headers, upload_url, update_file, "update_v%s.zip" % ver)
    print("已上传: %s (%s bytes)" % (a.get("name"), a.get("size")))
    for patch_file in patch_files:
        a = upload_asset(headers, upload_url, patch_file, patch_file.name)
        print("已上传: %s (%s bytes)" % (a.get("name"), a.get("size")))
    if not args.no_full:
        a = upload_asset(headers, upload_url, full_file, "QinsmoonAssistant_v%s_full.zip" % ver)
        print("已上传: %s (%s bytes)" % (a.get("name"), a.get("size")))
    if not args.no_installer:
        a = upload_asset(headers, upload_url, installer_file, installer_name)
        print("已上传: %s (%s bytes)" % (a.get("name"), a.get("size")))
    print("完成: %s" % release.get("html_url"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
