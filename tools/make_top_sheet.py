# -*- coding: utf-8 -*-
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent.parent
clusters = {c["id"]: c for c in json.loads((root / "collect" / "name_iou.json").read_text(encoding="utf-8"))}
cat = json.loads((root / "collect" / "catalog.json").read_text(encoding="utf-8"))
tops = [cid for cid, n in cat["top_counts"]]
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 22)
small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
cols, cw, ch = 3, 450, 170
sheet = Image.new("RGB", (cols * cw, (len(tops) + cols - 1) // cols * ch), "white")
d = ImageDraw.Draw(sheet)
for i, cid in enumerate(tops):
    c = clusters[cid]
    x, y = (i % cols) * cw, (i // cols) * ch
    name = Image.open(c["name"]).convert("RGB")
    name = Image.eval(name, lambda v: 255 - v).resize((300, 74))
    sheet.paste(name, (x + 10, y + 5))
    icon = Image.open(c["icon"]).convert("RGB").resize((90, 90))
    sheet.paste(icon, (x + 10, y + 62))
    d.text((x + 110, y + 70), "%s  x%d" % (cid, dict(cat["top_counts"]).get(cid, 0)), fill=(0, 0, 0), font=font)
sheet.save(root / "collect" / "top_items.png")
print("tops", len(tops))
