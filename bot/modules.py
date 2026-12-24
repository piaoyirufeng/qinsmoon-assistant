# -*- coding: utf-8 -*-
"""Module adapters shared by the scheduler and manual launchers."""
from __future__ import print_function

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from bot.config import Config
from bot.navigation import GameNavigator, NavigationGraph


@dataclass
class ModuleSpec(object):
    name: str
    label: str
    page: str
    priority: int
    cooldown: int
    command: list
    enabled: bool = True
    retries: int = 0


def _python():
    return sys.executable


def build_modules(cfg, root):
    root = Path(root)
    modules = {
        "treasure": ModuleSpec(
            "treasure", "禁地兑换", "treasure", 10, 600,
            [_python(), str(root / "run.py"), "--live"],
        ),
        "soul_road": ModuleSpec(
            "soul_road", "魂道挑战", "soul_road", 20, 900,
            [_python(), str(root / "soul_road.py")],
        ),
        "daixing": ModuleSpec(
            "daixing", "代行司", "daixing", 15, 1800,
            [_python(), str(root / "daixing.py"),
             "--stamina", str(cfg.get("daixing.stamina_extra", 480)),
             "--source", str(cfg.get("daixing.stamina_source", "yuanbao"))],
        ),
        "month_card": ModuleSpec(
            "month_card", "每日月卡", "month_card", 16, 3600,
            [_python(), str(root / "month_card.py")],
        ),
        "hunpo": ModuleSpec(
            "hunpo", "魂魄兑换", "hunpo_exchange", 17, 3600,
            [_python(), str(root / "hunpo.py"),
             "--draw-batches", str(cfg.get("hunpo.draw_batches", 0) or 0)],
        ),
        "wending": ModuleSpec(
            "wending", "问鼎挑战", "wending", 18, 1800,
            [_python(), str(root / "wending.py")],
        ),
    }
    for color in (cfg.get("hunpo.colors", ["orange", "purple", "blue"]) or []):
        modules["hunpo"].command += ["--color", str(color)]
    return modules


def configured_modules(cfg, root):
    """Apply enabled/priority/cooldown from automation.tasks."""
    modules = build_modules(cfg, root)
    rows = cfg.get("automation.tasks", []) or []
    if not rows:
        return list(modules.values())
    result = []
    for row in rows:
        name = str(row.get("name", ""))
        module = modules.get(name)
        if module is None:
            continue
        module.enabled = bool(row.get("enabled", True))
        module.priority = int(row.get("priority", module.priority))
        module.cooldown = int(row.get("cooldown_seconds", module.cooldown))
        module.retries = max(0, int(row.get("max_retries", module.retries) or 0))
        result.append(module)
    return result


def ensure_position(cfg, module, nav, logger=print, device=None):
    """Return True when the module page is ready, else try its navigation."""
    page = nav.current_page()
    current = page.page if page else None
    if current == module.page:
        logger("[module] %s 已在目标页面" % module.label)
        return True
    try:
        if module.name == "soul_road":
            NavigationGraph.from_config(cfg).navigate(nav, "soul_road")
            return True
        if module.name == "treasure":
            from treasure_nav import TreasureNavigator
            TreasureNavigator(cfg, device=device, logger=logger).open()
            return True
        # daixing/month/hunpo scripts perform their own ensure() from main.
        # Tell the scheduler to return home first instead of pretending that
        # the module page is ready.
        return False
    except Exception as exc:
        logger("[module] %s 导航失败: %s" % (module.label, exc))
        return False


def run_module(module, root, dry_run=False):
    if dry_run:
        print("[module] %s: %s" % (module.label, " ".join(module.command)))
        return 0
    return subprocess.call(module.command, cwd=str(root))
