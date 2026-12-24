# -*- coding: utf-8 -*-
"""One-off collector: refresh the board N times and cluster item icons.

No exchange buttons are clicked.  It only clicks the refresh button and
records the top/bottom icon + name crop of all four columns.
"""
from __future__ import print_function

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.config import Config
from bot.device import AdbDevice
from bot.vision import TemplateMatcher, imread_unicode, imwrite_unicode


def dhash(img, size=8):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (size + 1, size), interpolation=cv2.INTER_AREA)
    diff = small[:, 1:] > small[:, :-1]
    bits = "".join("1" if v else "0" for v in diff.flatten())
    return "%016x" % int(bits, 2)


def hamming(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def signature(screen):
    crop = screen[700:1900, 100:1320]
    small = cv2.resize(crop, (64, 64), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    return hashlib.md5(gray.tobytes()).hexdigest()


def save_clusters(samples, out):
    """Cluster icon samples by dHash; save one representative + name crop."""
    clusters = []
    for s in samples:
        img = imread_unicode(s["icon"])
        h = dhash(img)
        target = None
        for c in clusters:
            if hamming(h, c["hash"]) <= 4:
                target = c
                break
        if target is None:
            cid = "item_%03d" % (len(clusters) + 1)
            target = {
                "id": cid, "hash": h, "count": 0, "samples": [],
                "icon": s["icon"], "name": s["name"], "side": s["side"],
            }
            clusters.append(target)
        target["count"] += 1
        target["samples"].append(s)

    clusters.sort(key=lambda c: (-c["count"], c["id"]))
    for c in clusters:
        c["samples"] = c["samples"][:8]
    (out / "clusters.json").write_text(json.dumps(clusters, ensure_ascii=False, indent=2), encoding="utf-8")

    # contact sheet: icon + name crop + id/count
    cell_w, cell_h = 190, 220
    cols = 6
    rows = (len(clusters) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, max(1, rows) * cell_h), "white")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 15)
        small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 12)
    except OSError:
        font = small = ImageFont.load_default()
    for i, c in enumerate(clusters):
        x, y = (i % cols) * cell_w, (i // cols) * cell_h
        try:
            icon = Image.open(c["icon"]).convert("RGB").resize((140, 140))
            sheet.paste(icon, (x + 25, y + 5))
        except Exception:
            pass
        try:
            name = Image.open(c["name"]).convert("RGB")
            sheet.paste(name, (x + 5, y + 150))
        except Exception:
            pass
        draw.text((x + 8, y + 190), "%s  x%d" % (c["id"], c["count"]), fill=(0, 0, 0), font=font)
        draw.text((x + 8, y + 207), ("%s / %s" % (c["side"], c["hash"])), fill=(100, 100, 100), font=small)
    sheet.save(out / "contact_sheet.png")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--serial", default=None)
    args = parser.parse_args()

    cfg = Config(str(ROOT / "config.yaml"))
    serial = args.serial or cfg.get("device.serial", "127.0.0.1:16416")
    device = AdbDevice(cfg.get("device.adb", "auto"), serial, connect=True)
    vm = TemplateMatcher(cfg)
    device.connect()

    out = ROOT / "collect"
    icons = out / "icons"
    names = out / "names"
    icons.mkdir(parents=True, exist_ok=True)
    names.mkdir(parents=True, exist_ok=True)
    index_path = out / "index.jsonl"
    index = index_path.open("w", encoding="utf-8")
    samples = []
    columns = vm.columns
    top_y = 900
    bottom_y = 1450

    screen = device.screenshot()
    ok, score = vm.has_page_guard(screen)
    if not ok:
        raise RuntimeError("不在禁地寻宝页面 (guard=%.3f)" % score)

    last_sig = signature(screen)
    for i in range(args.count):
        if i:
            changed = False
            for attempt in range(3):
                device.tap(int(cfg.get("screen.refresh_x", 980)), int(cfg.get("screen.refresh_y", 2130)), 80)
                time.sleep(0.8)
                screen = device.screenshot()
                sig = signature(screen)
                if sig != last_sig:
                    last_sig = sig
                    changed = True
                    break
                print("refresh %d did not change board (attempt %d)" % (i, attempt + 1))
            if not changed:
                print("board stopped changing at %d, stop" % i)
                break
        for col, cx in enumerate(columns):
            for side, cy, name_y in (("top", top_y, 1035), ("bottom", bottom_y, 1580)):
                icon = screen[cy - 80:cy + 80, cx - 80:cx + 80]
                name = screen[name_y - 25:name_y + 30, cx - 105:cx + 105]
                ip = icons / ("%04d_%d_%s.png" % (i, col, side))
                np_ = names / ("%04d_%d_%s.png" % (i, col, side))
                imwrite_unicode(ip, icon)
                imwrite_unicode(np_, name)
                item = {"board": i, "col": col, "side": side, "icon": str(ip), "name": str(np_)}
                samples.append(item)
                index.write(json.dumps(item, ensure_ascii=False) + "\n")
        if i % 10 == 0:
            print("collected %d/%d boards" % (i + 1, args.count))
            index.flush()
    index.close()
    save_clusters(samples, out)
    print("done: %d samples, see %s" % (len(samples), out))


if __name__ == "__main__":
    main()
