# -*- coding: utf-8 -*-
import json
from pathlib import Path
from collections import defaultdict
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent.parent / "collect"
samples = [json.loads(l) for l in (root / "index.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(path):
    im = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    im = cv2.resize(im, (160, 40), interpolation=cv2.INTER_AREA)
    _, m = cv2.threshold(im, 110, 255, cv2.THRESH_BINARY)
    return m > 0


def iou(a, b):
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return inter / float(union) if union else 0.0


clusters = []
for s in samples:
    m = norm(s["name"])
    target = None
    best = 0
    for c in clusters:
        # same fixed crop, align via small dilation
        score = iou(m, c["mask"])
        if score > best:
            best = score
        if score >= 0.72:
            target = c
            break
    if target is None:
        target = {"mask": m, "score": best, "count": 0, "name": s["name"], "icon": s["icon"], "sides": set(), "samples": []}
        clusters.append(target)
    target["count"] += 1
    target["sides"].add(s["side"])
    if len(target["samples"]) < 5:
        target["samples"].append(s)

clusters.sort(key=lambda c: -c["count"])
for i, c in enumerate(clusters):
    c["id"] = "n_%03d" % (i + 1)
    c["sides"] = sorted(c["sides"])
    c["samples"] = c["samples"][:3]
    del c["mask"]
(root / "name_iou.json").write_text(json.dumps(clusters, ensure_ascii=False, indent=2), encoding="utf-8")

font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 20)
small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 13)
cols = 4
cw, ch = 340, 150
sheet = Image.new("RGB", (cols * cw, max(1, (len(clusters) + cols - 1) // cols) * ch), "white")
d = ImageDraw.Draw(sheet)
for i, c in enumerate(clusters):
    x, y = (i % cols) * cw, (i // cols) * ch
    try:
        name = Image.open(c["name"]).convert("RGB")
        name = Image.eval(name, lambda v: 255 - v).resize((300, 74))
        sheet.paste(name, (x + 10, y + 5))
    except Exception:
        pass
    try:
        icon = Image.open(c["icon"]).convert("RGB").resize((80, 80))
        sheet.paste(icon, (x + 10, y + 55))
    except Exception:
        pass
    d.text((x + 100, y + 65), c["id"], fill=(0, 0, 0), font=font)
    d.text((x + 100, y + 92), "x%d %s" % (c["count"], "/".join(c["sides"])), fill=(0, 0, 0), font=small)
sheet.save(root / "name_iou.png")
print("clusters", len(clusters))
