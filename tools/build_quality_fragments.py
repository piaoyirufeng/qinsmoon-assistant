# -*- coding: utf-8 -*-
"""Build purple/blue/green fragment templates from the quality-sorted pages."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "collect"
OUT = ROOT / "assets" / "templates" / "fragments"
OUT.mkdir(parents=True, exist_ok=True)
for p in OUT.glob("*.png"):
    p.unlink()

XS = [240, 570, 900, 1210]
YS = [700, 1100, 1500, 1900]
PAGES = {
    "qpage": [
        [None, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
        [None, "霸天令碎片", "龙啸碎片", "凤鸣碎片"],
    ],
    "qblue": [
        ["冰魄戒碎片", "神行符碎片", "文曲服碎片", "升雪碎片"],
        ["天河霓裳碎片", "星云碎片", "凌虚碎片", "断水碎片"],
        ["乱神碎片", "灭魂碎片", "真刚碎片", "羽刃碎片"],
        ["号钟琴碎片", "雪霁碎片", "水寒碎片", "破阵霸王枪碎片"],
    ],
    "qblue2": [
        ["非攻碎片", "嗜血双匕碎片", "狼牙爪碎片", "玉箫碎片"],
        ["无双腕轮碎片", "解牛刀碎片", "龙纹长枪碎片", "机关伞碎片"],
        ["机关手碎片", "商君匕碎片", "训鹿刃碎片", "银针碎片"],
        ["瞬飞轮碎片", "链蛇软剑碎片", "雷神锤碎片", "麒麟刺碎片"],
    ],
    "qgreen": [
        [None, "虎符碎片", "杀手服碎片", "剑士服碎片"],
        ["夜行衣碎片", "天蚕幻彩衣碎片", "疾电披风碎片", "连环锁子甲碎片"],
        ["獬豸锦袍碎片", "贵族佩剑碎片", "长棍碎片", "匕首碎片"],
        ["藤木弓碎片", "长矛碎片", "铁剑碎片", "铁爪碎片"],
    ],
    "qgreen2": [
        [None, None, None, None],
        ["兽骨戒碎片", "珍珠项链碎片", "古木戒指碎片", "琳琅项链碎片"],
        ["降龙木碎片", "黄铜指环碎片", "墨家弟子服碎片", "宫廷华服碎片"],
        ["儒家弟子服碎片", "绣花布衣碎片", "青铜战甲碎片", "粗布衣碎片"],
    ],
}

count = 0
for page, rows in PAGES.items():
    im = Image.open(SRC / (page + ".png")).convert("RGB")
    for ri, names in enumerate(rows):
        for ci, name in enumerate(names):
            if not name:
                continue
            x, y = XS[ci], YS[ri]
            im.crop((x - 60, y - 60, x + 60, y + 60)).save(OUT / (name + ".png"))
            count += 1
print("cropped", count, "quality fragments")


