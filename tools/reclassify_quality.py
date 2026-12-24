# -*- coding: utf-8 -*-
import re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
path = ROOT / "config.yaml"
text = path.read_text(encoding="utf-8")
data = yaml.safe_load(text)
screen = data["screen"]

ORANGE = {
    "残虹", "渊虹", "巨阙", "墨眉", "鲨齿", "太阿", "天问", "蚩尤剑", "干将莫邪",
    "纵横战袍", "苍云甲", "独黑斗篷", "万象", "白羽绸衣", "蛟龙", "月华战袍", "赤霄",
    "精卫石", "传国玉玺", "白玉", "罡星戒", "共工戒",
}
MATERIAL = {"天灯", "培养丹", "内力丹", "蓝色锻造石"}
PURPLE_NORMAL = {"驱虎令", "墨家弟子服", "破阵霸王枪", "宫廷华服", "天香幻彩衣", "非攻", "星云法衣", "冰魄戒", "天河霓裳"}
BLUE_NORMAL = {"黄铜指环", "连环锁子甲", "绣花布衣", "夜行衣", "银针", "杀手服", "螭魅刺", "剑士服", "链蛇软剑", "龙纹长枪", "玉箫", "瀚海锦衣", "雷神锤", "嗜血双匕"}
GREEN_NORMAL = {"匕首", "铁剑", "八卦铁蜈蚣", "长棍", "碧玉环", "狼牙爪", "机关伞", "青龙黑袍", "训鹿刃", "藤木弓"}
BLUE_FRAG = {"玉箫碎片", "讹兽护符碎片", "白狐护符碎片", "锦鲤护符碎片", "金蝉护符碎片"}
GREEN_FRAG = {"初级玄武碎片"}

SUB = {
    "material": "道具材料兑换元宝",
    "purple": "紫色装备/碎片兑换元宝",
    "blue": "蓝色装备/碎片兑换元宝",
    "green": "绿色装备/碎片兑换元宝",
}


def base(name):
    return name[:-2] if name.endswith("碎片") else name


def subgroup(top):
    if top.startswith("元宝") or top == "银币":
        return ""
    if top in MATERIAL:
        return SUB["material"]
    if top in PURPLE_NORMAL:
        return SUB["purple"]
    if top in BLUE_NORMAL:
        return SUB["blue"]
    if top in GREEN_NORMAL:
        return SUB["green"]
    if top.endswith("碎片"):
        if base(top) in ORANGE:
            return None
        if top in GREEN_FRAG:
            return SUB["green"]
        if top in BLUE_FRAG:
            return SUB["blue"]
        return SUB["purple"]
    return SUB["purple"]


# Keep only non-orange template entries.
fragments = {}
for name, item in (screen.get("fragment_templates", {}) or {}).items():
    if base(name) in ORANGE:
        continue
    fragments[name] = item

combos = {}
for key, item in screen["combinations"].items():
    top = item.get("top", "")
    if key.startswith("frag_") and base(top) in ORANGE:
        continue
    if not key.startswith("frag_") and top in ORANGE:
        continue
    item = dict(item)
    sg = subgroup(top) if key not in ("银币_任意",) and not key.startswith("design_") else ""
    if sg is None:
        continue
    if sg:
        item["subgroup"] = sg
    else:
        item.pop("subgroup", None)
    combos[key] = item

# Replace the two generated blocks in the source text without dumping the whole file.
def frag_block():
    lines = ["  # 装备/饰品碎片：只保留绿/蓝/紫品质，橙色已排除\n", "  fragment_templates:\n"]
    for name in sorted(fragments):
        lines.append('    %s:\n' % name)
        lines.append('      template: "assets/templates/fragments/%s.png"\n' % name)
        lines.append('      alias: "%s"\n' % name)
    return "".join(lines) + "\n"


def combos_block():
    lines = ["  combinations:\n"]
    for key, item in combos.items():
        lines.append("    %s:\n" % key)
        for field in ("top", "bottom", "label", "category", "subgroup"):
            if item.get(field) is not None and item.get(field) != "":
                lines.append('      %s: "%s"\n' % (field, item[field]))
        lines.append("      count: %d\n" % int(item.get("count", 0) or 0))
        lines.append("      enabled: %s\n" % ("true" if item.get("enabled", True) else "false"))
    return "".join(lines) + "\n"


text = re.sub(r"(?ms)^  # 装备/饰品碎片.*?^  fragment_templates:.*?(?=^  combinations:)", frag_block(), text)
text = re.sub(r"(?ms)^  combinations:.*?(?=^  enabled:)", combos_block(), text)
path.write_text(text, encoding="utf-8")
check = yaml.safe_load(text)
print("fragments", len(check["screen"]["fragment_templates"]), "combos", len(check["screen"]["combinations"]))
from collections import Counter
print(Counter(c.get("subgroup", "") for c in check["screen"]["combinations"].values()))

# Remove orange fragment template files, keep all others.
for p in (ROOT / "assets" / "templates" / "fragments").glob("*.png"):
    if base(p.stem) in ORANGE:
        p.unlink()

