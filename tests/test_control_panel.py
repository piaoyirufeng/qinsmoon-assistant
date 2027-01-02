# -*- coding: utf-8 -*-
"""Offline regression tests for panel settings and manual task lifecycle."""
from __future__ import print_function

import io
import json
import sys
import tempfile
import threading
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import control_panel
from bot.adb_serial import normalize_serial, is_valid_serial


def _plain_state():
    state = object.__new__(control_panel.BotState)
    state.lock = threading.RLock()
    state.running = False
    state.status = "空闲"
    state.lines = deque(maxlen=5000)
    state.dropped = 0
    state.process = None
    state.reader = None
    state.task = None
    state.current_subtask = None
    state.progress = ""
    return state


class _FakeProcess(object):
    def __init__(self, output="new log line\n"):
        self.stdout = io.StringIO(output)

    def wait(self, timeout=None):
        return 0

    def poll(self):
        return 0


class ControlPanelTest(unittest.TestCase):
    def test_serial_normalization(self):
        self.assertEqual(normalize_serial("16416"), "127.0.0.1:16416")
        self.assertEqual(normalize_serial(" 127.0.0.1：16416 "), "127.0.0.1:16416")
        self.assertTrue(is_valid_serial("emulator-5554"))
        self.assertFalse(is_valid_serial("bad serial/中文"))

    def test_all_named_combos_off_is_passed_explicitly(self):
        settings = {
            "mode": "live", "max_exchanges": 0, "max_refreshes": 0,
            "max_runtime_minutes": 0, "target_contribution": 0,
            "contribution_check_interval": 10, "contribution_near_target": 500,
            "max_exchange_failures": 0, "click_ms": 80, "fast_mode": False,
            "color_groups": ["green"], "color_groups_silver": [],
            "combos": {"item_x": False}, "enabled": {}, "serial": "",
        }
        cmd = control_panel.build_command(settings, ["item_x"])
        self.assertEqual(cmd[cmd.index("--combos") + 1], "")

    def test_save_settings_preserves_other_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gui_settings.json"
            path.write_text(json.dumps({
                "soul": {"max_challenges": 30},
                "wending": {"max_challenges": 7},
                "legacy_section": {"keep": True},
                "disclaimer_accepted": True,
            }), encoding="utf-8")
            with patch.object(control_panel, "SETTINGS_PATH", path):
                state = _plain_state()
                state.save_settings({"max_exchanges": 5, "combos": {"item_x": True}})
            data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["soul"], {"max_challenges": 30})
        self.assertEqual(data["wending"], {"max_challenges": 7})
        self.assertEqual(data["legacy_section"], {"keep": True})
        self.assertTrue(data["disclaimer_accepted"])
        self.assertEqual(data["max_exchanges"], 5)

    def test_daixing_hunpo_settings_are_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gui_settings.json"
            path.write_text(json.dumps({
                "daixing": {"stamina_extra": 120, "source": "chicken"},
                "hunpo": {"colors": ["purple"], "draw_batches": 2},
            }), encoding="utf-8")
            with patch.object(control_panel, "SETTINGS_PATH", path):
                settings, _ = control_panel.default_settings()
        self.assertEqual(settings["daixing"], {"stamina_extra": 120, "source": "chicken"})
        self.assertEqual(settings["hunpo"], {"colors": ["purple"], "draw_batches": 2})

    def test_default_settings_have_no_scheduler_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(control_panel, "SETTINGS_PATH",
                              Path(tmp) / "gui_settings.json"):
                settings, _ = control_panel.default_settings()
        for key in ("scheduler_members", "scheduler_tasks",
                    "scheduler_loop", "scheduler_interval"):
            self.assertNotIn(key, settings)

    def test_month_commands_use_split_modes(self):
        serial = "127.0.0.1:16416"
        material = control_panel.build_month_card_command({"serial": serial}, "material")
        super_value = control_panel.build_month_card_command({"serial": serial}, "super")
        self.assertEqual(material[material.index("--mode") + 1], "material")
        self.assertEqual(super_value[super_value.index("--mode") + 1], "super")
        self.assertEqual(material[material.index("--serial") + 1], serial)
        self.assertEqual(super_value[super_value.index("--serial") + 1], serial)
        with self.assertRaises(ValueError):
            control_panel.build_month_card_command({"serial": serial}, "both")

    def test_hunpo_commands_use_split_modes(self):
        payload = {"hunpo": {"colors": ["purple"], "draw_batches": 2,
                              "serial": "127.0.0.1:16416"}}
        recruit_settings = control_panel.parse_hunpo_settings(payload, mode="recruit")
        recruit = control_panel.build_hunpo_command(recruit_settings, "recruit")
        self.assertEqual(recruit[recruit.index("--mode") + 1], "recruit")
        self.assertEqual(recruit[recruit.index("--draw-batches") + 1], "2")
        self.assertNotIn("--color", recruit)

        exchange_settings = control_panel.parse_hunpo_settings(payload, mode="exchange")
        exchange = control_panel.build_hunpo_command(exchange_settings, "exchange")
        self.assertEqual(exchange[exchange.index("--mode") + 1], "exchange")
        self.assertEqual(exchange[exchange.index("--color") + 1], "purple")
        self.assertNotIn("--draw-batches", exchange)

    def test_hunpo_mode_specific_validation(self):
        with self.assertRaises(ValueError):
            control_panel.parse_hunpo_settings(
                {"hunpo": {"colors": [], "draw_batches": 2}}, mode="exchange")
        with self.assertRaises(ValueError):
            control_panel.parse_hunpo_settings(
                {"hunpo": {"colors": ["purple"], "draw_batches": 0}}, mode="recruit")
        saved = control_panel.parse_hunpo_settings(
            {"hunpo": {"colors": [], "draw_batches": 0}})
        self.assertEqual(saved["hunpo"]["draw_batches"], 0)

    def test_split_start_methods_spawn_correct_task_names(self):
        state = _plain_state()
        state.disclaimer_accepted = lambda: True
        captured = {}

        def fake_spawn(cmd, task, target_contribution=0, mode="live"):
            captured.update(cmd=cmd, task=task)

        state._spawn = fake_spawn
        recruit = control_panel.parse_hunpo_settings(
            {"hunpo": {"colors": ["purple"], "draw_batches": 2}}, mode="recruit")
        state.start_hunpo(recruit, "recruit")
        self.assertEqual(captured["task"], "hunpo_recruit")
        self.assertEqual(captured["cmd"][captured["cmd"].index("--mode") + 1], "recruit")
        state.start_month_card("", "super")
        self.assertEqual(captured["task"], "month_super")
        self.assertEqual(captured["cmd"][captured["cmd"].index("--mode") + 1], "super")

    def test_spawn_clears_old_log_only_after_success(self):
        state = _plain_state()
        state._append("OLD TRANSCRIPT")
        with patch.object(control_panel.subprocess, "Popen", return_value=_FakeProcess()):
            state._spawn(["dummy"], "daixing")
        state.reader.join(2)
        self.assertFalse(state.reader.is_alive())
        lines = list(state.lines)
        self.assertNotIn("OLD TRANSCRIPT", lines)
        self.assertTrue(any("new log line" in line for line in lines))

    def test_spawn_failure_keeps_old_log(self):
        state = _plain_state()
        state._append("OLD TRANSCRIPT")
        with patch.object(control_panel.subprocess, "Popen", side_effect=OSError("boom")):
            with self.assertRaises(OSError):
                state._spawn(["dummy"], "daixing")
        self.assertIn("OLD TRANSCRIPT", state.lines)
        self.assertEqual(state.status, "启动失败")

    def test_split_task_progress_lines_are_displayed(self):
        for task in ("hunpo_recruit", "month_super"):
            state = _plain_state()
            state.task = task
            state._handle_line("08:00:00 已确认当前页面")
            self.assertEqual(state.progress, "已确认当前页面")

    def test_ui_has_no_instance_rail_and_has_treasure_stop_button(self):
        html = control_panel.HTML
        self.assertNotIn('class="alas-rail"', html)
        self.assertNotIn("renderRailInstances", html)
        self.assertNotIn("<span>alas</span>", html)
        self.assertIn("left:0!important", html)
        self.assertIn(".main{margin-left:11.5rem!important}", html)
        settings_page = html.split('id="page-settings"', 1)[1].split("</section>", 1)[0]
        self.assertIn("停止", settings_page)
        self.assertIn('class="btn danger task-stop" onclick="stopBot()"', settings_page)

    def test_ui_is_manual_only_with_split_actions(self):
        html = control_panel.HTML
        self.assertIn("手动任务", html)
        self.assertIn("本工具不会自动导航", html)
        self.assertIn('id="page-recruit"', html)
        self.assertIn('id="page-month-super"', html)
        self.assertIn("startHunpoRecruit()", html)
        self.assertIn("startHunpoExchange()", html)
        self.assertIn("startMonthMaterial()", html)
        self.assertIn("startMonthSuper()", html)
        self.assertNotIn('id="schedulerModal"', html)
        self.assertNotIn("/api/scheduler", html)
        self.assertNotIn("startScheduler(", html)
        self.assertNotIn("startHunpo()", html)
        self.assertNotIn("startMonthCard(", html)
        self.assertNotIn('id="btnStart"', html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
