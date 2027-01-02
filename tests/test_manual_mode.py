# -*- coding: utf-8 -*-
"""Regression tests for the manual-positioning-only mode.

These tests never touch a real emulator. They verify that:

- navigation / scheduler / unattended source files and APIs are gone;
- every module refuses a wrong or unknown current page before clicking;
- multi-page modules are split into single-page operations;
- the panel exposes one manual action per target page.
"""
from __future__ import print_function

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bot.manual import ManualPageError
from bot.page_locator import PageMatch
from daixing import DaixingBot
from hunpo import HunpoBot
from month_card import MonthCardBot
from soul_road import SoulRoadBot
from wending import WendingBot
from bot.treasure import TreasureBot
import updater


class _FakeLocator(object):
    def __init__(self, page=None, anchors=()):
        self.page = page
        self.visible = set(anchors)
        self.taps = []

    def screenshot(self):
        return object()

    def current_page(self, screen=None):
        if not self.page:
            return None
        return PageMatch(self.page, 0.99, 1, 1, 2, 2)

    def anchor(self, name, screen=None):
        return object() if name in self.visible else None

    def tap_anchor(self, name, screen=None, press_ms=100):
        self.taps.append(name)
        return object()


class _FakeRec(object):
    def __init__(self):
        self.failures = []

    def save_failure(self, label, screen, extra=None):
        self.failures.append((label, extra))
        return ""


def _source_files():
    names = ["control_panel.py", "panel_html.py", "run.py", "soul_road.py",
             "wending.py", "month_card.py", "daixing.py", "hunpo.py"]
    files = [ROOT / name for name in names]
    files += sorted((ROOT / "bot").glob("*.py"))
    return files


class RemovalTest(unittest.TestCase):
    def test_navigation_scheduler_and_beta_files_are_removed(self):
        removed = [
            "bot/navigation.py", "bot/modules.py", "bot/scheduler.py",
            "bot/tasks_impl.py", "scheduler_runner.py", "automation.py",
            "treasure_nav.py", "wending_nav.py", "supervisor.py",
            "unattended", "beta_plan.yaml", "BETA_PLAN.md",
        ]
        for rel in removed:
            self.assertFalse((ROOT / rel).exists(), rel)

    def test_no_navigation_or_scheduler_code_remains(self):
        banned = [
            "NavigationGraph", "GameNavigator", "ensure_main", "find_anchor",
            "scan_screens", "swipe_page", "locate_all_scroll",
            "WendingNavigator", "TreasureNavigator", "treasure_nav",
            "wending_nav", "scheduler_runner", "scheduler_status",
            "startScheduler", "scheduler/start", "/api/scheduler",
            "统一调度", "调度器", "托管中心", "supervisor.py", "unattended",
        ]
        for path in _source_files():
            text = path.read_text(encoding="utf-8")
            for token in banned:
                self.assertNotIn(token, text, "%s still contains %s" % (path.name, token))

    def test_every_module_has_a_manual_page_precondition(self):
        expectations = {
            "daixing.py": "require_page(",
            "hunpo.py": "require_page(",
            "month_card.py": "require_page(",
            "soul_road.py": "_require_manual_page",
            "wending.py": "_require_manual_page",
            "run.py": "TreasureBot",
        }
        for name, token in expectations.items():
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn(token, text, name)
        treasure = (ROOT / "bot" / "treasure.py").read_text(encoding="utf-8")
        self.assertIn("请先在游戏中手动打开对应活动页面", treasure)

    def test_config_has_no_navigation_or_schedule_sections(self):
        cfg = yaml.safe_load((ROOT / "config.default.yaml").read_text(encoding="utf-8"))
        automation = cfg.get("automation") or {}
        for key in ("tasks", "routes", "scrolls"):
            self.assertNotIn(key, automation)
        self.assertIn("pages", automation)
        self.assertIn("anchors", automation)

    def test_panel_is_manual_only_and_has_split_actions(self):
        html = (ROOT / "panel_html.py").read_text(encoding="utf-8")
        for needle in ("id=\"page-recruit\"", "id=\"page-month-super\"",
                       "startHunpoRecruit()", "startHunpoExchange()",
                       "startMonthMaterial()", "startMonthSuper()",
                       "本工具不会自动导航"):
            self.assertIn(needle, html, needle)
        for gone in ('id="schedulerModal"', "startScheduler(", "startHunpo()",
                     "startMonthCard(", 'id="btnStart"'):
            self.assertNotIn(gone, html, gone)

    def test_panel_has_no_scheduler_api(self):
        source = (ROOT / "control_panel.py").read_text(encoding="utf-8")
        self.assertNotIn("/api/scheduler", source)
        self.assertFalse(hasattr(__import__("control_panel"), "start_scheduler"))


