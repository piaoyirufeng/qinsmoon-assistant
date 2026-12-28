# -*- coding: utf-8 -*-
"""Local web control panel for the treasure bot.

Run:
    python control_panel.py
or double-click 启动控制台.bat

Only binds to 127.0.0.1. No extra packages are required.
"""
from __future__ import print_function

import argparse
import json
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class SafeThreadingHTTPServer(ThreadingHTTPServer):
    """HTTPServer without socket.getfqdn().

    Python 3.7's http.server calls getfqdn() while binding.  On Windows with
    a non-ASCII computer name this raises UnicodeDecodeError before the
    control panel can start.  The bind itself does not need a FQDN.
    """

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = str(host) if host else "127.0.0.1"
        self.server_port = int(port)
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml

import updater
from bot.adb_serial import normalize_serial
from bot.config import Config
from panel_html import HTML

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.yaml"
SETTINGS_PATH = ROOT / "gui_settings.json"
BACKUP_DIR = ROOT / "backups"
URL_PATH = ROOT / "logs" / "panel_url.txt"
DEFAULT_PORT = 8767
PANEL_VERSION = "1.6.1"


def load_yaml(path):
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def cfg_get(cfg, dotted, default=None):
    node = cfg
    for key in dotted.split("."):
        if not isinstance(node, dict) or key not in node:
            return default
        node = node[key]
    return node


def load_json(path):
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def default_settings():
    cfg = load_yaml(CONFIG_PATH)
    saved = load_json(SETTINGS_PATH)
    b = cfg.get("behavior", {}) or {}
    d = cfg.get("device", {}) or {}
    enabled_cfg = cfg_get(cfg, "screen.enabled", {}) or {}
    targets = list(cfg_get(cfg, "screen.targets", {}).keys())
    if not targets:
        targets = ["银币", "天灯", "培养丹"]
    saved_enabled = saved.get("enabled", {}) or {}
    soul_cfg = cfg.get("soul_road", {}) or {}
    soul_saved = saved.get("soul", {}) or {}
    wd_cfg = cfg.get("wending", {}) or {}
    wd_saved = saved.get("wending", {}) or {}
    dx_cfg = cfg.get("daixing", {}) or {}
    dx_saved = saved.get("daixing", {}) or {}
    hp_cfg = cfg.get("hunpo", {}) or {}
    hp_saved = saved.get("hunpo", {}) or {}
    settings = {
        "soul": {
            "max_power": soul_saved.get("max_power", soul_cfg.get("max_power", 0)),
            "max_challenges": soul_saved.get("max_challenges", soul_cfg.get("max_challenges", 0)),
            "free_refreshes": soul_saved.get("free_refreshes", soul_cfg.get("free_refreshes", 5)),
        },
        "wending": {
            "max_challenges": wd_saved.get("max_challenges", wd_cfg.get("max_challenges", 10)),
            "buy_attempts": wd_saved.get("buy_attempts", wd_cfg.get("buy_attempts", True)),
            "max_buys": wd_saved.get("max_buys", wd_cfg.get("max_buys", 10)),
            "claim_rewards": wd_saved.get("claim_rewards", wd_cfg.get("claim_rewards", True)),
        },
        "daixing": {
            "stamina_extra": dx_saved.get("stamina_extra", dx_cfg.get("stamina_extra", 480)),
            "source": dx_saved.get("source", dx_cfg.get("stamina_source", "yuanbao")),
        },
        "hunpo": {
            "colors": hp_saved.get("colors", hp_cfg.get("colors", ["orange", "purple", "blue"])),
            "draw_batches": hp_saved.get("draw_batches", hp_cfg.get("draw_batches", 0)),
        },
        "color_groups": saved.get("color_groups", cfg_get(cfg, "screen.color_groups", ["green", "blue", "purple"])),
        "color_groups_silver": saved.get("color_groups_silver", cfg_get(cfg, "screen.color_groups_silver", ["green", "blue", "purple"])),
        "max_exchanges": saved.get("max_exchanges", b.get("max_exchanges", 0)),
        "max_refreshes": saved.get("max_refreshes", b.get("max_refreshes", 2000)),
        "max_runtime_minutes": saved.get("max_runtime_minutes", b.get("max_runtime_minutes", 180)),
        "target_contribution": saved.get("target_contribution", b.get("target_contribution", 0)),
        "contribution_check_interval": saved.get("contribution_check_interval", b.get("contribution_check_interval", 10)),
        "contribution_near_target": saved.get("contribution_near_target", b.get("contribution_near_target", 500)),
        "max_exchange_failures": saved.get("max_exchange_failures", b.get("max_exchange_failures", 3)),
        "fast_mode": bool(saved.get("fast_mode", b.get("fast_mode", False))),
        "click_ms": saved.get("click_ms", b.get("click_ms", 80)),
        "serial": normalize_serial(saved.get("serial", d.get("serial", "127.0.0.1:16416"))),
        "mode": saved.get("mode", "live"),
        "disclaimer_accepted": bool(saved.get("disclaimer_accepted", False)),
        "enabled": {},
        "combinations": [],
        "scheduler_members": {},
        "scheduler_tasks": [],
        "scheduler_loop": bool(saved.get("scheduler_loop", False)),
        "scheduler_interval": max(5, int(saved.get("scheduler_interval", 30) or 30)),
    }
    saved_members = saved.get("scheduler_members", {}) or {}
    for name in ("treasure", "soul_road", "wending", "daixing", "month_card", "hunpo"):
        settings["scheduler_members"][name] = bool(saved_members.get(name, True))
    task_labels = {
        "treasure": "禁地兑换",
        "soul_road": "魂道挑战",
        "wending": "问鼎挑战",
        "daixing": "代行司",
        "month_card": "每日月卡",
        "hunpo": "魂魄兑换",
    }
    for item in (cfg.get("automation", {}) or {}).get("tasks", []) or []:
        name = str(item.get("name", ""))
        if name not in task_labels:
            continue
        settings["scheduler_tasks"].append({
            "name": name,
            "label": task_labels[name],
            "priority": int(item.get("priority", 0) or 0),
            "cooldown": int(item.get("cooldown_seconds", 0) or 0),
            "enabled": bool(item.get("enabled", True)),
        })
    settings["scheduler_tasks"].sort(key=lambda t: -t["priority"])
    for name in targets:
        settings["enabled"][name] = bool(saved_enabled.get(name, enabled_cfg.get(name, True)))

    combos_cfg = cfg_get(cfg, "screen.combinations", {}) or {}
    saved_combos = saved.get("combos", {}) or {}
    first_combo_use = "combos" not in saved
    if isinstance(combos_cfg, dict) and combos_cfg:
        for key, item in combos_cfg.items():
            if not isinstance(item, dict):
                continue
            settings["combinations"].append({
                "key": key,
                "top": item.get("top", ""),
                "bottom": item.get("bottom", "元宝"),
                "label": item.get("label") or ("%s → %s" % (item.get("top", ""), item.get("bottom", ""))),
                "category": item.get("category") or "其他道具",
                "subgroup": item.get("subgroup") or "",
                "count": int(item.get("count", 0) or 0),
                "enabled": (False if first_combo_use else bool(saved_combos.get(key, item.get("enabled", True)))) and bool(
                    saved_enabled.get(item.get("top", ""), enabled_cfg.get(item.get("top", ""), True))
                ),
            })
    else:
        for name in targets:
            bottom = "*" if (cfg_get(cfg, "screen.any_bottom", {}) or {}).get(name) else "元宝"
            settings["combinations"].append({
                "key": name,
                "top": name,
                "bottom": bottom,
                "label": "%s → %s" % (name, "任意" if bottom == "*" else bottom),
                "enabled": False if first_combo_use else bool(saved_enabled.get(name, enabled_cfg.get(name, True))),
            })
    # build_command() consumes a key->bool map.  The UI uses the richer
    # ``combinations`` list, so derive the explicit map here; otherwise a
    # scheduled treasure run omitted --combos and fell back to config.yaml.
    settings["combos"] = {
        str(item.get("key")): bool(item.get("enabled", False))
        for item in settings["combinations"] if item.get("key")
    }
    return settings, targets


