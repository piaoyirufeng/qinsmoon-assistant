# -*- coding: utf-8 -*-
"""Offline regression tests. No emulator required.

Run:
    python tests/test_detection.py
"""
from __future__ import print_function

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.config import Config
from bot.digits import DigitReader, PowerReader
from bot.vision import TemplateMatcher, imread_unicode

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class DetectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 老样本只验证最初的三个组合；新组合单独用 treasure_new.png 验证。
        cfg = Config(ROOT / "config.yaml")
        cfg.data["screen"]["enabled_combos"] = ["银币_任意", "天灯_元宝", "培养丹_元宝"]
        cls.vm = TemplateMatcher(cfg)

    def _image(self, name):
        return imread_unicode(FIXTURES / name)

    def _trades(self, name):
        return [(t.name, t.column) for t in self.vm.find_trades(self._image(name))]

    def test_neiridan_is_ignored(self):
        # ref_0: 上方第1列是内力丹，下方第1列是元宝；已按要求排除内力丹
        self.assertEqual(self._trades("ref_0.png"), [])
        tops = self.vm.find_top_targets(self._image("ref_0.png"))
        self.assertEqual([t for t in tops if t.name in ("银币", "天灯", "培养丹")], [])

    def test_tiandeng_to_yuanbao(self):
        # ref_3: 上方第3列 天灯，下方第3列 元宝
        self.assertEqual(self._trades("ref_3.png"), [("天灯", 2)])

    def test_neiridan_second_sample_is_ignored(self):
        # ref_5: 上方第2列是内力丹，下方第2列是元宝；已按要求排除内力丹
        self.assertEqual(self._trades("ref_5.png"), [])

    def test_peiyangdan_to_yuanbao(self):
        # 用户截图：上方第3列 培养丹，下方第3列 元宝 x5
        self.assertEqual(self._trades("live_current.png"), [("培养丹", 2)])

    def test_tianhe_nishang_is_purple(self):
        import numpy as np
        cfg = Config(ROOT / "config.yaml")
        cfg.data["screen"]["color_mode"] = True
        vm = TemplateMatcher(cfg)
        img = np.full((2560, 1440, 3), 235, dtype=np.uint8)
        x = vm.columns[0]
        tpl = imread_unicode(ROOT / "assets" / "templates" / "items" / "purple" / "天河霓裳.png")
        h, w = tpl.shape[:2]
        img[850 - h // 2:850 + h // 2, x - w // 2:x + w // 2] = tpl
        yb = vm.bottom_templates["元宝"]
        h, w = yb.shape[:2]
        img[1450 - h // 2:1450 + h // 2, x - w // 2:x + w // 2] = yb
        self.assertEqual([(t.key, t.label) for t in vm.find_trades(img)],
                         [("color_yuanbao_purple", "紫色 → 元宝")])

    def test_no_trade_when_bottom_is_material(self):
        # board_2: 下方第2列是培养丹（材料），不是元宝；不能把它当目标卖掉
        self.assertEqual(self._trades("board_2.png"), [])

    def test_disabled_combo_is_ignored(self):
        cfg = Config(ROOT / "config.yaml")
        cfg.data["screen"]["enabled"]["长棍"] = False
        cfg.data["screen"]["enabled"]["天灯"] = False
        vm = TemplateMatcher(cfg)
        self.assertEqual([], [(t.name, t.column) for t in vm.find_trades(self._image("ref_3.png"))])

    def test_yinbi_any_bottom(self):
        # scan_top_2: 上方第2列 银币；下方第2列是银币（不是元宝）也必须换
        trades = self.vm.find_trades(self._image("scan_top_2.png"))
        self.assertEqual([(t.name, t.column, t.rule) for t in trades], [("银币", 1, "any")])
        tops = self.vm.find_top_targets(self._image("scan_top_2.png"))
        old_tops = [t for t in tops if t.name in ("银币", "天灯", "培养丹")]
        self.assertEqual([(t.name, t.column) for t in old_tops], [("银币", 1)])

    def test_current_board_excludes_dianji(self):
        # 当前盘面不能把典籍当目标；蓝色锻造石→银币是允许的
        vm = TemplateMatcher(Config(ROOT / "config.yaml"))
        trades = vm.find_trades(self._image("treasure_new.png"))
        self.assertFalse(any("慎子" in (t.bottom_name or t.name) for t in trades))

    def test_design_and_item_combos(self):
        # 合成盘面：元宝→精钢底座设计图；内力丹→元宝
        import numpy as np
        vm = TemplateMatcher(Config(ROOT / "config.yaml"))
        img = np.full((2560, 1440, 3), 235, dtype=np.uint8)
        x0, x1 = vm.columns[0], vm.columns[1]
        top = vm.top_templates["元宝"]
        bottom = vm.bottom_templates["精钢底座设计图"]
        img[850 - 70:850 + 70, x0 - 70:x0 + 70] = top
        img[1450 - 70:1450 + 70, x0 - 70:x0 + 70] = bottom
        top2 = vm.top_templates["内力丹"]
        yuanbao = vm.bottom_templates["元宝"]
        img[850 - 70:850 + 70, x1 - 70:x1 + 70] = top2
        img[1450 - 70:1450 + 70, x1 - 70:x1 + 70] = yuanbao
        trades = vm.find_trades(img)
        self.assertEqual(
            [(t.key, t.column) for t in trades],
            [("design_精钢底座设计图", 0), ("item_purple_内力丹", 1)],
        )

    def test_ocr_disabled_design_is_not_replaced_by_similar_template(self):
        # A mislabeled/missing template can make an enabled design look like
        # the disabled design that is actually on the board.  When OCR reads
        # the disabled label, the stale template trade must be dropped.
        import numpy as np

        cfg = Config(ROOT / "config.yaml")
        cfg.data["screen"]["enabled_combos"] = ["design_玄铁外壳设计图"]
        vm = TemplateMatcher(cfg)
        vm.bottom_templates["玄铁外壳设计图"] = vm.bottom_templates["精钢底座设计图"].copy()
        img = np.full((2560, 1440, 3), 235, dtype=np.uint8)
        x = vm.columns[0]
        top = vm.top_templates["元宝"]
        h, w = top.shape[:2]
        img[850 - h // 2:850 + h // 2, x - w // 2:x + w // 2] = top
        bottom = vm.bottom_templates["精钢底座设计图"]
        h, w = bottom.shape[:2]
        img[1450 - h // 2:1450 + h // 2, x - w // 2:x + w // 2] = bottom
        with patch("bot.ocr.available", return_value=True), \
                patch("bot.ocr.ocr_text", return_value="精钢底座设计图"):
            trades = vm.find_trades(img)
        self.assertEqual(trades, [])

    def test_fragment_to_yuanbao(self):
        import numpy as np
        vm = TemplateMatcher(Config(ROOT / "config.yaml"))
        img = np.full((2560, 1440, 3), 235, dtype=np.uint8)
        x = vm.columns[0]
        top = imread_unicode(ROOT / "assets" / "templates" / "fragments" / "玉箫碎片.png")
        bot = vm.bottom_templates["元宝"]
        h, w = top.shape[:2]
        img[850 - h // 2:850 + h // 2, x - w // 2:x + w // 2] = top
        img[1450 - 70:1450 + 70, x - 70:x + 70] = bot
        trades = vm.find_trades(img)
        # 装备/碎片组合已移除，改由颜色模式处理，因此不再产生具名碎片交易。
        self.assertEqual(trades, [])

    def test_color_silver_is_independent(self):
        import numpy as np
        cfg = Config(ROOT / "config.yaml")
        cfg.data["screen"]["color_mode"] = True
        cfg.data["screen"]["color_groups"] = []
        cfg.data["screen"]["color_groups_silver"] = ["green"]
        vm = TemplateMatcher(cfg)
        img = np.full((2560, 1440, 3), 235, dtype=np.uint8)
        x = vm.columns[0]
        # Real layout: upper row = cost (绿色), lower row = reward (银币).
        cost = imread_unicode(ROOT / "assets" / "templates" / "items" / "green" / "匕首.png")
        reward = vm.bottom_templates["银币"]
        h, w = cost.shape[:2]
        img[850 - h // 2:850 + h // 2, x - w // 2:x + w // 2] = cost
        h, w = reward.shape[:2]
        img[1450 - h // 2:1450 + h // 2, x - w // 2:x + w // 2] = reward
        self.assertEqual([(t.key, t.bottom_name) for t in vm.find_trades(img)],
                         [("color_silver_green", "银币")])

    def test_contribution_reader(self):
        # 实机截图裁出的“4148”贡献值区域
        reader = DigitReader((0, 0, 200, 65))
        self.assertEqual(reader.read(self._image("contribution_region.png")), 4148)

    def test_soul_power_reader(self):
        # 魂道实机截图：19.7亿 / 3.4亿 / 2.2亿 / 1.8亿 / 815（纯数字为原始值）
        reader = PowerReader()
        img = self._image("soul_after.png")
        regions = [
            (315, 1035, 470, 1100),
            (1025, 1025, 1170, 1095),
            (680, 1425, 820, 1495),
            (315, 1735, 460, 1810),
            (1030, 1735, 1170, 1810),
        ]
        values = [reader.read(img, r)[0] for r in regions]
        expected = [1.97e9, 3.4e8, 2.2e8, 1.8e8, 815.0]
        for actual, want in zip(values, expected):
            self.assertAlmostEqual(actual, want, places=0)
        self.assertEqual(values.index(min(values)), 4)

    def test_soul_power_rejects_skipped_digit_with_unit(self):
        # 19.7亿 with a missed 9 must not become 1.7亿 and be accepted.
        reader = PowerReader()
        original = reader.digit_reader._classify

        def classify_without_nine(mask, min_margin=0.0):
            digit = original(mask, min_margin=min_margin)
            return None if digit == "9" else digit

        reader.digit_reader._classify = classify_without_nine
        img = self._image("soul_after.png")
        self.assertIsNone(reader.read(img, (315, 1035, 470, 1100)))

    def test_soul_power_reader_old_board_variants(self):
        # Older board font: 11.2亿 / 4.0亿 / 7.3亿 / 1.3亿 / 21.1亿.
        # This guards against adding an "8" sample that makes 3 read as 8.
        reader = PowerReader()
        img = self._image("soul_values_old.png")
        regions = [
            (0, 0, 155, 65), (0, 65, 145, 135), (0, 135, 140, 205),
            (0, 205, 145, 280), (0, 280, 140, 355),
        ]
        values = [reader.read(img, r)[0] for r in regions]
        expected = [1.12e9, 4.0e8, 7.3e8, 1.3e8, 2.11e9]
        for actual, want in zip(values, expected):
            self.assertAlmostEqual(actual, want, places=0)

    def test_digit_margin_rejects_near_tie(self):
        import numpy as np

        reader = PowerReader()
        mask = (reader.digit_reader.templates[0][1] > 0.4).astype(np.uint8) * 255
        self.assertIsNone(reader.digit_reader._classify(mask, min_margin=1.0))
        self.assertIsNotNone(reader.digit_reader._classify(mask, min_margin=0.0))

    def test_soul_power_long_value_with_split_unit(self):
        # target5 "9064.2万": 6 is ambiguous without its sample, 万 splits
        # into two components, and the value needs a wider scan padding.
        from soul_road import SoulRoadBot

        class ReaderOnly(object):
            reader = PowerReader()

        img = self._image("soul_power_9064.png")
        value = SoulRoadBot._read_power_value(
            ReaderOnly(), img, (100, 6, 240, 81))
        self.assertAlmostEqual(value, 90642000.0, places=0)

    def test_soul_power_twenty_nine_with_zero(self):
        # target5 "20.9亿": 0 must not be rejected as a near-tie with 8.
        from soul_road import SoulRoadBot

        class ReaderOnly(object):
            reader = PowerReader()

        img = self._image("soul_power_209.png")
        value = SoulRoadBot._read_power_value(
            ReaderOnly(), img, (64, 6, 204, 81))
        self.assertAlmostEqual(value, 2090000000.0, places=0)

    def test_negative_page_guard(self):
        img = self._image("events3.png")
        ok, score = self.vm.has_page_guard(img)
        self.assertFalse(ok)
        self.assertLess(score, 0.85)


if __name__ == "__main__":
    unittest.main(verbosity=2)