class ManualRejectionTest(unittest.TestCase):
    def test_daixing_refuses_wrong_page_without_clicking(self):
        bot = object.__new__(DaixingBot)
        bot.page = _FakeLocator("main_city")
        bot.log = lambda message: None
        with self.assertRaises(ManualPageError) as ctx:
            bot.ensure_page()
        self.assertIn("代行司", str(ctx.exception))
        self.assertEqual(bot.page.taps, [])

    def test_treasure_refuses_wrong_page(self):
        class Vision(object):
            def has_page_guard(self, screen):
                return False, 0.1
        bot = object.__new__(TreasureBot)
        bot.vision = Vision()
        with self.assertRaises(RuntimeError) as ctx:
            bot._require_page(None)
        self.assertIn("请先在游戏中手动打开", str(ctx.exception))

    def test_soul_refuses_wrong_page_before_any_recovery_click(self):
        bot = object.__new__(SoulRoadBot)
        bot.guard = object()
        bot.guard_threshold = 0.85
        bot._screenshot = lambda: object()
        bot._match = lambda screen, template: (0.1, 0, 0)
        bot._save_failure = lambda screen, tag: ""
        with patch("soul_road.time.time", side_effect=[0.0, 2.0]):
            with self.assertRaises(RuntimeError) as ctx:
                bot._require_manual_page()
        self.assertIn("当前不在魂道页面", str(ctx.exception))

    def test_wending_refuses_wrong_page_without_clicking(self):
        bot = object.__new__(WendingBot)
        bot._shot = lambda: object()
        bot._is_board = lambda screen: (False, 0.1)
        with patch("wending.time.time", side_effect=[0.0, 2.0]):
            with self.assertRaises(RuntimeError) as ctx:
                bot._require_manual_page()
        self.assertIn("当前不在问鼎挑战页面", str(ctx.exception))


class SplitOperationTest(unittest.TestCase):
    def test_hunpo_recruit_only_draws_and_never_enters_exchange(self):
        bot = object.__new__(HunpoBot)
        calls = []
        bot.log = lambda message: None
        bot.rec = _FakeRec()
        bot.colors = ["purple"]
        bot.draw_batches = 2
        bot.page = _FakeLocator("recruit")
        bot.draw_ten = lambda batches=None: calls.append(("draw", batches))
        bot.exchange_loop = lambda: calls.append(("exchange",)) or True
        self.assertTrue(bot.run("recruit"))
        self.assertEqual(calls, [("draw", None)])

    def test_hunpo_exchange_only_exchanges_and_never_draws(self):
        bot = object.__new__(HunpoBot)
        calls = []
        bot.log = lambda message: None
        bot.rec = _FakeRec()
        bot.colors = ["purple"]
        bot.draw_batches = 2
        bot.page = _FakeLocator("hunpo_exchange")
        bot.draw_ten = lambda batches=None: calls.append(("draw", batches))
        bot.exchange_loop = lambda: calls.append(("exchange",)) or True
        self.assertTrue(bot.run("exchange"))
        self.assertEqual(calls, [("exchange",)])

    def test_month_material_and_super_are_independent(self):
        bot = object.__new__(MonthCardBot)
        calls = []
        bot.log = lambda message: None
        bot.rec = _FakeRec()
        bot.claim_all = lambda: calls.append("material") or 1
        bot.claim_super = lambda: calls.append("super") or 2
        bot.page = _FakeLocator("month_card")
        self.assertEqual(bot.run("material"), 1)
        bot.page = _FakeLocator("super_month")
        self.assertEqual(bot.run("super"), 2)
        self.assertEqual(calls, ["material", "super"])
        with self.assertRaises(ValueError):
            bot.run("other")

    def test_hunpo_requires_explicit_valid_mode(self):
        bot = object.__new__(HunpoBot)
        with self.assertRaises(ValueError):
            bot.run("both")
        bot = object.__new__(MonthCardBot)
        with self.assertRaises(ValueError):
            bot.run("daily")


class UpgradeCleanupTest(unittest.TestCase):
    def test_update_removes_obsolete_navigation_and_scheduler_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in updater.OBSOLETE_FILES:
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# old module\n", encoding="utf-8")
            (root / "config.yaml").write_text("keep: true\n", encoding="utf-8")
            (root / "control_panel.py").write_text("# old panel\n", encoding="utf-8")
            zip_path = root / "update.zip"
            with zipfile.ZipFile(str(zip_path), "w") as zf:
                zf.writestr("control_panel.py", "# new panel\n")
                zf.writestr("version.txt", "1.6.4\n")
            with patch.object(updater, "ROOT", root):
                updater.apply_zip(zip_path)
            self.assertEqual((root / "version.txt").read_text(encoding="utf-8").strip(), "1.6.4")
            self.assertEqual((root / "control_panel.py").read_text(encoding="utf-8"), "# new panel\n")
            self.assertEqual((root / "config.yaml").read_text(encoding="utf-8"), "keep: true\n")
            for rel in updater.OBSOLETE_FILES:
                self.assertFalse((root / rel).exists(), rel)


if __name__ == "__main__":
    unittest.main(verbosity=2)
