# -*- coding: utf-8 -*-
"""Capture the emulator or desktop into collect/screenshots/.

The emulator path uses ADB, so the MuMu window does not need focus.
"""
from __future__ import print_function

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.config import Config
from bot.device import AdbDevice
from bot.vision import imwrite_unicode


def _stamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _out_dir(path=None):
    out = Path(path) if path else ROOT / "collect" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    return out


def capture_emulator(out_dir):
    cfg = Config(ROOT / "config.yaml")
    device = AdbDevice(
        cfg.get("device.adb", "auto"),
        cfg.get("device.serial", "127.0.0.1:16416"),
        connect=bool(cfg.get("device.connect", True)),
    )
    screen = device.screenshot()
    path = out_dir / ("emu_%s.png" % _stamp())
    imwrite_unicode(str(path), screen)
    return path


def capture_desktop(out_dir):
    path = out_dir / ("desktop_%s.png" % _stamp())
    ps = r"""
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$b=[System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height
$g=[System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size)
$bmp.Save($env:DSH_SHOT_PATH,[System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
"""
    env = dict(__import__("os").environ)
    env["DSH_SHOT_PATH"] = str(path)
    cp = subprocess.run(
        ["powershell.exe", "-NoProfile", "-STA", "-Command", ps],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if cp.returncode != 0 or not path.exists():
        raise RuntimeError((cp.stderr or b"").decode("utf-8", "replace") or "桌面截图失败")
    return path


def copy_to_clipboard(path):
    ps = (
        "Add-Type -AssemblyName System.Windows.Forms;"
        "Add-Type -AssemblyName System.Drawing;"
        "$img=[System.Drawing.Image]::FromFile($env:DSH_SHOT_PATH);"
        "[System.Windows.Forms.Clipboard]::SetImage($img);"
        "$img.Dispose()"
    )
    env = dict(__import__("os").environ)
    env["DSH_SHOT_PATH"] = str(path)
    cp = subprocess.run(
        ["powershell.exe", "-NoProfile", "-STA", "-Command", ps],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if cp.returncode == 0:
        return True
    # Clipboard image can be blocked by the desktop session; at least make
    # the saved path easy to paste.
    try:
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "Set-Clipboard -Value $env:DSH_SHOT_PATH"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        pass
    return False


def main():
    parser = argparse.ArgumentParser(description="秦时明月小助手截图工具")
    parser.add_argument("source", choices=["emu", "desktop"], nargs="?",
                        default="emu", help="emu=模拟器，desktop=全屏")
    parser.add_argument("--out", default=None, help="输出目录")
    parser.add_argument("--no-clipboard", action="store_true")
    args = parser.parse_args()

    out_dir = _out_dir(args.out)
    try:
        if args.source == "desktop":
            path = capture_desktop(out_dir)
        else:
            path = capture_emulator(out_dir)
        copied = False
        if not args.no_clipboard:
            copied = copy_to_clipboard(path)
        print("已保存: %s" % path)
        print("已复制到剪贴板: %s" % ("是" if copied else "否"))
        return 0
    except Exception as exc:
        print("[截图失败] %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
