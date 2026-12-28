# -*- coding: utf-8 -*-
"""Offline regression tests for panel settings and task lifecycle."""
from __future__ import print_function

import io
import json
import sys
import tempfile
import threading
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import control_panel
import scheduler_runner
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
                "scheduler_members": {"treasure": True},
                "disclaimer_accepted": True,
            }), encoding="utf-8")
            with patch.object(control_panel, "SETTINGS_PATH", path):
                state = _plain_state()
                state.save_settings({"max_exchanges": 5, "combos": {"item_x": True}})
            data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["soul"], {"max_challenges": 30})
        self.assertEqual(data["wending"], {"max_challenges": 7})
        self.assertEqual(data["scheduler_members"], {"treasure": True})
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

    def test_effective_commands_use_panel_values_and_serial_for_all_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gui_settings.json"
            path.write_text(json.dumps({
                "serial": "16416",
                "soul": {
                    "max_power": 3.5, "max_challenges": 30, "free_refreshes": 5,
                },
                "wending": {
                    "max_challenges": 7, "max_buys": 3,
                    "buy_attempts": False, "claim_rewards": True,
                },
                "daixing": {"stamina_extra": 120, "source": "chicken"},
                "hunpo": {"colors": ["purple"], "draw_batches": 2},
                "mode": "dry",
                "target_contribution": 5000,
                "combos": {"item_purple_内力丹": False},
                "color_groups": ["green"],
                "color_groups_silver": [],
            }), encoding="utf-8")
            with patch.object(control_panel, "SETTINGS_PATH", path):
                commands = control_panel.build_effective_task_commands()
        expected_serial = "127.0.0.1:16416"
        for name in ("treasure", "soul_road", "wending", "daixing", "month_card", "hunpo"):
            self.assertIn(name, commands)
            cmd = commands[name]
            self.assertEqual(cmd[cmd.index("--serial") + 1], expected_serial, name)
        treasure = commands["treasure"]
        self.assertIn("--live", treasure)
        self.assertNotIn("--dry-run", treasure)
        self.assertEqual(treasure[treasure.index("--target-contribution") + 1], "5000")
        self.assertEqual(treasure[treasure.index("--color-groups") + 1], "green")
        self.assertTrue(treasure[treasure.index("--combos") + 1])
        soul = commands["soul_road"]
        self.assertEqual(soul[soul.index("--max-power") + 1], "3.5")
        wending = commands["wending"]
        self.assertEqual(wending[wending.index("--max-challenges") + 1], "7")
        self.assertIn("--no-buy", wending)
        daixing = commands["daixing"]
        self.assertEqual(daixing[daixing.index("--stamina") + 1], "120")
        self.assertEqual(daixing[daixing.index("--source") + 1], "chicken")
        hunpo = commands["hunpo"]
        self.assertEqual(hunpo[hunpo.index("--draw-batches") + 1], "2")
        self.assertEqual(hunpo[hunpo.index("--color") + 1], "purple")

    def test_save_scheduler_members_persists_loop_interval(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings_path = Path(tmp) / "gui_settings.json"
            config_path = Path(tmp) / "config.yaml"
            settings_path.write_text(json.dumps({"soul": {"max_challenges": 30}}), encoding="utf-8")
            config_path.write_text(
                "automation:\n  tasks:\n  - name: treasure\n    enabled: false\n",
                encoding="utf-8",
            )
            with patch.object(control_panel, "SETTINGS_PATH", settings_path), \
                    patch.object(control_panel, "CONFIG_PATH", config_path):
                state = _plain_state()
                state.defaults = {"scheduler_members": {}}
                state.save_scheduler_members({
                    "tasks": {"treasure": True}, "loop": True, "interval": 45,
                })
            data = json.loads(settings_path.read_text(encoding="utf-8"))
            cfg = control_panel.load_yaml(config_path)
        self.assertEqual(data["soul"], {"max_challenges": 30})
        self.assertEqual(data["scheduler_members"], {"treasure": True})
        self.assertTrue(data["scheduler_loop"])
        self.assertEqual(data["scheduler_interval"], 45.0)
        self.assertTrue(cfg["automation"]["tasks"][0]["enabled"])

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

    def test_scheduler_waiting_clears_finished_subtask(self):
        state = _plain_state()
        state.task = "scheduler"
        state.current_subtask = "soul_road"
        state.progress = "soul_road"
        state._handle_line("[scheduler] 本轮完成，等待下一轮（30 秒）")
        self.assertIsNone(state.current_subtask)
        self.assertEqual(state.progress, "本轮完成，等待下一轮")

    def test_scheduler_applies_panel_commands_for_default_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = [
                SimpleNamespace(name="treasure", command=["old"]),
                SimpleNamespace(name="unknown", command=["keep"]),
            ]
            with patch.object(scheduler_runner, "ROOT", root), \
                    patch.object(control_panel, "build_effective_task_commands",
                                 return_value={"treasure": ["panel-command"]}):
                applied = scheduler_runner.apply_panel_commands(
                    modules, root, root / "config.yaml")
        self.assertTrue(applied)
        self.assertEqual(modules[0].command, ["panel-command"])
        self.assertEqual(modules[1].command, ["keep"])

    def test_scheduler_skips_panel_commands_for_custom_config_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = [SimpleNamespace(name="treasure", command=["old"])]
            with patch.object(scheduler_runner, "ROOT", root), \
                    patch.object(control_panel, "build_effective_task_commands") as builder:
                applied = scheduler_runner.apply_panel_commands(
                    modules, root, root / "custom.yaml")
        self.assertFalse(applied)
        self.assertEqual(modules[0].command, ["old"])
        builder.assert_not_called()

    def test_scheduler_rejects_malformed_task_map(self):
        modules = [SimpleNamespace(name="treasure", enabled=True)]
        with self.assertRaises(ValueError):
            scheduler_runner.apply_task_overrides(modules, "{bad json")
        self.assertTrue(modules[0].enabled)

    def test_scheduler_applies_valid_task_map(self):
        modules = [
            SimpleNamespace(name="treasure", enabled=True),
            SimpleNamespace(name="soul_road", enabled=True),
        ]
        matched = scheduler_runner.apply_task_overrides(
            modules, '{"treasure": false, "soul_road": true, "unknown": true}')
        self.assertEqual(matched, 2)
        self.assertFalse(modules[0].enabled)
        self.assertTrue(modules[1].enabled)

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