def to_int(payload, key, label, minimum=0):
    try:
        value = int(str(payload.get(key, "")).strip())
    except (TypeError, ValueError):
        raise ValueError("%s 必须是整数" % label)
    if value < minimum:
        raise ValueError("%s 不能小于 %d" % (label, minimum))
    return value


def parse_settings(payload, targets):
    if not isinstance(payload, dict):
        raise ValueError("参数格式错误")
    mode = str(payload.get("mode", "live"))
    if mode not in ("live", "dry"):
        raise ValueError("mode 必须是 live 或 dry")
    enabled = payload.get("enabled", {}) or {}
    combos = payload.get("combos", {}) or {}
    if isinstance(combos, dict) and combos:
        active = [key for key, value in combos.items() if bool(value)]
    else:
        active = [name for name in targets if bool(enabled.get(name, True))]
    color_groups = payload.get("color_groups", ["green", "blue", "purple"])
    if not isinstance(color_groups, list):
        color_groups = ["green", "blue", "purple"]
    color_groups = [g for g in color_groups if g in ("green", "blue", "purple")]
    color_groups_silver = payload.get("color_groups_silver", ["green", "blue", "purple"])
    if not isinstance(color_groups_silver, list):
        color_groups_silver = ["green", "blue", "purple"]
    color_groups_silver = [g for g in color_groups_silver if g in ("green", "blue", "purple")]
    if not active and not color_groups and not color_groups_silver:
        raise ValueError("至少启用一个兑换组合")
    settings = {
        "color_groups": color_groups,
        "color_groups_silver": color_groups_silver,
        "max_exchanges": to_int(payload, "max_exchanges", "兑换次数", 0),
        "max_refreshes": to_int(payload, "max_refreshes", "刷新次数", 0),
        "max_runtime_minutes": to_int(payload, "max_runtime_minutes", "最长运行分钟", 0),
        "target_contribution": to_int(payload, "target_contribution", "目标贡献值", 0),
        "contribution_check_interval": max(1, to_int(payload, "contribution_check_interval", "贡献检查间隔", 1)),
        "contribution_near_target": max(0, to_int(payload, "contribution_near_target", "接近目标阈值", 0)),
        "max_exchange_failures": to_int(payload, "max_exchange_failures", "连续异常停止", 0),
        "fast_mode": bool(payload.get("fast_mode", False)),
        "click_ms": to_int(payload, "click_ms", "点击按压(ms)", 40),
        "serial": normalize_serial(payload.get("serial", "")),
        "mode": mode,
        "enabled": {name: bool(enabled.get(name, True)) for name in targets},
        "combos": {str(key): bool(value) for key, value in combos.items()} if isinstance(combos, dict) and combos else {},
    }
    return settings


def build_command(settings, targets):
    cmd = [sys.executable, str(ROOT / "run.py")]
    cmd.append("--live" if settings["mode"] == "live" else "--dry-run")
    cmd += [
        "--max-exchanges", str(settings["max_exchanges"]),
        "--max-refreshes", str(settings["max_refreshes"]),
        "--max-runtime-minutes", str(settings["max_runtime_minutes"]),
        "--target-contribution", str(settings["target_contribution"]),
        "--contribution-check-interval", str(settings["contribution_check_interval"]),
        "--contribution-near-target", str(settings["contribution_near_target"]),
        "--max-exchange-failures", str(settings["max_exchange_failures"]),
        "--click-ms", str(settings["click_ms"]),
    ]
    if settings.get("fast_mode"):
        cmd.append("--fast-mode")
    groups = settings.get("color_groups") or []
    cmd += ["--color-groups", ",".join(groups)]
    silver_groups = settings.get("color_groups_silver") or []
    cmd += ["--color-silver-groups", ",".join(silver_groups)]
    combo_map = settings.get("combos") or {}
    active_combos = [key for key, on in combo_map.items() if on]
    if combo_map:
        # An explicit (possibly empty) map is authoritative.  Omitting
        # --combos when every named combo is unchecked made run.py fall back
        # to config.yaml and silently re-enable those combos.
        cmd += ["--combos", ",".join(active_combos)]
    elif not groups:
        cmd += ["--enable", ",".join([name for name in targets if settings["enabled"].get(name)])]
    if settings["serial"]:
        cmd += ["--serial", settings["serial"]]
    return cmd


