# -*- coding: utf-8 -*-
import yaml
from pathlib import Path

root = Path(__file__).resolve().parent.parent
cfg = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))
combos = cfg["screen"]["combinations"]
order = ["兑换元宝", "元宝兑换材料", "银币兑换"]
lines = [
    "# 200 次刷新统计",
    "",
    "统计时间：2026-12-02",
    "",
    "- 刷新次数：200",
    "- 记录列数：800（每版面 4 列）",
    "- 识别到的上下组合：95 种",
    "- 组合分为三大类：兑换元宝、元宝兑换材料、银币兑换",
    "- **元宝兑换目标只保留设计图，典籍全部排除**",
    "- 200 次中出现了精钢底座、玄铁箱 2 种设计图；其余 4 种从道具列表补齐",
    "- 装备与对应碎片合并为一个组合（共 62 种绿/蓝/紫碎片，橙色已排除）",
    "",
]
for cat in order:
    items = [(k, v) for k, v in combos.items() if v.get("category") == cat]
    if not items:
        continue
    lines += ["## %s（%d 项）" % (cat, len(items)), "", "| 组合 | 200 次中出现 |", "| --- | ---: |"]
    for key, v in sorted(items, key=lambda kv: -int(kv[1].get("count", 0))):
        lines.append("| %s | %d |" % (v.get("label", key), int(v.get("count", 0) or 0)))
    lines.append("")
lines += [
    "## 说明",
    "",
    "- 典籍组合（如元宝→慎子、元宝→司马法）不计入设计图，也不在本次开关中。",
    "- 橙色、金色、银色等非绿/蓝/紫道具未纳入本次开关。",
    "- 品质按图标品质色归类；如果个别道具品质判断不对，可在 `config.yaml` 的 `category` 里调整。",
    "- 原始明细见 `collect/pairs.csv`，图标见 `collect/contact_sheet.png`。",
]
(root / "docs").mkdir(exist_ok=True)
(root / "docs" / "刷新统计.md").write_text("\n".join(lines), encoding="utf-8")
print("wrote docs/刷新统计.md", len(lines))
