# -*- coding: utf-8 -*-
import json
from pathlib import Path
from collections import Counter, defaultdict
import cv2
import numpy as np

root = Path(__file__).resolve().parent.parent
collect = root / "collect"
samples = [json.loads(l) for l in (collect / "index.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
clusters = json.loads((collect / "name_iou.json").read_text(encoding="utf-8"))


def norm(path):
    im = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    im = cv2.resize(im, (160, 40), interpolation=cv2.INTER_AREA)
    _, m = cv2.threshold(im, 110, 255, cv2.THRESH_BINARY)
    return m > 0


def iou(a, b):
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return inter / float(union) if union else 0.0


reps = []
for c in clusters:
    reps.append((c["id"], norm(c["name"])))

assigned = []
for s in samples:
    m = norm(s["name"])
    best = max(reps, key=lambda item: iou(m, item[1]))
    s["nid"] = best[0]
    assigned.append(s)

pairs = Counter()
top_count = Counter()
bottom_count = Counter()
boards = defaultdict(dict)
for s in assigned:
    boards[s["board"]][(s["col"], s["side"])] = s
for bi, cols in boards.items():
    for col in range(4):
        top = cols.get((col, "top"))
        bottom = cols.get((col, "bottom"))
        if not top or not bottom:
            continue
        key = (top["nid"], bottom["nid"])
        pairs[key] += 1
        top_count[top["nid"]] += 1
        bottom_count[bottom["nid"]] += 1

out = {
    "pairs": [
        {"top": a, "bottom": b, "count": n}
        for (a, b), n in pairs.most_common()
    ],
    "top_counts": top_count.most_common(),
    "bottom_counts": bottom_count.most_common(),
}
(collect / "catalog.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

with (collect / "pairs.csv").open("w", encoding="utf-8") as f:
    f.write("top,bottom,count\n")
    for (a, b), n in pairs.most_common():
        f.write("%s,%s,%d\n" % (a, b, n))

print("boards", len(boards), "pairs", len(pairs), "samples", len(samples))
print("top clusters", len(top_count), "bottom clusters", len(bottom_count))
