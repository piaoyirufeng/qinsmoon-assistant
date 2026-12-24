# -*- coding: utf-8 -*-
import json
from pathlib import Path
import cv2
import numpy as np

root = Path(__file__).resolve().parent.parent
clusters = {c["id"]: c for c in json.loads((root / "collect" / "name_iou.json").read_text(encoding="utf-8"))}
cat = json.loads((root / "collect" / "catalog.json").read_text(encoding="utf-8"))
for cid, count in cat["top_counts"]:
    c = clusters[cid]
    im = cv2.imread(c["icon"])
    h, w = im.shape[:2]
    # border ring, avoid center item
    mask = np.ones((h, w), np.uint8)
    cv2.rectangle(mask, (int(w * .22), int(h * .22)), (int(w * .78), int(h * .78)), 0, -1)
    pix = im[mask > 0]
    hsv = cv2.cvtColor(pix.reshape(-1, 1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    # saturated pixels only
    sat = hsv[hsv[:, 1] > 60]
    if len(sat) == 0:
        hue = -1
        color = "gray"
    else:
        hist = np.bincount((sat[:, 0].astype(int) // 10), minlength=18)
        hue = int(hist.argmax() * 10 + 5)
        color = {0: "red", 1: "orange", 2: "yellow", 3: "green", 4: "green", 5: "cyan", 6: "blue", 7: "blue", 8: "purple", 9: "purple"}.get(hue // 10, "other")
    print("%s\t%d\t%s\thue=%d\t%s" % (cid, count, color, hue, c["name"]))
