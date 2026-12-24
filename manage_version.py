# -*- coding: utf-8 -*-
"""Version manager for 秦时明月小助手.

The canonical version is version.txt.  This script keeps the version in
source files in sync, updates CHANGELOG.md, and can be used from CI/release
scripts.

Examples:
    python manage_version.py show
    python manage_version.py check
    python manage_version.py bump patch --note "修复启动器"
    python manage_version.py bump minor --note "新增 xxx"
    python manage_version.py set 0.9.4 --note "修复 xxx"
    python manage_version.py bump patch --dry-run
"""
from __future__ import print_function

import argparse
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION_FILE = ROOT / "version.txt"
CHANGELOG = ROOT / "CHANGELOG.md"
FILES = [
    ("bot/__init__.py", re.compile(r'(__version__\s*=\s*")([^"]+)(")')),
    ("control_panel.py", re.compile(r'(PANEL_VERSION\s*=\s*")([^"]+)(")')),
    ("panel_html.py", re.compile(r'(<div class="side-version">v)([0-9]+\.[0-9]+\.[0-9]+)( · 本地小助手</div>)')),
]


def read_version():
    return VERSION_FILE.read_text(encoding="utf-8-sig").strip()


def validate(version):
    if not re.match(r"^\d+\.\d+\.\d+$", version):
        raise ValueError("版本号必须是 X.Y.Z，例如 0.9.4")
    return tuple(int(p) for p in version.split("."))


def write_version(version):
    VERSION_FILE.write_text(version + "\n", encoding="utf-8")


def read_text(path):
    return path.read_text(encoding="utf-8-sig")


def write_text(path, text):
    path.write_text(text, encoding="utf-8")


def sync_files(version):
    changed = []
    for rel, pattern in FILES:
        path = ROOT / rel
        text = read_text(path)
        matches = list(pattern.finditer(text))
        if len(matches) != 1:
            raise RuntimeError("%s 中版本标记数量异常: %d" % (rel, len(matches)))
        new_text, count = pattern.subn(lambda m: m.group(1) + version + m.group(3), text, count=1)
        if count != 1:
            raise RuntimeError("无法更新 %s" % rel)
        if new_text != text:
            write_text(path, new_text)
            changed.append(rel)
    write_version(version)
    return changed


def check():
    version = read_version()
    validate(version)
    problems = []
    for rel, pattern in FILES:
        text = read_text(ROOT / rel)
        matches = list(pattern.finditer(text))
        if len(matches) != 1:
            problems.append("%s: 版本标记数量 %d" % (rel, len(matches)))
        elif matches[0].group(2) != version:
            problems.append("%s: %s != %s" % (rel, matches[0].group(2), version))
    if problems:
        print("版本不一致：")
        for item in problems:
            print("  - " + item)
        return False
    print("版本一致: %s" % version)
    return True


def changelog_entry(version, notes):
    lines = notes or ["待补充"]
    bullets = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        bullets.append(line if line.startswith("- ") else "- " + line)
    if not bullets:
        bullets = ["- 待补充"]
    today = datetime.date.today().isoformat()
    return "## [%s] - %s\n\n### 变更\n\n%s\n\n" % (version, today, "\n".join(bullets))


def add_changelog(version, notes):
    header = "# 更新日志\n\n"
    if CHANGELOG.exists():
        text = read_text(CHANGELOG)
        if ("## [%s]" % version) in text:
            print("CHANGELOG 已存在 %s，未重复添加" % version)
            return
    else:
        text = header
    if not text.startswith("# "):
        text = header + text
    if text.startswith("# 更新日志\n\n"):
        head, body = "# 更新日志\n\n", text[len("# 更新日志\n\n"):]
    else:
        head, body = header, text
    write_text(CHANGELOG, head + changelog_entry(version, notes) + body)


def bump(part, notes=None, dry_run=False):
    current = read_version()
    major, minor, patch = validate(current)
    if part == "major":
        major, minor, patch = major + 1, 0, 0
    elif part == "minor":
        minor, patch = minor + 1, 0
    elif part == "patch":
        patch += 1
    else:
        raise ValueError("bump 类型必须是 patch/minor/major")
    new = "%d.%d.%d" % (major, minor, patch)
    print("%s -> %s" % (current, new))
    if dry_run:
        print("DRY-RUN：没有写入文件")
        return new
    changed = sync_files(new)
    add_changelog(new, notes)
    print("已更新: %s" % (", ".join(["version.txt"] + changed)))
    return new


def set_version(version, notes=None, dry_run=False):
    old = read_version()
    validate(version)
    print("%s -> %s" % (old, version))
    if dry_run:
        print("DRY-RUN：没有写入文件")
        return version
    changed = sync_files(version)
    add_changelog(version, notes)
    print("已更新: %s" % (", ".join(["version.txt"] + changed)))
    return version


def main():
    parser = argparse.ArgumentParser(description="秦时明月小助手版本管理")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("show", help="显示当前版本和同步状态")
    sub.add_parser("check", help="检查所有版本标记是否一致")

    p_bump = sub.add_parser("bump", help="升级版本")
    p_bump.add_argument("part", choices=["patch", "minor", "major"])
    p_bump.add_argument("--note", action="append", default=[], help="更新说明，可重复")
    p_bump.add_argument("--dry-run", action="store_true")

    p_set = sub.add_parser("set", help="设置指定版本")
    p_set.add_argument("version")
    p_set.add_argument("--note", action="append", default=[])
    p_set.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()
    if args.command == "show":
        print("当前版本: %s" % read_version())
        check()
        return 0
    if args.command == "check":
        return 0 if check() else 1
    if args.command == "bump":
        bump(args.part, args.note, args.dry_run)
        return 0
    if args.command == "set":
        set_version(args.version, args.note, args.dry_run)
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
