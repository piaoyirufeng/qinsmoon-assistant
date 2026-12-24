# -*- coding: utf-8 -*-
import re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
names = sorted(p.stem for p in (ROOT / "assets" / "templates" / "fragments").glob("*.png"))
text = (ROOT / "config.yaml").read_text(encoding="utf-8")

frag_lines = ["  # 装备/饰品碎片：图标 -> 自身名称，命中后只参与碎片→元宝\n", "  fragment_templates:\n"]
for name in names:
    frag_lines.append('    %s:\n' % name)
    frag_lines.append('      template: "assets/templates/fragments/%s.png"\n' % name)
    frag_lines.append('      alias: "%s"\n' % name)
frag_block = "".join(frag_lines) + "\n"

# Replace the empty fragment_templates map or an existing generated block.
pat = re.compile(r"(?ms)^  # 装备碎片兼容.*?^  fragment_templates:.*?(?=^  combinations:)")
new, n = pat.subn(frag_block, text)
if n != 1:
    raise RuntimeError("fragment block replace failed: %d" % n)
text = new

combo_lines = []
for name in names:
    combo_lines.append("    frag_%s:\n" % name)
    combo_lines.append('      top: "%s"\n' % name)
    combo_lines.append('      bottom: "元宝"\n')
    combo_lines.append('      label: "%s → 元宝"\n' % name)
    combo_lines.append('      category: "兑换元宝"\n')
    combo_lines.append('      subgroup: "装备碎片"\n')
    combo_lines.append("      count: 0\n")
    combo_lines.append("      enabled: true\n")

marker = "\n  enabled:\n"
if marker not in text:
    raise RuntimeError("enabled marker missing")
text = text.replace(marker, "\n" + "".join(combo_lines) + marker, 1)
(ROOT / "config.yaml").write_text(text, encoding="utf-8")
data = yaml.safe_load(text)
combos = data["screen"]["combinations"]
frags = [k for k in combos if k.startswith("frag_")]
print("fragments", len(names), "combos", len(combos), "fragment combos", len(frags))
print("categories", {c["category"] for c in combos.values()})
