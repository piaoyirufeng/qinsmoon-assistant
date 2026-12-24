# -*- coding: utf-8 -*-
"""Detect MuMu instances and their ADB addresses for the control panel."""
from __future__ import print_function

import json
import os
import shutil
import subprocess
from pathlib import Path

from bot.device import discover_adb, hidden_subprocess_kwargs

GAME_PACKAGE = "cc.thedream.qinsmoon"
MUMU_CANDIDATES = [
    Path(r"E:\MuMu Player 12\nx_main\MuMuManager.exe"),
    Path(r"D:\MuMu Player 12\nx_main\MuMuManager.exe"),
    Path(r"D:\Program Files\Netease\MuMuPlayer-12.0\nx_main\MuMuManager.exe"),
    Path(r"C:\Program Files\Netease\MuMuPlayer-12.0\nx_main\MuMuManager.exe"),
    Path(r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\nx_main\MuMuManager.exe"),
    Path(r"C:\Program Files\MuMuPlayer-12.0\nx_main\MuMuManager.exe"),
]
ADB_PORTS = [16384, 16416, 16448, 16480, 5555]


def _run(cmd, timeout=10):
    try:
        cp = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            universal_newlines=True,
            encoding="utf-8",
            errors="replace",
            **hidden_subprocess_kwargs()
        )
        return cp.stdout or ""
    except Exception as exc:
        return "ERROR: %s" % exc


def _find_manager():
    for p in MUMU_CANDIDATES:
        if p.exists():
            return p
    found = shutil.which("MuMuManager.exe")
    if found:
        return Path(found)
    if os.name == "nt":
        try:
            import winreg
            keys = [
                (winreg.HKEY_CURRENT_USER, r"Software\Netease\MuMuPlayer"),
                (winreg.HKEY_LOCAL_MACHINE, r"Software\Netease\MuMuPlayer"),
                (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Netease\MuMuPlayer"),
            ]
            for root, sub in keys:
                try:
                    with winreg.OpenKey(root, sub) as key:
                        for name in ("InstallDir", "InstallPath", "Path"):
                            try:
                                value, _ = winreg.QueryValueEx(key, name)
                            except OSError:
                                continue
                            for rel in ("nx_main/MuMuManager.exe", "shell/MuMuManager.exe",
                                        "MuMuManager.exe"):
                                candidate = Path(value) / rel
                                if candidate.exists():
                                    return candidate
                except OSError:
                    continue
        except Exception:
            pass
    return None


def _probe_ports(adb):
    """Connect common MuMu ADB ports; returns serials that became online."""
    connected = []
    for port in ADB_PORTS:
        serial = "127.0.0.1:%d" % port
        _run([adb, "connect", serial], timeout=3)
        states = _devices(adb)
        if states.get(serial) == "device":
            connected.append(serial)
    return connected


def _focus(adb, serial):
    out = _run([adb, "-s", serial, "shell", "dumpsys", "window"], timeout=8)
    for line in out.splitlines():
        if "mCurrentFocus" in line:
            return line.strip()
    return ""


def _devices(adb):
    result = {}
    out = _run([adb, "devices", "-l"], timeout=10)
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            result[parts[0]] = parts[1]
    return result


def scan_adb():
    manager = _find_manager()
    mumu = []
    if manager:
        raw = _run([str(manager), "info", "-v", "all"], timeout=15)
        try:
            data = json.loads(raw)
            for index, info in sorted(data.items(), key=lambda item: int(item[0])):
                host = info.get("adb_host_ip", "127.0.0.1")
                port = info.get("adb_port")
                mumu.append({
                    "index": index,
                    "name": info.get("name", "MuMu"),
                    "serial": ("%s:%s" % (host, port)) if port else "",
                    "state": info.get("player_state", "未启动"),
                })
        except Exception:
            pass

    try:
        adb = discover_adb()
    except Exception as exc:
        return {"ok": False, "error": str(exc), "instances": []}

    states = _devices(adb)
    # If MuMuManager is missing or reports an offline instance, actively
    # probe the usual MuMu ADB ports. This is what makes "重新识别" useful
    # when the port changed from 16416 to 16384/16448.
    if not mumu or not any(states.get(item["serial"]) == "device" for item in mumu if item.get("serial")):
        _probe_ports(adb)
        states = _devices(adb)
    seen = set()
    instances = []
    for item in mumu:
        serial = item["serial"]
        if not serial:
            item["online"] = False
            item["focus"] = ""
            item["game"] = False
            item["source"] = "MuMu"
            instances.append(item)
            continue
        seen.add(serial)
        online = states.get(serial) == "device"
        focus = _focus(adb, serial) if online else ""
        item["online"] = online
        item["focus"] = focus
        item["game"] = GAME_PACKAGE in focus
        item["source"] = "MuMu"
        instances.append(item)

    mumu_focus = set(i.get("focus", "") for i in instances if i.get("focus"))
    for serial, state in sorted(states.items()):
        if serial in seen:
            continue
        if serial.startswith("emulator-") and any(i["serial"].startswith("127.0.0.1:") for i in instances):
            # MuMu also exposes emulator-5554/5556 duplicates; hide them when
            # the stable 127.0.0.1:port address is already available.
            continue
        focus = _focus(adb, serial) if state == "device" else ""
        if focus and focus in mumu_focus:
            # Another forwarded port pointing at the same MuMu window.
            continue
        instances.append({
            "index": "",
            "name": "其他 ADB 设备",
            "serial": serial,
            "state": state,
            "online": state == "device",
            "focus": focus,
            "game": GAME_PACKAGE in focus,
            "source": "adb",
        })

    return {
        "ok": True,
        "adb": adb,
        "mumu": str(manager) if manager else "",
        "instances": instances,
    }
