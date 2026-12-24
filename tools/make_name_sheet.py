# -*- coding: utf-8 -*-
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent.parent
data = json.loads((root / "collect" / "clusters.json").read_text(encoding="utf-8"))
rows = []
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 22)
for c in data:
    try:
        name = Image.open(c["name"]).convert("RGB")
    except Exception:
        continue
    rows.append((c["id"], name))
cell_w, cell_h = 420, 70
sheet = Image.new("RGB", (cell_w, max(1, len(rows)) * cell_h), "white")
d = ImageDraw.Draw(sheet)
for i, (cid, name) in enumerate(rows):
    y = i * cell_h
    d.text((4, y + 18), cid, fill=(0, 0, 0), font=font)
    # white text on dark -> black text on white for OCR
    inv = Image.eval(name, lambda v: 255 - v)
    inv = inv.resize((300, 44))
    sheet.paste(inv, (110, y + 10))
sheet.save(root / "collect" / "name_sheet.png")
print("rows", len(rows), "size", sheet.size)
