# -*- coding: utf-8 -*-
"""Print MuMu ADB ports and detect which one is running the game."""
from __future__ import print_function

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

GAME_PACKAGE = "cc.thedream.qinsmoon"
MUMU_CANDIDATES = [
    Path(r"E:\MuMu Player 12\nx_main\MuMuManager.exe"),
    Path(r"C:\Program Files\Netease\MuMuPlayer-12.0\nx_main\MuMuManager.exe"),
    Path(r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\nx_main\MuMuManager.exe"),
]


def run(cmd, timeout=15):
    try:
        cp = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            universal_newlines=True,
            encoding="utf-8",
            errors="replace",
        )
        return cp.stdout or ""
    except Exception as exc:
        return "ERROR: %s" % exc


def find_adb():
    for name in ("adb.exe", "adb"):
        path = shutil.which(name)
        if path:
            return path
    home = Path(os.environ.get("USERPROFILE", str(Path.home())))
    candidates = [
        Path(__file__).resolve().parent.parent / "tools" / "adb" / "adb.exe",
        home / "Desktop" / "AzurLaneAutoScript" / "toolkit" / "Lib" / "site-packages" / "adbutils" / "binaries" / "adb.exe",
        Path(r"E:\MuMu Player 12\nx_main\adb.exe"),
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return None


def main():
    print("=" * 60)
    print("MuMu 12 ADB 地址查找")
    print("=" * 60)

    manager = next((p for p in MUMU_CANDIDATES if p.exists()), None)
    instances = []
    if manager:
        print("MuMuManager: %s" % manager)
        raw = run([str(manager), "info", "-v", "all"])
        try:
            data = json.loads(raw)
            for index, info in sorted(data.items(), key=lambda item: int(item[0])):
                host = info.get("adb_host_ip", "127.0.0.1")
                port = info.get("adb_port")
                name = info.get("name", "MuMu")
                state = info.get("player_state", "")
                if port:
                    serial = "%s:%s" % (host, port)
                    instances.append(serial)
                    print("  实例 %s: %-20s %-18s %s" % (index, name, serial, state))
        except Exception:
            print(raw)
    else:
        print("没有自动找到 MuMuManager.exe，可以用 adb devices 查看。")

    adb = find_adb()
    print("\nadb: %s" % (adb or "未找到"))
    if adb:
        print("\n当前已连接的设备：")
        print(run([adb, "devices", "-l"]).strip())

        print("\n检测哪个实例正在运行秦时明月：")
        for serial in instances:
            out = run([adb, "-s", serial, "shell", "dumpsys", "window"])
            focus = ""
            for line in out.splitlines():
                if "mCurrentFocus" in line:
                    focus = line.strip()
                    break
            mark = "  <-- 游戏在这里" if GAME_PACKAGE in focus else ""
            print("  %-18s %s%s" % (serial, focus or "(无焦点窗口)", mark))

    if instances:
        print("\n把下面任意一个能连上的地址填到控制台“ADB 地址”：")
        for serial in instances:
            print("  " + serial)
        print("\n通常第一个/主实例是 127.0.0.1:16384，第二个是 127.0.0.1:16416。")
    else:
        print("\n也可以直接在 MuMu 多开器里查看实例的 ADB 端口，格式是 127.0.0.1:端口。")

    print("\n按回车退出…")
    try:
        input()
    except EOFError:
        pass


if __name__ == "__main__":
    main()
