# -*- coding: utf-8 -*-
"""Desktop shell for the local web control panel.

Starts the existing control_panel.py service, then opens it in a Chromium
"app" window (no tabs / address bar). Closing that window shuts down the
service started by this launcher.
"""
from __future__ import print_function

import json
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL_FILE = ROOT / "logs" / "panel_url.txt"
LOCK_FILE = ROOT / "logs" / "desktop.lock"
LOCK_HANDLE = None
TRAY_ICON = None
APP_PROCESS = None


def _base_url(port):
    return "http://127.0.0.1:%d" % port


def _read_url():
    try:
        return URL_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _port_open(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.4)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def _find_pythonw():
    exe = Path(sys.executable)
    candidates = [
        ROOT / "python" / "pythonw.exe",
        ROOT / "python" / "python.exe",
        exe.with_name("pythonw.exe"),
        exe,
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return sys.executable


def _find_browser():
    candidates = [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return ""


def _wait_url(timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        url = _read_url()
        if url and _port_open(int(url.rsplit(":", 1)[-1])):
            return url
        time.sleep(0.25)
    return ""


def _shutdown(url):
    try:
        req = urllib.request.Request(url.rstrip("/") + "/api/shutdown", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).read()
    except Exception:
        pass


def _acquire_single_instance():
    global LOCK_HANDLE
    try:
        LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
        LOCK_HANDLE = open(str(LOCK_FILE), "a+")
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(LOCK_HANDLE.fileno(), msvcrt.LK_NBLCK, 1)
        return True
    except Exception:
        return False


def _focus_window():
    """Bring the existing app window to the foreground."""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def callback(hwnd, _):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            if "秦时明月小助手" in buf.value:
                found.append(hwnd)
                return False
            return True

        user32.EnumWindows(callback, 0)
        if found:
            hwnd = found[0]
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return True
    except Exception:
        pass
    return False


def _show_already_running():
    if _focus_window():
        return
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, "小助手已经在运行。", "秦时明月小助手", 0x40)
    except Exception:
        print("小助手已经在运行。")


def _shortcut_path():
    appdata = os.environ.get("APPDATA", "")
    if not appdata:
        return None
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "秦时明月小助手.lnk"


def _autostart_enabled():
    p = _shortcut_path()
    return bool(p and p.exists())


def _run_powershell(script):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=flags,
    )


def _toggle_autostart(icon=None, item=None):
    path = _shortcut_path()
    if not path:
        return
    try:
        if path.exists():
            path.unlink()
            return
        target = ROOT / "启动桌面版.bat"
        icon_path = ROOT / "assets" / "favicon.ico"
        ps = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$s = $ws.CreateShortcut('%s'); "
            "$s.TargetPath = '%s'; $s.WorkingDirectory = '%s'; $s.IconLocation = '%s'; $s.Save()"
            % (str(path).replace("'", "''"), str(target).replace("'", "''"),
               str(ROOT).replace("'", "''"), str(icon_path).replace("'", "''"))
        )
        _run_powershell(ps)
    except Exception:
        pass


def _start_tray():
    global TRAY_ICON
    try:
        import pystray
        from PIL import Image
        icon_path = ROOT / "assets" / "favicon.ico"
        image = Image.open(str(icon_path))
        menu = pystray.Menu(
            pystray.MenuItem("显示主窗口", lambda i, it: _focus_window(), default=True),
            pystray.MenuItem("打开日志目录", lambda i, it: os.startfile(str(ROOT / "logs"))),
            pystray.MenuItem("开机自启", _toggle_autostart, checked=lambda it: _autostart_enabled()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", lambda i, it: _quit_from_tray()),
        )
        TRAY_ICON = pystray.Icon("qinsmoon-assistant", image, "秦时明月小助手", menu)
        threading.Thread(target=TRAY_ICON.run, daemon=True).start()
    except Exception:
        TRAY_ICON = None


def _quit_from_tray():
    global APP_PROCESS, TRAY_ICON
    if APP_PROCESS is not None and APP_PROCESS.poll() is None:
        APP_PROCESS.terminate()
    if TRAY_ICON is not None:
        try:
            TRAY_ICON.stop()
        except Exception:
            pass
        TRAY_ICON = None


def main():
    if not _acquire_single_instance():
        _show_already_running()
        return 0
    port = 8767
    existing = _read_url()
    started = False
    proc = None
    if existing and _port_open(int(existing.rsplit(":", 1)[-1])):
        url = existing
    else:
        proc = subprocess.Popen(
            [_find_pythonw(), str(ROOT / "control_panel.py"), "--no-browser", "--port", str(port)],
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        started = True
        url = _wait_url()
        if not url:
            print("控制台启动失败，请运行 启动小助手.bat --debug")
            if proc.poll() is None:
                proc.terminate()
            return 1

    browser = _find_browser()
    if not browser:
        webbrowser.open(url)
        print(url)
        return 0

    profile = ROOT / "logs" / "desktop_profile"
    profile.mkdir(parents=True, exist_ok=True)
    args = [
        browser,
        "--app=" + url,
        "--user-data-dir=" + str(profile),
        "--guest",
        "--disable-sync",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1440,1000",
    ]
    global APP_PROCESS
    try:
        APP_PROCESS = subprocess.Popen(args)
        _start_tray()
        APP_PROCESS.wait()
    finally:
        APP_PROCESS = None
        if TRAY_ICON is not None:
            try:
                TRAY_ICON.stop()
            except Exception:
                pass
        if started:
            _shutdown(url)
            if proc and proc.poll() is None:
                proc.terminate()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        try:
            (ROOT / "logs").mkdir(parents=True, exist_ok=True)
            (ROOT / "logs" / "desktop_error.log").write_text(
                traceback.format_exc(), encoding="utf-8"
            )
        except OSError:
            pass
        raise