def parse_soul_settings(payload):
    if not isinstance(payload, dict):
        raise ValueError("参数格式错误")
    soul = payload.get("soul", payload) or {}
    try:
        max_power = float(soul.get("max_power", 0) or 0)
        max_challenges = int(soul.get("max_challenges", 0) or 0)
        free_refreshes = int(soul.get("free_refreshes", 5) or 0)
    except (TypeError, ValueError):
        raise ValueError("魂道参数必须是数字")
    if max_power < 0:
        raise ValueError("最高战力不能小于 0")
    if max_challenges < 0:
        raise ValueError("目标挑战次数不能小于 0")
    if free_refreshes < 0:
        raise ValueError("免费刷新次数不能小于 0")
    return {
        "soul": {
            "max_power": max_power,
            "max_challenges": max_challenges,
            "free_refreshes": free_refreshes,
            "serial": normalize_serial(soul.get("serial", payload.get("serial", ""))),
        }
    }


def build_soul_command(settings):
    soul = settings["soul"]
    cmd = [
        sys.executable,
        str(ROOT / "soul_road.py"),
        "--max-power", str(soul["max_power"]),
        "--max-challenges", str(soul["max_challenges"]),
        "--free-refreshes", str(soul["free_refreshes"]),
    ]
    serial = normalize_serial(soul.get("serial") or settings.get("serial"))
    if serial:
        cmd += ["--serial", serial]
    return cmd


def parse_wending_settings(payload):
    if not isinstance(payload, dict):
        raise ValueError("参数格式错误")
    wd = payload.get("wending", payload) or {}
    try:
        max_challenges = int(wd.get("max_challenges", 10) or 0)
        max_buys = int(wd.get("max_buys", 10) or 0)
    except (TypeError, ValueError):
        raise ValueError("问鼎参数必须是数字")
    if max_challenges < 0 or max_buys < 0:
        raise ValueError("问鼎次数不能小于 0")
    return {
        "wending": {
            "max_challenges": max_challenges,
            "buy_attempts": bool(wd.get("buy_attempts", True)),
            "max_buys": max_buys,
            "claim_rewards": bool(wd.get("claim_rewards", True)),
            "serial": normalize_serial(wd.get("serial", payload.get("serial", ""))),
        }
    }


def build_wending_command(settings):
    wd = settings["wending"]
    cmd = [
        sys.executable,
        str(ROOT / "wending.py"),
        "--max-challenges", str(wd["max_challenges"]),
        "--max-buys", str(wd["max_buys"]),
    ]
    if not wd.get("buy_attempts", True):
        cmd.append("--no-buy")
    if not wd.get("claim_rewards", True):
        cmd.append("--no-claim")
    serial = normalize_serial(wd.get("serial") or settings.get("serial"))
    if serial:
        cmd += ["--serial", serial]
    return cmd


def parse_daixing_settings(payload):
    if not isinstance(payload, dict):
        raise ValueError("参数格式错误")
    data = payload.get("daixing", payload) or {}
    try:
        stamina = int(data.get("stamina_extra", 480) or 0)
    except (TypeError, ValueError):
        raise ValueError("补充体力必须是数字")
    if stamina < 0:
        raise ValueError("补充体力不能小于 0")
    source = str(data.get("source", "yuanbao"))
    if source not in ("yuanbao", "chicken"):
        raise ValueError("体力来源只能是 chicken 或 yuanbao")
    serial = normalize_serial(data.get("serial", payload.get("serial", "")))
    return {"daixing": {"stamina_extra": stamina, "source": source, "serial": serial}}


def build_daixing_command(settings):
    data = settings["daixing"]
    cmd = [
        sys.executable,
        str(ROOT / "daixing.py"),
        "--stamina", str(data["stamina_extra"]),
        "--source", data["source"],
    ]
    serial = normalize_serial(data.get("serial") or settings.get("serial"))
    if serial:
        cmd += ["--serial", serial]
    return cmd


def build_month_card_command(settings=None):
    cmd = [sys.executable, str(ROOT / "month_card.py")]
    serial = normalize_serial((settings or {}).get("serial") or (settings or {}).get("month_card", {}).get("serial"))
    if serial:
        cmd += ["--serial", serial]
    return cmd


def parse_hunpo_settings(payload):
    data = payload.get("hunpo", payload) if isinstance(payload, dict) else {}
    allowed = ("orange", "purple", "blue")
    colors = []
    for color in data.get("colors", []) or []:
        color = str(color).strip().lower()
        if color in allowed and color not in colors:
            colors.append(color)
    if not colors:
        raise ValueError("请至少勾选一种魂魄颜色")
    try:
        draw_batches = int(data.get("draw_batches", 0) or 0)
    except (TypeError, ValueError):
        raise ValueError("十连抽数必须是数字")
    if draw_batches < 0:
        raise ValueError("十连抽数不能小于 0")
    serial = normalize_serial(data.get("serial", payload.get("serial", "")))
    return {"hunpo": {"colors": colors, "draw_batches": draw_batches, "serial": serial}}


def parse_scheduler_settings(payload):
    data = payload if isinstance(payload, dict) else {}
    tasks = {}
    for item in data.get("tasks", []) or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        if name:
            tasks[name] = bool(item.get("enabled", False))
    if not any(tasks.values()):
        raise ValueError("统一调度至少选择一个模块")
    try:
        interval = float(data.get("interval", 30) or 30)
    except (TypeError, ValueError):
        raise ValueError("调度间隔必须是数字")
    return {
        "tasks": tasks,
        "loop": bool(data.get("loop", False)),
        "interval": max(5.0, interval),
    }


