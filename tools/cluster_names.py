# -*- coding: utf-8 -*-
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent.parent
samples = [json.loads(line) for line in (root / "collect" / "index.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def dhash(path):
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    small = cv2.resize(img, (17, 8), interpolation=cv2.INTER_AREA)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return "".join("1" if v else "0" for v in bits)


def ham(a, b):
    return sum(x != y for x, y in zip(a, b))


clusters = []
for s in samples:
    h = dhash(s["name"])
    target = None
    for c in clusters:
        if ham(h, c["hash"]) <= 5:
            target = c
            break
    if target is None:
        target = {"hash": h, "count": 0, "samples": [], "name": s["name"], "icon": s["icon"], "sides": set()}
        clusters.append(target)
    target["count"] += 1
    target["sides"].add(s["side"])
    if len(target["samples"]) < 5:
        target["samples"].append(s)

clusters.sort(key=lambda c: -c["count"])
for i, c in enumerate(clusters):
    c["id"] = "name_%03d" % (i + 1)
    c["sides"] = sorted(c["sides"])
    c["samples"] = c["samples"][:5]
(root / "collect" / "name_clusters.json").write_text(json.dumps(clusters, ensure_ascii=False, indent=2), encoding="utf-8")

font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 22)
small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
cols = 5
cw, ch = 260, 170
sheet = Image.new("RGB", (cols * cw, max(1, (len(clusters) + cols - 1) // cols) * ch), "white")
d = ImageDraw.Draw(sheet)
for i, c in enumerate(clusters):
    x, y = (i % cols) * cw, (i // cols) * ch
    try:
        name = Image.open(c["name"]).convert("RGB").resize((220, 55))
        name = Image.eval(name, lambda v: 255 - v)
        sheet.paste(name, (x + 10, y + 10))
    except Exception:
        pass
    try:
        icon = Image.open(c["icon"]).convert("RGB").resize((100, 100))
        sheet.paste(icon, (x + 10, y + 65))
    except Exception:
        pass
    d.text((x + 120, y + 75), c["id"], fill=(0, 0, 0), font=font)
    d.text((x + 120, y + 105), "x%d %s" % (c["count"], "/".join(c["sides"])), fill=(0, 0, 0), font=small)
    d.text((x + 120, y + 130), c["hash"][:20], fill=(120, 120, 120), font=small)
sheet.save(root / "collect" / "name_clusters.png")
print("unique name clusters", len(clusters))
