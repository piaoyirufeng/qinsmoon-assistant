# -*- coding: utf-8 -*-
import json
import sys
from pathlib import Path
from collections import Counter
import cv2

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
COLLECT = ROOT / "collect"
from bot.config import Config
from bot.vision import TemplateMatcher, imread_unicode

cfg = Config(str(ROOT / "config.yaml"))
vm = TemplateMatcher(cfg)
clusters = json.loads((COLLECT / "name_iou.json").read_text(encoding="utf-8"))
name_to_nid = {c["name"]: c["id"] for c in clusters}
samples = [json.loads(l) for l in (COLLECT / "index.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

# selected top names and their nids
selected = {}
for nid, item in {
    "n_002": "匕首", "n_003": "蓝色锻造石", "n_007": "内力丹", "n_010": "驱虎令",
    "n_011": "黄铜指环", "n_014": "墨家弟子服", "n_015": "铁剑", "n_022": "八卦铁蜈蚣",
    "n_023": "破阵霸王枪", "n_025": "连环锁子甲", "n_027": "长棍", "n_028": "宫廷华服",
    "n_029": "天香幻彩衣", "n_032": "碧玉环", "n_033": "非攻", "n_034": "绣花布衣",
    "n_035": "夜行衣", "n_037": "星云法衣", "n_038": "狼牙爪", "n_040": "机关伞",
    "n_044": "青龙黑袍", "n_045": "天河霓裳", "n_046": "银针", "n_047": "杀手服",
    "n_048": "螭魅刺", "n_054": "嗜血双匕", "n_055": "训鹿刃", "n_057": "剑士服",
    "n_060": "雷神锤", "n_061": "藤木弓", "n_064": "链蛇软剑", "n_068": "龙纹长枪",
    "n_069": "玉箫", "n_070": "瀚海锦衣", "n_072": "冰魄戒",
}.items():
    selected[nid] = item

ok = bad = 0
errors = Counter()
for s in samples:
    if s["side"] != "top":
        continue
    nid = name_to_nid.get(s["name"])
    expected = selected.get(nid)
    if not expected:
        continue
    img = imread_unicode(s["icon"])
    h, w = img.shape[:2]
    img = img[(h - 140) // 2:(h + 140) // 2, (w - 140) // 2:(w + 140) // 2]
    best, score = None, -1
    for name, tpl in vm.top_templates.items():
        if tpl.shape != img.shape:
            continue
        r = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
        v = float(r.max())
        if v > score:
            best, score = name, v
    if best == expected:
        ok += 1
    else:
        bad += 1
        errors[(expected, best, round(score, 3))] += 1
print("selected top samples:", ok + bad, "ok:", ok, "bad:", bad)
for k, v in errors.most_common(20):
    print(v, k)