def build_scheduler_command(settings=None):
    cmd = [sys.executable, str(ROOT / "scheduler_runner.py")]
    if settings:
        import json as _json
        cmd += ["--tasks", _json.dumps(settings["tasks"], ensure_ascii=False)]
        if settings.get("loop"):
            cmd.append("--loop")
            cmd += ["--interval", str(settings.get("interval", 30))]
    return cmd


def build_hunpo_command(settings):
    data = settings["hunpo"]
    cmd = [sys.executable, str(ROOT / "hunpo.py"),
           "--draw-batches", str(data.get("draw_batches", 0))]
    for color in data["colors"]:
        cmd += ["--color", color]
    serial = normalize_serial(data.get("serial") or settings.get("serial"))
    if serial:
        cmd += ["--serial", serial]
    return cmd


def build_effective_task_commands():
    """Build the same commands for scheduler runs and manual starts.

    This is the single bridge from the saved panel settings to every task
    runner.  Without it the scheduler used config.yaml defaults while manual
    buttons used gui_settings.json, so the same module behaved differently
    depending on how it was launched.
    """
    settings, targets = default_settings()
    # A scheduled run is a live run.  The treasure page's "试运行" mode is a
    # manual probe and must not silently make one module dry while the other
    # scheduled modules click the game.
    treasure_settings = dict(settings)
    treasure_settings["mode"] = "live"
    return {
        "treasure": build_command(treasure_settings, targets),
        "soul_road": build_soul_command(parse_soul_settings(settings)),
        "wending": build_wending_command(parse_wending_settings(settings)),
        "daixing": build_daixing_command(parse_daixing_settings(settings)),
        "month_card": build_month_card_command(settings),
        "hunpo": build_hunpo_command(parse_hunpo_settings(settings)),
    }


