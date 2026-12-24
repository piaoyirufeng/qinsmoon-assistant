# -*- coding: utf-8 -*-
import re
from pathlib import Path
import yaml

root = Path(__file__).resolve().parent.parent
path = root / "config.yaml"
text = path.read_text(encoding="utf-8")

pattern = re.compile(
    r'(    [^\n:]+:\n'
    r'      top: "([^"]+)"\n'
    r'      bottom: "[^"]+"\n'
    r'      label: "[^"]+"\n'
    r'      category: ")([^"]+)(")'
)


def cat(top):
    if top == "元宝":
        return "元宝兑换材料"
    if top == "银币":
        return "银币兑换"
    return "兑换元宝"


def repl(m):
    return m.group(1) + cat(m.group(2)) + m.group(4)


new, n = pattern.subn(repl, text)
path.write_text(new, encoding="utf-8")
data = yaml.safe_load(new)
cats = {}
for c in data["screen"]["combinations"].values():
    cats[c["category"]] = cats.get(c["category"], 0) + 1
print("replaced", n, "categories", cats)
