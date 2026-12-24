# -*- coding: utf-8 -*-
"""Turn the 200-board collection into templates + config combinations."""
from __future__ import print_function

import json
import re
import shutil
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
COLLECT = ROOT / "collect"
TPL = ROOT / "assets" / "templates"

# n_id -> (display name, category).  n_001 is 元宝; 典籍 are intentionally excluded.
TOP_META = {
    "n_002": ("匕首", "green"),
    "n_003": ("蓝色锻造石", "blue"),
    "n_007": ("内力丹", "purple"),
    "n_010": ("驱虎令", "green"),
    "n_011": ("黄铜指环", "blue"),
    "n_014": ("墨家弟子服", "purple"),
    "n_015": ("铁剑", "green"),
    "n_022": ("八卦铁蜈蚣", "green"),
    "n_023": ("破阵霸王枪", "purple"),
    "n_025": ("连环锁子甲", "blue"),
    "n_027": ("长棍", "green"),
    "n_028": ("宫廷华服", "purple"),
    "n_029": ("天香幻彩衣", "purple"),
    "n_032": ("碧玉环", "green"),
    "n_033": ("非攻", "purple"),
    "n_034": ("绣花布衣", "blue"),
    "n_035": ("夜行衣", "blue"),
    "n_037": ("星云法衣", "purple"),
    "n_038": ("狼牙爪", "green"),
    "n_040": ("机关伞", "green"),
    "n_044": ("青龙黑袍", "green"),
    "n_045": ("天河霓裳", "blue"),
    "n_046": ("银针", "blue"),
    "n_047": ("杀手服", "blue"),
    "n_048": ("螭魅刺", "blue"),
    "n_054": ("嗜血双匕", "green"),
    "n_055": ("训鹿刃", "green"),
    "n_057": ("剑士服", "blue"),
    "n_060": ("雷神锤", "green"),
    "n_061": ("藤木弓", "green"),
    "n_064": ("链蛇软剑", "blue"),
    "n_068": ("龙纹长枪", "blue"),
    "n_069": ("玉箫", "blue"),
    "n_070": ("瀚海锦衣", "blue"),
    "n_072": ("冰魄戒", "purple"),
}
DESIGNS = {
    "n_006": "精钢底座设计图",
    "n_013": "玄铁箱设计图",
}
CATEGORY_LABEL = {
    "green": "绿色道具",
    "blue": "蓝色道具",
    "purple": "紫色道具",
    "material": "材料/货币",
    "design": "设计图",
}


def crop140(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGB")
    w, h = im.size
    left, top = (w - 140) // 2, (h - 140) // 2
    im.crop((left, top, left + 140, top + 140)).save(dst)


def replace_block(text, key, next_key, block):
    pat = re.compile(r"(?ms)^  %s:\n.*?(?=^  %s:)" % (re.escape(key), re.escape(next_key)))
    new, n = pat.subn(block, text)
    if n != 1:
        raise RuntimeError("replace block %s failed (%d)" % (key, n))
    return new


def main():
    clusters = {c["id"]: c for c in json.loads((COLLECT / "name_iou.json").read_text(encoding="utf-8"))}
    catalog = json.loads((COLLECT / "catalog.json").read_text(encoding="utf-8"))
    pair_counts = {(p["top"], p["bottom"]): p["count"] for p in catalog["pairs"]}

    targets = {
        "银币": "assets/templates/target_银币.png",
        "天灯": "assets/templates/target_天灯.png",
        "培养丹": "assets/templates/target_培养丹.png",
        "元宝": "assets/templates/target_元宝.png",
    }
    combos = []
    # Existing material/currency rules.
    combos.append({"key": "银币_任意", "top": "银币", "bottom": "*", "label": "银币 → 下方任意",
                   "category": "材料/货币", "count": 0, "enabled": True})
    combos.append({"key": "天灯_元宝", "top": "天灯", "bottom": "元宝", "label": "天灯 → 元宝",
                   "category": "绿色道具", "count": 0, "enabled": True})
    combos.append({"key": "培养丹_元宝", "top": "培养丹", "bottom": "元宝", "label": "培养丹 → 元宝",
                   "category": "紫色道具", "count": 0, "enabled": True})

    for nid, (name, quality) in TOP_META.items():
        src = clusters[nid]["icon"]
        rel = "assets/templates/items/%s/%s.png" % (quality, name)
        crop140(src, ROOT / rel)
        targets[name] = rel
        count = pair_counts.get((nid, "n_001"), 0)
        combos.append({
            "key": "item_%s_%s" % (quality, name),
            "top": name,
            "bottom": "元宝",
            "label": "%s → 元宝" % name,
            "category": CATEGORY_LABEL[quality],
            "count": count,
            "enabled": count > 0,
        })

    bottom = {"元宝": "assets/templates/bottom_yuanbao.png"}
    for nid, name in DESIGNS.items():
        src = clusters[nid]["icon"]
        rel = "assets/templates/designs/%s.png" % name
        crop140(src, ROOT / rel)
        bottom[name] = rel
        count = pair_counts.get(("n_001", nid), 0)
        combos.append({
            "key": "design_%s" % name,
            "top": "元宝",
            "bottom": name,
            "label": "元宝 → %s" % name,
            "category": "设计图",
            "count": count,
            "enabled": True,
        })

    cfg_path = ROOT / "config.yaml"
    text = cfg_path.read_text(encoding="utf-8")
    (COLLECT / "config.before_catalog.yaml").write_text(text, encoding="utf-8")

    targets_block = "  targets:\n" + "".join(
        '    %s: "%s"\n' % (k, v) for k, v in targets.items()
    ) + "\n"
    bottom_block = "  bottom_templates:\n" + "".join(
        '    %s: "%s"\n' % (k, v) for k, v in bottom.items()
    ) + "\n"
    combo_lines = ["  combinations:\n"]
    for c in combos:
        combo_lines.append("    %s:\n" % c["key"])
        combo_lines.append('      top: "%s"\n' % c["top"])
        combo_lines.append('      bottom: "%s"\n' % c["bottom"])
        combo_lines.append('      label: "%s"\n' % c["label"])
        combo_lines.append('      category: "%s"\n' % c["category"])
        combo_lines.append("      count: %d\n" % c["count"])
        combo_lines.append("      enabled: %s\n" % ("true" if c["enabled"] else "false"))
    combos_block = "".join(combo_lines) + "\n"

    text = replace_block(text, "targets", "bottom_templates", targets_block)
    text = replace_block(text, "bottom_templates", "combinations", bottom_block)
    text = replace_block(text, "combinations", "enabled", combos_block)
    cfg_path.write_text(text, encoding="utf-8")
    data = yaml.safe_load(text)
    print("targets", len(data["screen"]["targets"]), "bottom", len(data["screen"]["bottom_templates"]),
          "combos", len(data["screen"]["combinations"]))
    print("enabled", sum(1 for c in data["screen"]["combinations"].values() if c.get("enabled")))
    print("categories", sorted({c.get("category") for c in data["screen"]["combinations"].values()}))


if __name__ == "__main__":
    main()
