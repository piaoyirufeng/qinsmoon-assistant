# -*- coding: utf-8 -*-
"""Thin task adapters for the scheduler skeleton."""
from __future__ import print_function

from pathlib import Path

from bot.config import Config
from bot.navigation import GameNavigator, NavigationGraph
from bot.scheduler import TaskScheduler


def make_soul_road_task(config_path="config.yaml", dry_run=False, auto_navigate=True):
    def task(ctx):
        # Import lazily: automation.py list/probe must not start ADB.
        from soul_road import SoulRoadBot
        cfg = Config(config_path)
        if auto_navigate:
            nav = GameNavigator.from_config(cfg, logger=ctx.log)
            graph = NavigationGraph.from_config(cfg)
            graph.navigate(nav, "soul_road")
            ctx.log("已到达魂道页面")
        bot = SoulRoadBot(cfg)
        bot.run(dry_run=dry_run)
        return "soul_road done"

    return task


def register_soul_road(scheduler, config_path="config.yaml", priority=20,
                       cooldown_seconds=900, max_runs=0, enabled=True,
                       dry_run=False, auto_navigate=True):
    """Register the existing soul-road runner as one scheduled task."""
    if not isinstance(scheduler, TaskScheduler):
        raise TypeError("scheduler must be TaskScheduler")
    name = "soul_road"
    if name in scheduler.tasks:
        return scheduler.tasks[name]
    return scheduler.add(
        name,
        make_soul_road_task(config_path, dry_run=dry_run, auto_navigate=auto_navigate),
        priority=priority,
        cooldown_seconds=cooldown_seconds,
        max_runs=max_runs,
        enabled=enabled,
    )