class BotState(object):
    def __init__(self):
        self.lock = threading.RLock()
        self.targets = []
        self.defaults = {}
        self.combinations = []
        self.any_bottom = {}
        self.process = None
        self.reader = None
        self.running = False
        self.status = "空闲"
        self.progress = "等待开始"
        self.lines = deque(maxlen=5000)
        self.dropped = 0
        self.command = []
        self.started_at = None
        self.finished_at = None
        self.exchanges = 0
        self.refreshes = 0
        self.contribution = None
        self.target_contribution = 0
        self.current_combo = "—"
        self.mode = "live"
        self.task = None
        self.current_subtask = None
        self.challenges = 0
        self.disabled_combos = []
        self.wending_buys = 0
        self.reload_defaults()

    def reload_defaults(self):
        settings, targets = default_settings()
        cfg = load_yaml(CONFIG_PATH)
        with self.lock:
            self.defaults = settings
            self.targets = targets
            self.combinations = settings.get("combinations", [])
            self.any_bottom = dict(cfg_get(cfg, "screen.any_bottom", {}) or {})

    def _append(self, text):
        with self.lock:
            if len(self.lines) >= self.lines.maxlen:
                self.dropped += 1
            self.lines.append(text)

    def _handle_line(self, line):
        self._append(line)
        with self.lock:
            if "[scheduler] 执行" in line:
                self.current_subtask = line.split("[scheduler] 执行", 1)[1].strip()
                self.progress = self.current_subtask
            if "[scheduler] 本轮完成，等待下一轮" in line:
                self.current_subtask = None
                self.progress = "本轮完成，等待下一轮"
            if "兑换进度:" in line:
                text = line.split("兑换进度:", 1)[1].strip()
                self.progress = text
                if "已完成" in text:
                    digits = "".join(ch for ch in text.split("已完成", 1)[1] if ch.isdigit())
                    if digits:
                        self.exchanges = int(digits)
                elif "/" in text:
                    digits = "".join(ch for ch in text.split("/", 1)[0] if ch.isdigit())
                    if digits:
                        self.exchanges = int(digits)
            elif "已刷新" in line:
                text = line.split("已刷新", 1)[1].strip()
                self.progress = text
                digits = "".join(ch for ch in text.split("/", 1)[0] if ch.isdigit())
                if digits:
                    self.refreshes = int(digits)
            elif "刷新一次" in line:
                self.progress = "刷新中…"
            elif "发现组合:" in line:
                self.progress = "发现组合，准备兑换…"
                self.current_combo = line.split("发现组合:", 1)[1].strip()
            elif "当前贡献值:" in line:
                text = line.split("当前贡献值:", 1)[1].strip()
                parts = text.split("目标", 1)
                digits = "".join(ch for ch in parts[0].split("/", 1)[0] if ch.isdigit())
                if digits:
                    self.contribution = int(digits)
                if len(parts) > 1:
                    target_digits = "".join(ch for ch in parts[1] if ch.isdigit())
                    if target_digits:
                        self.target_contribution = int(target_digits)
            elif "连续" in line and "异常" in line:
                self.progress = "兑换异常"
            elif "挑战进度:" in line:
                text = line.split("挑战进度:", 1)[1].strip()
                self.progress = text
                digits = "".join(ch for ch in text if ch.isdigit())
                if digits:
                    self.challenges = int(digits)
            elif "选择目标" in line:
                self.progress = line.strip()
            elif "购买次数点击完成" in line:
                import re
                m = re.search(r"第\s*(\d+)\s*次", line)
                if m:
                    self.wending_buys = int(m.group(1))
                self.progress = line.strip()
            elif "关闭组合[" in line:
                try:
                    key = line.split("关闭组合[", 1)[1].split("]", 1)[0].strip()
                    if key and key not in self.disabled_combos:
                        self.disabled_combos.append(key)
                except Exception:
                    pass
                self.progress = line.strip()
            elif "结束：" in line:
                self.progress = line.split("结束：", 1)[1].strip()
                numbers = []
                current = ""
                for ch in self.progress:
                    if ch.isdigit():
                        current += ch
                    elif current:
                        numbers.append(int(current))
                        current = ""
                if current:
                    numbers.append(int(current))
                if len(numbers) >= 2:
                    self.refreshes = numbers[0]
                    self.exchanges = numbers[1]
            elif self.task in ("daixing", "hunpo", "month_card"):
                # These three runners have no dedicated progress grammar.
                # Without a fallback the panel stayed on "启动中…" for the
                # whole run even though useful status lines were arriving.
                text = line.strip()
                parts = text.split(" ", 1)
                if (len(parts) == 2 and len(parts[0]) == 8
                        and parts[0][2] == ":" and parts[0][5] == ":"):
                    text = parts[1]
                if text:
                    self.progress = text[:120]

    def _spawn(self, cmd, task, target_contribution=0, mode="live"):
        with self.lock:
            if self.running:
                raise RuntimeError("已有任务在运行，请先停止")
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUNBUFFERED"] = "1"
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
            try:
                self.process = subprocess.Popen(
                    cmd,
                    cwd=str(ROOT),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    env=env,
                    creationflags=creationflags,
                )
            except Exception as exc:
                self.status = "启动失败"
                self._append("启动失败: %s" % exc)
                raise
            # Clear the old transcript only after the child process exists.
            # The UI used to clear before calling the API, so clicking Start
            # while another task was running erased the live log and then
            # failed with "已有任务在运行".
            self.lines.clear()
            self.dropped = 0
            self._append("")
            self._append("=" * 70)
            self._append("启动: " + " ".join(cmd))
            self.command = cmd
            self.running = True
            self.status = "运行中"
            self.progress = "启动中…"
            self.started_at = time.time()
            self.finished_at = None
            self.exchanges = 0
            self.refreshes = 0
            self.challenges = 0
            self.disabled_combos = []
            self.wending_buys = 0
            self.contribution = None
            self.target_contribution = int(target_contribution)
            self.current_combo = "—"
            self.mode = mode
            self.task = task
            self.current_subtask = None
            self.reader = threading.Thread(target=self._reader)
            self.reader.daemon = True
            self.reader.start()

    def start(self, settings):
        if not self.disclaimer_accepted():
            raise RuntimeError("请先阅读并勾选同意免责声明")
        self._spawn(
            build_command(settings, self.targets),
            "treasure",
            int(settings.get("target_contribution", 0)),
            settings.get("mode", "live"),
        )

    def start_soul(self, settings):
        if not self.disclaimer_accepted():
            raise RuntimeError("请先阅读并勾选同意免责声明")
        self._spawn(
            build_soul_command(settings),
            "soul",
            0,
            "live",
        )

    def start_wending(self, settings):
        if not self.disclaimer_accepted():
            raise RuntimeError("请先阅读并勾选同意免责声明")
        self._spawn(
            build_wending_command(settings),
            "wending",
            0,
            "live",
        )

    def start_daixing(self, settings):
        if not self.disclaimer_accepted():
            raise RuntimeError("请先阅读并勾选同意免责声明")
        self._spawn(
            build_daixing_command(settings),
            "daixing",
            0,
            "live",
        )

    def start_month_card(self, serial=""):
        if not self.disclaimer_accepted():
            raise RuntimeError("请先阅读并勾选同意免责声明")
        if serial:
            self.save_serial(serial)
        self._spawn(
            build_month_card_command({"serial": serial}),
            "month_card",
            0,
            "live",
        )

    def start_scheduler(self, settings=None):
        if not self.disclaimer_accepted():
            raise RuntimeError("请先阅读并勾选同意免责声明")
        self.save_scheduler_members(settings)
        self._spawn(build_scheduler_command(settings), "scheduler", 0, "live")

    def save_scheduler_members(self, settings):
        members = dict((settings or {}).get("tasks", {}))
        data = load_json(SETTINGS_PATH) or {}
        data["scheduler_members"] = members
        data["scheduler_loop"] = bool((settings or {}).get("loop", False))
        data["scheduler_interval"] = max(5.0, float((settings or {}).get("interval", 30) or 30))
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        # Persist membership into automation.tasks so a fresh scheduler
        # process sees the same queue without relying on this panel session.
        cfg = load_yaml(CONFIG_PATH)
        tasks = cfg.setdefault("automation", {}).setdefault("tasks", [])
        for item in tasks:
            name = str(item.get("name", ""))
            if name in members:
                item["enabled"] = bool(members[name])
        with CONFIG_PATH.open("w", encoding="utf-8") as f:
            yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
        with self.lock:
            self.defaults["scheduler_members"] = members

    def device_self_test(self):
        from bot.device import AdbDevice
        from bot.navigation import PageRecognizer
        cfg = load_yaml(CONFIG_PATH)
        serial = str(cfg.get("device", {}).get("serial") or "127.0.0.1:16416")
        device = AdbDevice(cfg.get("device", {}).get("adb", "auto"), serial, connect=True)
        screen = device.screenshot()
        page = PageRecognizer.from_config(Config(CONFIG_PATH)).recognize(screen)
        return {
            "serial": serial,
            "resolution": list(screen.shape[:2][::-1]),
            "page": page.page if page else None,
            "score": round(float(page.score), 3) if page else 0,
        }

    def scheduler_status(self):
        state = {}
        try:
            state = json.loads((ROOT / "logs" / "scheduler_state.json").read_text(encoding="utf-8")).get("tasks", {})
        except Exception:
            pass
        cfg = load_yaml(CONFIG_PATH)
        now = time.time()
        rows = []
        for item in (cfg.get("automation", {}) or {}).get("tasks", []) or []:
            name = str(item.get("name", ""))
            last = float(state.get(name, {}).get("last_run", 0) or 0)
            cooldown = int(item.get("cooldown_seconds", 0) or 0)
            remaining = max(0, int(last + cooldown - now)) if last else 0
            rows.append({"name": name, "remaining": remaining, "last_run": last})
        return rows

    def create_backup(self):
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        folder = BACKUP_DIR / ("backup_" + stamp)
        suffix = 1
        while folder.exists():
            suffix += 1
            folder = BACKUP_DIR / ("backup_%s_%d" % (stamp, suffix))
        folder.mkdir(parents=True, exist_ok=False)
        count = 0
        for src in (CONFIG_PATH, SETTINGS_PATH):
            if src.exists():
                shutil.copy2(str(src), str(folder / src.name))
                count += 1
        return {"name": folder.name, "files": count}

    def list_backups(self):
        if not BACKUP_DIR.exists():
            return []
        rows = []
        for folder in sorted(BACKUP_DIR.glob("backup_*"), reverse=True):
            if folder.is_dir():
                rows.append({
                    "name": folder.name,
                    "files": len([p for p in folder.iterdir() if p.is_file()]),
                })
        return rows

    def restore_backup(self, name):
        name = str(name or "")
        if not name.startswith("backup_") or "/" in name or "\\" in name:
            raise ValueError("无效的备份名称")
        folder = BACKUP_DIR / name
        if not folder.is_dir():
            raise ValueError("备份不存在")
        # Keep a safety copy of the current state before overwriting.
        self.create_backup()
        restored = []
        for src_name in ("config.yaml", "gui_settings.json"):
            src = folder / src_name
            if src.exists():
                dst = ROOT / src_name
                shutil.copy2(str(src), str(dst))
                restored.append(src_name)
        self.reload_defaults()
        return {"name": name, "restored": restored}

    def start_hunpo(self, settings):
        if not self.disclaimer_accepted():
            raise RuntimeError("请先阅读并勾选同意免责声明")
        self._spawn(
            build_hunpo_command(settings),
            "hunpo",
            0,
            "live",
        )

    def _reader(self):
        proc = self.process
        try:
            if proc and proc.stdout:
                for line in iter(proc.stdout.readline, ""):
                    self._handle_line(line.rstrip("\n"))
        finally:
            code = proc.wait() if proc else -1
            with self.lock:
                self.running = False
                self.process = None
                self.finished_at = time.time()
                if code == 0:
                    self.status = "已完成"
                    self.progress = "已停止"
                else:
                    self.status = "异常退出 (%s)" % code
                    self.progress = "请查看日志"
                self._append("")
                self._append("进程结束，退出码: %s" % code)

    def stop(self, wait=False):
        with self.lock:
            proc = self.process
            if not proc or proc.poll() is not None:
                return
            self.status = "正在停止…"
        try:
            proc.terminate()
        except Exception:
            pass

        if wait:
            try:
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            return

        def force_kill():
            time.sleep(2.5)
            if proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass

        t = threading.Thread(target=force_kill)
        t.daemon = True
        t.start()

    def clear_log(self):
        with self.lock:
            self.lines.clear()
            self.dropped = 0

    def snapshot(self, offset):
        with self.lock:
            total = self.dropped + len(self.lines)
            if offset < self.dropped or offset > total:
                offset = self.dropped
            start = max(0, offset - self.dropped)
            lines = list(self.lines)[start:]
            elapsed = 0
            if self.started_at:
                end = self.finished_at or time.time()
                elapsed = max(0, int(end - self.started_at))
            return {
                "panel_version": PANEL_VERSION,
                "running": self.running,
                "status": self.status,
                "progress": self.progress,
                "lines": lines,
                "total": total,
                "dropped": self.dropped,
                "task": self.task,
                "current_subtask": self.current_subtask,
                "exchanges": self.exchanges,
                "refreshes": self.refreshes,
                "challenges": self.challenges,
                "disabled_combos": list(self.disabled_combos),
                "wending_buys": self.wending_buys,
                "elapsed": elapsed,
                "contribution": self.contribution,
                "target_contribution": self.target_contribution,
                "combo": self.current_combo,
                "mode": self.mode,
            }

    def save_settings(self, settings):
        existing = load_json(SETTINGS_PATH) or {}
        # Keep unrelated sections (soul/wending/daixing/scheduler members)
        # intact.  Replacing the whole file here silently discarded them
        # every time the treasure page saved or started a task.
        data = dict(existing)
        data.update(settings)
        data["disclaimer_accepted"] = bool(
            existing.get("disclaimer_accepted", settings.get("disclaimer_accepted", False))
        )
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_soul_settings(self, settings):
        data = load_json(SETTINGS_PATH) or {}
        data["soul"] = settings["soul"]
        serial = normalize_serial(settings["soul"].get("serial") or "")
        if serial:
            data["serial"] = serial
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_wending_settings(self, settings):
        data = load_json(SETTINGS_PATH) or {}
        data["wending"] = settings["wending"]
        serial = normalize_serial(settings["wending"].get("serial") or "")
        if serial:
            data["serial"] = serial
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_daixing_settings(self, settings):
        data = load_json(SETTINGS_PATH) or {}
        data["daixing"] = settings["daixing"]
        serial = normalize_serial(settings["daixing"].get("serial") or "")
        if serial:
            data["serial"] = serial
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_hunpo_settings(self, settings):
        data = load_json(SETTINGS_PATH) or {}
        data["hunpo"] = settings["hunpo"]
        serial = normalize_serial(settings["hunpo"].get("serial") or "")
        if serial:
            data["serial"] = serial
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_serial(self, serial):
        serial = normalize_serial(serial)
        if not serial:
            return
        data = load_json(SETTINGS_PATH) or {}
        data["serial"] = serial
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def accept_disclaimer(self):
        data = load_json(SETTINGS_PATH) or {}
        data["disclaimer_accepted"] = True
        with SETTINGS_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        with self.lock:
            self.defaults["disclaimer_accepted"] = True

    def disclaimer_accepted(self):
        data = load_json(SETTINGS_PATH) or {}
        return bool(data.get("disclaimer_accepted", False))




