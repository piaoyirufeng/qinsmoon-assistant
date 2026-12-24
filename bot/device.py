# -*- coding: utf-8 -*-
from __future__ import print_function

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np


def _candidate_adb_paths():
    home = Path(os.environ.get("USERPROFILE", str(Path.home())))
    candidates = []
    env = os.environ.get("ADB_PATH")
    if env:
        candidates.append(Path(env))
    which = shutil.which("adb")
    if which:
        candidates.append(Path(which))
    candidates.extend([
        # Portable package: tools/adb/adb.exe
        Path(__file__).resolve().parent.parent / "tools" / "adb" / "adb.exe",
        # ALAS bundled adb (this machine)
        home / "Desktop" / "AzurLaneAutoScript" / "toolkit" / "Lib" / "site-packages" / "adbutils" / "binaries" / "adb.exe",
        # MuMu Player 12 default locations
        Path(r"E:\MuMu Player 12\nx_main\adb.exe"),
        Path(r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe"),
        Path(r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe"),
        # Android SDK
        home / "AppData" / "Local" / "Android" / "Sdk" / "platform-tools" / "adb.exe",
    ])
    return candidates


def hidden_subprocess_kwargs():
    """Prevent a console window flashing for every adb call on Windows."""
    if os.name != "nt":
        return {}
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return {
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
        "startupinfo": startupinfo,
    }


def discover_adb(explicit="auto"):
    if explicit and str(explicit).lower() != "auto":
        p = Path(explicit).expanduser()
        if p.exists():
            return str(p)
        raise FileNotFoundError("config device.adb 指向的文件不存在: %s" % p)
    for p in _candidate_adb_paths():
        try:
            if p and p.exists():
                return str(p)
        except OSError:
            continue
    raise FileNotFoundError(
        "找不到 adb.exe。请把 config.yaml 里的 device.adb 改成完整路径，"
        "例如 E:\\MuMu Player 12\\nx_main\\adb.exe"
    )


class AdbDevice(object):
    def __init__(self, adb_path, serial, connect=True):
        self.adb_path = discover_adb(adb_path)
        self.serial = str(serial)
        self.should_connect = bool(connect)
        self._connected = False
        self._nemu = None
        self._nemu_tried = False

    def _run(self, args, timeout=20, binary=False):
        cmd = [self.adb_path]
        if self.serial and args and args[0] not in ("connect", "devices", "start-server", "kill-server"):
            cmd.extend(["-s", self.serial])
        cmd.extend([str(a) for a in args])
        kwargs = dict(stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        kwargs.update(hidden_subprocess_kwargs())
        if not binary:
            kwargs["universal_newlines"] = True
            kwargs["encoding"] = "utf-8"
            kwargs["errors"] = "replace"
        cp = subprocess.run(cmd, **kwargs)
        if cp.returncode != 0:
            err = cp.stderr if not binary else cp.stderr.decode("utf-8", "replace")
            raise RuntimeError("adb 命令失败 (%s): %s" % (" ".join(cmd), err.strip()))
        return cp

    def connect(self):
        if self._connected:
            return
        if self.should_connect:
            cp = self._run(["connect", self.serial], timeout=15)
            msg = (cp.stdout or "").strip()
            if msg:
                print("[adb] " + msg)
        state = self._run(["get-state"], timeout=15).stdout.strip()
        if state != "device":
            raise RuntimeError("无法连接模拟器 %s，当前状态: %s" % (self.serial, state))
        self._connected = True

    def _try_nemu(self):
        if self._nemu_tried:
            return self._nemu
        self._nemu_tried = True
        try:
            from bot.nemu_ipc import NemuIpc
            self._nemu = NemuIpc(self.serial)
            self._nemu.connect()
        except Exception as exc:
            print("[nemu] 不可用，回退 ADB 截图: %s" % exc)
            self._nemu = None
        return self._nemu

    def screenshot(self):
        self.connect()
        nemu = self._try_nemu()
        if nemu is not None:
            try:
                return nemu.screenshot()
            except Exception as exc:
                print("[nemu] 截图失败，回退 ADB: %s" % exc)
                self._nemu = None
        # Raw screencap avoids PNG encoding/decoding and is noticeably faster
        # on MuMu (about 0.35s vs 0.50s for the PNG path).
        try:
            cp = self._run(["exec-out", "screencap"], timeout=20, binary=True)
            data = cp.stdout or b""
            if len(data) >= 16:
                import struct
                width, height, fmt, _size = struct.unpack("<IIII", data[:16])
                expected = width * height * 4
                if (width > 0 and height > 0 and fmt in (1, 2)
                        and len(data) >= 16 + expected):
                    rgba = np.frombuffer(data[16:16 + expected], dtype=np.uint8)
                    rgba = rgba.reshape((height, width, 4))
                    return cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
        except Exception as exc:
            print("[adb] raw 截图失败，回退 PNG: %s" % exc)
        try:
            cp = self._run(["exec-out", "screencap", "-p"], timeout=20, binary=True)
            data = cp.stdout or b""
            if data.startswith(b"\x89PNG"):
                arr = np.frombuffer(data, dtype=np.uint8)
                img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                if img is not None:
                    return img
        except Exception as exc:
            print("[adb] exec-out 截图失败，改用 pull 方式: %s" % exc)

        remote = "/sdcard/dsh_treasure_cap.png"
        tmp = Path(tempfile.gettempdir()) / "dsh_treasure_cap.png"
        self._run(["shell", "screencap", "-p", remote], timeout=20)
        self._run(["pull", remote, str(tmp)], timeout=20)
        self._run(["shell", "rm", "-f", remote], timeout=10)
        img = cv2.imread(str(tmp))
        try:
            tmp.unlink()
        except OSError:
            pass
        if img is None:
            raise RuntimeError("截图解码失败")
        return img

    def keyevent(self, key):
        self.connect()
        self._run(["shell", "input", "keyevent", str(int(key))], timeout=15)
        time.sleep(0.05)

    def reconnect(self):
        """Drop the cached connection state and connect again."""
        self._connected = False
        self.connect()

    def tap(self, x, y, press_ms=120):
        """A real press, not a 0ms tap. The game ignores some very short taps."""
        self.connect()
        x, y, press_ms = int(round(x)), int(round(y)), max(60, int(press_ms))
        self._run(["shell", "input", "swipe", str(x), str(y), str(x), str(y), str(press_ms)], timeout=15)
        time.sleep(0.05)

    def tap_plain(self, x, y):
        """Plain Android tap. Some battle buttons ignore the swipe-based tap."""
        self.connect()
        x, y = int(round(x)), int(round(y))
        self._run(["shell", "input", "tap", str(x), str(y)], timeout=15)
        time.sleep(0.05)

    def raw_tap(self, x, y, device="/dev/input/event4"):
        """Low-level kernel touch event; works where input tap is swallowed."""
        self.connect()
        x, y = int(round(x)), int(round(y))
        d = str(device)
        cmd = (
            "sendevent {d} 3 47 0; "
            "sendevent {d} 3 57 1; "
            "sendevent {d} 3 53 {x}; "
            "sendevent {d} 3 54 {y}; "
            "sendevent {d} 1 330 1; "
            "sendevent {d} 0 0 0; "
            "sendevent {d} 3 57 -1; "
            "sendevent {d} 1 330 0; "
            "sendevent {d} 0 0 0"
        ).format(d=d, x=x, y=y)
        self._run(["shell", cmd], timeout=15)
        time.sleep(0.05)

    def swipe(self, x1, y1, x2, y2, duration_ms=500):
        self.connect()
        self._run(
            ["shell", "input", "swipe", str(int(x1)), str(int(y1)), str(int(x2)), str(int(y2)), str(int(duration_ms))],
            timeout=20,
        )
        time.sleep(0.05)

    def size(self):
        out = self._run(["shell", "wm", "size"], timeout=15).stdout
        for token in out.replace("\r", " ").replace("\n", " ").split():
            if "x" in token and token[0].isdigit():
                w, h = token.split("x", 1)
                return int(w), int(h)
        return None
