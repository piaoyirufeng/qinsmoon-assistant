# -*- coding: utf-8 -*-
import re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "config.yaml").read_text(encoding="utf-8")
DATA = yaml.safe_load(TEXT)
SCREEN = DATA["screen"]

SUB = {
    "material": "道具材料兑换元宝",
    "green": "绿色装备/碎片兑换元宝",
    "blue": "蓝色装备/碎片兑换元宝",
    "purple": "紫色装备/碎片兑换元宝",
}
MATERIAL = {"天灯", "培养丹", "内力丹", "蓝色锻造石"}
GREEN = {"匕首", "铁剑", "八卦铁蜈蚣", "长棍", "碧玉环", "藤木弓", "黄铜指环", "墨家弟子服", "宫廷华服", "绣花布衣"}
BLUE = {"连环锁子甲", "夜行衣", "银针", "杀手服", "螭魅刺", "剑士服", "链蛇软剑", "龙纹长枪", "玉箫", "瀚海锦衣", "雷神锤", "嗜血双匕", "狼牙爪", "机关伞", "训鹿刃"}
PURPLE = {"破阵霸王枪", "天香幻彩衣", "非攻", "星云法衣", "冰魄戒", "驱虎令", "天河霓裳"}
MATERIAL_FRAG = set()
GREEN_FRAG = {"贵族佩剑碎片", "长棍碎片", "匕首碎片", "藤木弓碎片", "长矛碎片", "铁剑碎片", "铁爪碎片", "兽骨戒碎片", "珍珠项链碎片", "古木戒指碎片", "琳琅项链碎片", "降龙木碎片", "黄铜指环碎片", "墨家弟子服碎片", "宫廷华服碎片", "儒家弟子服碎片", "绣花布衣碎片", "青铜战甲碎片", "粗布衣碎片"}
BLUE_FRAG = {"嗜血双匕碎片", "狼牙爪碎片", "玉箫碎片", "无双腕轮碎片", "解牛刀碎片", "龙纹长枪碎片", "机关伞碎片", "机关手碎片", "商君匕碎片", "训鹿刃碎片", "银针碎片", "瞬飞轮碎片", "链蛇软剑碎片", "雷神锤碎片", "麒麟刺碎片", "虎符碎片", "杀手服碎片", "剑士服碎片", "夜行衣碎片", "天蚕幻彩衣碎片", "疾电披风碎片", "连环锁子甲碎片", "獬豸锦袍碎片"}
PURPLE_FRAG = {"霸天令碎片", "龙啸碎片", "凤鸣碎片", "冰魄戒碎片", "神行符碎片", "文曲服碎片", "升雪碎片", "天河霓裳碎片", "星云碎片", "凌虚碎片", "断水碎片", "乱神碎片", "灭魂碎片", "真刚碎片", "羽刃碎片", "号钟琴碎片", "雪霁碎片", "水寒碎片", "破阵霸王枪碎片", "非攻碎片"}
ALIAS = {"升雪": "升雪凌霄衣", "星云": "星云法衣"}

FRAG_QUALITY = {}
for n in GREEN_FRAG:
    FRAG_QUALITY[n] = "green"
for n in BLUE_FRAG:
    FRAG_QUALITY[n] = "blue"
for n in PURPLE_FRAG:
    FRAG_QUALITY[n] = "purple"


def q_for_normal(name):
    if name in MATERIAL:
        return "material"
    if name in GREEN:
        return "green"
    if name in BLUE:
        return "blue"
    if name in PURPLE:
        return "purple"
    return "purple"


def frag_base(name):
    return name[:-2] if name.endswith("碎片") else name


fragments = {}
for p in sorted((ROOT / "assets" / "templates" / "fragments").glob("*.png")):
    fragments[p.stem] = p.name

# Existing generated blocks
normal_combos = {}
for key, item in SCREEN["combinations"].items():
    if key.startswith("frag_"):
        continue
    if key in ("银币_任意",) or key.startswith("design_"):
        continue
    normal_combos[key] = dict(item)