class Handler(BaseHTTPRequestHandler):
    state = None

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, content_type="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8", "replace")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        try:
            # A log line can contain a lone surrogate from a third-party
            # process; ensure_ascii keeps the JSON valid in that case.
            body = json.dumps(obj, ensure_ascii=True)
        except Exception as exc:
            body = json.dumps({"ok": False, "error": "serialize: %s" % exc},
                              ensure_ascii=True)
        self._send(code, body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            self._send(200, HTML, "text/html; charset=utf-8")
        elif parsed.path == "/api/config":
            self.relay_config()
        elif parsed.path == "/api/adb/scan":
            try:
                from bot.adb_detect import scan_adb
                self._json(scan_adb())
            except Exception as exc:
                self._json({"ok": False, "error": "ADB 识别失败：%s" % exc}, 400)
        elif parsed.path == "/api/update/local/available":
            local = ROOT / "update.zip"
            self._json({"ok": local.exists(), "path": str(local)})
        elif parsed.path == "/api/failures/list":
            index = ROOT / "logs" / "failures" / "index.json"
            try:
                data = json.loads(index.read_text(encoding="utf-8")) if index.exists() else []
            except Exception:
                data = []
            self._json({"ok": True, "items": data[:50]})
        elif parsed.path == "/api/failure/file":
            qs = parse_qs(parsed.query)
            name = os.path.basename(str((qs.get("name") or [""])[0]))
            path = ROOT / "logs" / "failures" / name
            if name.endswith(".png") and path.exists():
                self._send(200, path.read_bytes(), "image/png")
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")
        elif parsed.path == "/api/update/check":
            try:
                info = updater.check_update()
                info["ok"] = True
                info["latest"] = info.get("version")
                repo = str(updater.read_update_config().get("github_repo") or "").strip()
                info["release_url"] = ("https://github.com/%s/releases/tag/v%s" %
                                       (repo, info.get("version"))) if repo and info.get("version") else ""
                self._json(info)
            except Exception as exc:
                self._json({"ok": False, "error": str(exc)}, 400)
        elif parsed.path == "/api/backup/list":
            self._json({"backups": self.state.list_backups()})
        elif parsed.path == "/api/scheduler/status":
            self._json({"tasks": self.state.scheduler_status()})
        elif parsed.path == "/api/device/test":
            try:
                self._json({"ok": True, "device": self.state.device_self_test()})
            except Exception as exc:
                self._json({"ok": False, "error": "设备自检失败：%s" % exc}, 400)
        elif parsed.path == "/api/state":
            qs = parse_qs(parsed.query)
            try:
                offset = int(qs.get("offset", ["0"])[0])
            except ValueError:
                offset = 0
            self._json(self.state.snapshot(offset))
        elif parsed.path.startswith("/gui/icon/"):
            name = os.path.basename(parsed.path[len("/gui/icon/"):])
            path = ROOT / "assets" / "gui" / "icon" / name
            if name.endswith(".svg") and path.exists():
                self._send(200, path.read_bytes(), "image/svg+xml")
            else:
                self._send(404, b"", "image/svg+xml")
        elif parsed.path == "/icon.png":
            path = ROOT / "assets" / "console_icon.png"
            try:
                self._send(200, path.read_bytes(), "image/png")
            except OSError:
                self._send(404, b"", "image/png")
        elif parsed.path == "/favicon.ico":
            path = ROOT / "assets" / "favicon.ico"
            try:
                self._send(200, path.read_bytes(), "image/x-icon")
            except OSError:
                self._send(404, b"", "image/x-icon")
        else:
            self._json({"ok": False, "error": "not found"}, 404)

    def relay_config(self):
        self.state.reload_defaults()
        self._json({
            "targets": self.state.targets,
            "settings": self.state.defaults,
            "combinations": self.state.combinations,
            "any_bottom": self.state.any_bottom,
            "disclaimer_accepted": bool(self.state.defaults.get("disclaimer_accepted", False)),
        })

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/disclaimer/accept":
                payload = self._read_json()
                if not bool(payload.get("accepted", False)):
                    raise ValueError("请先勾选同意免责声明")
                self.state.accept_disclaimer()
                self._json({"ok": True})
            elif parsed.path == "/api/start":
                if not self.state.disclaimer_accepted():
                    raise RuntimeError("请先阅读并勾选同意免责声明")
                payload = self._read_json()
                settings = parse_settings(payload, self.state.targets)
                self.state.save_settings(settings)
                self.state.start(settings)
                self._json({"ok": True})
            elif parsed.path == "/api/save":
                payload = self._read_json()
                settings = parse_settings(payload, self.state.targets)
                self.state.save_settings(settings)
                self._json({"ok": True})
            elif parsed.path == "/api/soul/start":
                if not self.state.disclaimer_accepted():
                    raise RuntimeError("请先阅读并勾选同意免责声明")
                payload = self._read_json()
                settings = parse_soul_settings(payload)
                self.state.save_soul_settings(settings)
                self.state.start_soul(settings)
                self._json({"ok": True})
            elif parsed.path == "/api/backup/create":
                self._json({"ok": True, "backup": self.state.create_backup()})
            elif parsed.path == "/api/backup/restore":
                payload = self._read_json()
                self._json({"ok": True, "backup": self.state.restore_backup(payload.get("name"))})
            elif parsed.path == "/api/scheduler/members":
                payload = self._read_json()
                settings = parse_scheduler_settings(payload)
                self.state.save_scheduler_members(settings)
                self._json({"ok": True})
            elif parsed.path == "/api/scheduler/start":
                if not self.state.disclaimer_accepted():
                    raise RuntimeError("请先阅读并勾选同意免责声明")
                payload = self._read_json()
                settings = parse_scheduler_settings(payload)
                self.state.start_scheduler(settings)
                self._json({"ok": True})
            elif parsed.path == "/api/soul/save":
                payload = self._read_json()
                self.state.save_soul_settings(parse_soul_settings(payload))
                self._json({"ok": True})
            elif parsed.path == "/api/wending/save":
                payload = self._read_json()
                self.state.save_wending_settings(parse_wending_settings(payload))
                self._json({"ok": True})
            elif parsed.path == "/api/daixing/save":
                payload = self._read_json()
                self.state.save_daixing_settings(parse_daixing_settings(payload))
                self._json({"ok": True})
            elif parsed.path == "/api/hunpo/save":
                payload = self._read_json()
                self.state.save_hunpo_settings(parse_hunpo_settings(payload))
                self._json({"ok": True})
            elif parsed.path == "/api/serial/save":
                payload = self._read_json()
                self.state.save_serial(payload.get("serial", ""))
                self._json({"ok": True})
            elif parsed.path == "/api/hunpo/start":
                if not self.state.disclaimer_accepted():
                    raise RuntimeError("请先阅读并勾选同意免责声明")
                payload = self._read_json()
                settings = parse_hunpo_settings(payload)
                self.state.save_hunpo_settings(settings)
                self.state.start_hunpo(settings)
                self._json({"ok": True})
            elif parsed.path == "/api/month/start":
                if not self.state.disclaimer_accepted():
                    raise RuntimeError("请先阅读并勾选同意免责声明")
                payload = self._read_json()
                serial = normalize_serial(payload.get("serial", ""))
                if not serial:
                    serial = normalize_serial((load_json(SETTINGS_PATH) or {}).get("serial", ""))
                self.state.start_month_card(serial)
                self._json({"ok": True})
            elif parsed.path == "/api/daixing/start":
                if not self.state.disclaimer_accepted():
                    raise RuntimeError("请先阅读并勾选同意免责声明")
                payload = self._read_json()
                settings = parse_daixing_settings(payload)
                self.state.save_daixing_settings(settings)
                self.state.start_daixing(settings)
                self._json({"ok": True})
            elif parsed.path == "/api/wending/start":
                if not self.state.disclaimer_accepted():
                    raise RuntimeError("请先阅读并勾选同意免责声明")
                payload = self._read_json()
                settings = parse_wending_settings(payload)
                self.state.save_wending_settings(settings)
                self.state.start_wending(settings)
                self._json({"ok": True})
            elif parsed.path == "/api/update/local":
                if self.state.running:
                    raise RuntimeError("请先停止当前任务再更新")
                local = ROOT / "update.zip"
                if not local.exists():
                    raise RuntimeError("程序目录没有 update.zip")
                updater.apply_zip(local)
                self._json({"ok": True, "version": updater.read_version()})
            elif parsed.path == "/api/update/apply":
                if self.state.running:
                    raise RuntimeError("请先停止当前任务再更新")
                payload = self._read_json()
                url = str(payload.get("url", "")).strip()
                if not url.lower().startswith(("http://", "https://")):
                    raise ValueError("更新地址无效")
                version = updater.apply_remote({
                    "url": url,
                    "sha256": str(payload.get("sha256", "") or ""),
                })
                self._json({"ok": True, "version": version})
            elif parsed.path == "/api/stop":
                self.state.stop()
                self._json({"ok": True})
            elif parsed.path == "/api/clear":
                self.state.clear_log()
                self._json({"ok": True})
            elif parsed.path == "/api/open_logs":
                path = ROOT / "logs"
                path.mkdir(parents=True, exist_ok=True)
                if os.name == "nt":
                    os.startfile(str(path))
                self._json({"ok": True})
            elif parsed.path == "/api/open_failures":
                path = ROOT / "logs" / "failures"
                path.mkdir(parents=True, exist_ok=True)
                if os.name == "nt":
                    os.startfile(str(path))
                self._json({"ok": True})
            elif parsed.path == "/api/shutdown":
                self._json({"ok": True})
                threading.Thread(target=self.server.shutdown).start()
            else:
                self._json({"ok": False, "error": "not found"}, 404)
        except Exception as exc:
            self._json({"ok": False, "error": str(exc)}, 400)


def self_test():
    state = BotState()
    settings = state.defaults
    cmd = build_command(settings, state.targets)
    print("control panel self-test OK")
    print("targets:", state.targets)
    print("settings:", json.dumps(settings, ensure_ascii=False))
    print("command:", " ".join(cmd))
    print("soul command:", " ".join(build_soul_command(parse_soul_settings(settings))))


def write_panel_url(url):
    try:
        URL_PATH.parent.mkdir(parents=True, exist_ok=True)
        URL_PATH.write_text(url + "\n", encoding="utf-8")
    except OSError:
        pass


def open_panel_browser(url):
    try:
        if webbrowser.open(url):
            return True
    except Exception:
        pass
    try:
        if os.name == "nt":
            os.startfile(url)
            return True
    except Exception:
        pass
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0

    try:
        from bot.config_migrate import migrate_config
        report = migrate_config(ROOT)
        if report:
            print("配置已迁移: schema %(from_schema)s -> %(to_schema)s，组合 %(combinations)s 项" % report)
            print("旧配置备份: %(backup)s" % report)
    except Exception as exc:
        print("配置迁移失败（继续使用原配置）: %s" % exc)

    state = BotState()
    Handler.state = state
    server = None
    port = args.port
    for candidate in range(args.port, args.port + 20):
        try:
            server = SafeThreadingHTTPServer((args.host, candidate), Handler)
            port = candidate
            break
        except OSError:
            if candidate == args.port:
                existing = "http://%s:%d" % (args.host, candidate)
                try:
                    with urllib.request.urlopen(existing + "/api/state?offset=0", timeout=1.5) as resp:
                        if resp.status == 200:
                            payload = json.loads(resp.read().decode("utf-8"))
                            if payload.get("panel_version") == PANEL_VERSION:
                                print("控制台已经在运行: %s" % existing)
                                write_panel_url(existing)
                                if not args.no_browser:
                                    open_panel_browser(existing)
                                return 0
                except Exception:
                    pass
            continue
    if server is None:
        print("无法监听控制台端口 %s~%s" % (args.port, args.port + 19))
        return 1

    url = "http://%s:%d" % (args.host, port)
    print("控制台: %s" % url)
    print("按 Ctrl+C 停止控制台（会同时停止脚本）")
    write_panel_url(url)
    if not args.no_browser:
        threading.Timer(0.6, lambda: open_panel_browser(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        state.stop(wait=True)
        server.server_close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        try:
            URL_PATH.parent.mkdir(parents=True, exist_ok=True)
            (URL_PATH.parent / "startup_error.log").write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        raise
