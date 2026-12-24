# -*- coding: utf-8 -*-
"""Crop equipment/accessory fragment icons from the fragment tab screenshots."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "collect"
OUT = ROOT / "assets" / "templates" / "fragments"
OUT.mkdir(parents=True, exist_ok=True)
XS = [240, 570, 900, 1210]
PAGES = {
    "frag1": [700, 1100, 1500, 1900],
    "frag2": [750, 1150, 1550, 1950],
    "frag3": [750, 1150, 1550, 1950],
    "frag4": [750, 1150, 1550, 1950],
    "frag5": [800, 1200, 1600, 2000],
    "frag6": [800, 1200, 1600],
}
# page -> row -> names by column; None means skip (典籍/空白)
NAMES = {
    "frag1": [
        [None, None, "升雪凌霄衣碎片", "玉箫碎片"],
        ["讹兽护符碎片", "白狐护符碎片", "锦鲤护符碎片", "金蝉护符碎片"],
        ["号钟琴碎片", "初级玄武碎片", None, None],
        [None, None, None, None],
    ],
    "frag2": [
        [None, None, None, None],
        [None, None, None, None],
        [None, None, "花间雾碎片", "金乌神饰碎片"],
        ["道经师宝玉碎片", "珊瑚樽碎片", "百鸟信物碎片", "月光耳坠碎片"],
    ],
    "frag3": [
        ["三军虎符碎片", "和氏璧碎片", "神农令碎片", "牡丹碎片"],
        ["女神之泪碎片", "共工戒碎片", "罡星戒碎片", "白玉碎片"],
        ["传国玉玺碎片", "精卫石碎片", "藏刃衣碎片", "幽兰素裳碎片"],
        ["无极黑袍碎片", "圣贤服碎片", "月狼锦纱碎片", "管事碎片"],
    ],
    "frag4": [
        ["醉梦碎片", "白羽绸衣碎片", "万象碎片", "独黑斗篷碎片"],
        ["苍云甲碎片", "纵横战袍碎片", "蛟龙碎片", "月华战袍碎片"],
        ["龙骧碎片", "撼地镰碎片", "煞魂蛇噬碎片", "潜蛟碎片"],
        ["衍天星迹碎片", "凤鸟自舞碎片", "朔日辉光碎片", "天照碎片"],
    ],
    "frag5": [
        ["怒涛碎片", "含光碎片", "环刃碎片", "镇岳碎片"],
        ["穿甲碎片", "无极碎片", "掩日碎片", "惊鲵碎片"],
        ["寒蝉碎片", "饮血碎片", "天命碎片", "千人千面碎片"],
        ["干将莫邪碎片", "虎魄碎片", "镇天碎片", "元戎碎片"],
    ],
    "frag6": [
        ["天罡碎片", "霸王碎片", "赤霄碎片", "蚩尤剑碎片"],
        ["天问碎片", "太阿碎片", "鲨齿碎片", "墨眉碎片"],
        ["巨阙碎片", "渊虹碎片", "残虹碎片", "秋骊碎片"],
    ],
}

count = 0
for page, rows in NAMES.items():
    im = Image.open(SRC / (page + ".png")).convert("RGB")
    ys = PAGES[page]
    for ri, names in enumerate(rows):
        for ci, name in enumerate(names):
            if not name:
                continue
            x, y = XS[ci], ys[ri]
            im.crop((x - 110, y - 110, x + 110, y + 110)).save(OUT / (name + ".png"))
            count += 1
print("cropped", count, "fragments to", OUT)