used = set()
combos = []
for key, item in normal_combos.items():
    top = item["top"]
    q = q_for_normal(top)
    frag = None
    for fname in fragments:
        base = ALIAS.get(frag_base(fname), frag_base(fname))
        if base == top:
            frag = fname
            break
    variants = [top]
    if frag:
        variants.append(frag)
        used.add(frag)
        q = FRAG_QUALITY.get(frag, q)
        label = "%s（碎片）→ 元宝" % top
    else:
        label = item.get("label") or ("%s → 元宝" % top)
    combos.append({
        "key": key,
        "top": top,
        "bottom": "元宝",
        "label": label,
        "category": "兑换元宝",
        "subgroup": SUB[q],
        "count": int(item.get("count", 0) or 0),
        "enabled": bool(item.get("enabled", True)),
        "variants": variants,
    })

for fname in sorted(fragments):
    if fname in used:
        continue
    base = ALIAS.get(frag_base(fname), frag_base(fname))
    q = FRAG_QUALITY.get(fname, "purple")
    combos.append({
        "key": "frag_%s" % base,
        "top": fname,
        "bottom": "元宝",
        "label": "%s（碎片）→ 元宝" % base,
        "category": "兑换元宝",
        "subgroup": SUB[q],
        "count": 0,
        "enabled": True,
        "variants": [fname],
    })

# Keep design and silver rules unchanged.
for key, item in SCREEN["combinations"].items():
    if key == "银币_任意" or key.startswith("design_"):
        extra = dict(item)
        extra["key"] = key
        combos.append(extra)

order = {SUB["material"]: 0, SUB["green"]: 1, SUB["blue"]: 2, SUB["purple"]: 3, "": 4}
combos.sort(key=lambda c: (order.get(c.get("subgroup", ""), 9), c.get("label", "")))


def frag_block():
    lines = ["  # 绿/蓝/紫装备碎片（按图标背景色归类，橙色已排除）\n", "  fragment_templates:\n"]
    for name in sorted(fragments):
        lines.append('    %s:\n' % name)
        lines.append('      template: "assets/templates/fragments/%s.png"\n' % name)
        lines.append('      alias: "%s"\n' % name)
    return "".join(lines) + "\n"


def combo_block():
    lines = ["  combinations:\n"]
    for c in combos:
        lines.append("    %s:\n" % c["key"])
        lines.append('      top: "%s"\n' % c["top"])
        lines.append('      bottom: "%s"\n' % c["bottom"])
        lines.append('      label: "%s"\n' % c["label"])
        lines.append('      category: "%s"\n' % c["category"])
        if c.get("subgroup"):
            lines.append('      subgroup: "%s"\n' % c["subgroup"])
        if len(c.get("variants", [])) > 1:
            lines.append("      variants:\n")
            for v in c["variants"]:
                lines.append('        - "%s"\n' % v)
        lines.append("      count: %d\n" % c["count"])
        lines.append("      enabled: %s\n" % ("true" if c["enabled"] else "false"))
    return "".join(lines) + "\n"


TEXT = re.sub(r"(?ms)^  # [^\n]*碎片[^\n]*\n.*?^  fragment_templates:.*?(?=^  combinations:)", frag_block(), TEXT)
TEXT = re.sub(r"(?ms)^  combinations:.*?(?=^  enabled:)", combo_block(), TEXT)
(ROOT / "config.yaml").write_text(TEXT, encoding="utf-8")
check = yaml.safe_load(TEXT)
cs = check["screen"]["combinations"]
from collections import Counter
print("fragments", len(check["screen"]["fragment_templates"]), "combos", len(cs))
print(Counter(c.get("subgroup", "") for c in cs.values()))
print("multi-variant", sum(1 for c in cs.values() if len(c.get("variants", [])) > 1))
