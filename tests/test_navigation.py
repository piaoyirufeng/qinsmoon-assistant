# -*- coding: utf-8 -*-
from __future__ import print_function

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.navigation import (AnchorLocator, AnchorSpec, GameNavigator, NavigationGraph,
                            PageMatch, PageRecognizer, PageTemplate, RouteStep, ScrollSpec)
from bot.scheduler import TaskScheduler


def make_template(h=40, w=50, value=255):
    tpl = np.zeros((h, w, 3), dtype=np.uint8)
    tpl[:, :] = (value, value // 2, 255 - value // 2)
    tpl[4:12, 6:42] = (0, 255, 0)
    return tpl


class NavigationTest(unittest.TestCase):
    def setUp(self):
        self.screen = np.zeros((400, 600, 3), dtype=np.uint8)
        self.page_img = make_template(60, 90, 220)
        self.screen[120:180, 200:290] = self.page_img
        self.anchor_img = make_template(30, 40, 180)
        self.screen[260:290, 420:460] = self.anchor_img

    def test_page_recognizer(self):
        pages = {"home": [PageTemplate("home.png", self.page_img, threshold=0.8)]}
        rec = PageRecognizer(pages)
        hit = rec.recognize(self.screen)
        self.assertIsNotNone(hit)
        self.assertEqual(hit.page, "home")
        self.assertGreater(hit.score, 0.9)

    def test_anchor_and_relative_anchor(self):
        tpl = PageTemplate("anchor.png", self.anchor_img, threshold=0.8)
        anchors = AnchorLocator({
            "ok": AnchorSpec("ok", template=tpl, offset=(2, -3)),
            "next": AnchorSpec("next", base="ok", offset=(100, 50)),
        })
        hit = anchors.locate("ok", self.screen)
        self.assertIsNotNone(hit)
        self.assertEqual(hit.x, 440 + 2)
        self.assertEqual(hit.y, 275 - 3)
        child = anchors.locate("next", self.screen)
        self.assertEqual(child.x, hit.x + 100)
        self.assertEqual(child.y, hit.y + 50)

    def test_page_not_found(self):
        rec = PageRecognizer({"other": [PageTemplate("x", make_template(20, 20, 10), threshold=0.99)]})
        self.assertIsNone(rec.recognize(self.screen))

    def test_navigator_tap(self):
        class Device(object):
            def __init__(self, screen):
                self.screen = screen
                self.taps = []
            def screenshot(self):
                return self.screen
            def tap(self, x, y, ms=0):
                self.taps.append((x, y))

        dev = Device(self.screen)
        page = PageRecognizer({"home": [PageTemplate("home", self.page_img, threshold=0.8)]})
        anchors = AnchorLocator({
            "ok": AnchorSpec("ok", template=PageTemplate("a", self.anchor_img, threshold=0.8)),
        })
        nav = GameNavigator(dev, page, anchors, wait=0)
        hit = nav.tap_anchor("ok")
        self.assertIsNotNone(hit)
        self.assertEqual(dev.taps, [(440, 275)])


class ScrollTest(unittest.TestCase):
    def test_swipe_to_offscreen_anchor(self):
        empty = np.zeros((400, 600, 3), dtype=np.uint8)
        with_anchor = empty.copy()
        tpl = make_template(30, 40, 180)
        with_anchor[260:290, 420:460] = tpl

        class Device(object):
            def __init__(self):
                self.stage = 0
                self.swipes = []
                self.taps = []
            def screenshot(self):
                return with_anchor if self.stage else empty
            def swipe(self, x1, y1, x2, y2, duration_ms=0):
                self.swipes.append((x1, y1, x2, y2))
                self.stage = 1
            def tap(self, x, y, ms=0):
                self.taps.append((x, y))

        dev = Device()
        anchors = AnchorLocator({
            "ok": AnchorSpec("ok", template=PageTemplate("a", tpl, threshold=0.8)),
        })
        nav = GameNavigator(dev, None, anchors, wait=0, scrolls={
            "main": ScrollSpec("main", direction="right", region=(0, 0, 600, 400),
                               max_swipes=2, settle=0),
        })
        hit = nav.tap_anchor("ok", scroll="main")
        self.assertIsNotNone(hit)
        self.assertEqual(len(dev.swipes), 1)
        self.assertEqual(dev.taps, [(440, 275)])


class GraphTest(unittest.TestCase):
    def test_shortest_path(self):
        graph = NavigationGraph([
            RouteStep("main_city", "arena_entry", "arena"),
            RouteStep("arena", "hunt_entry", "hunt"),
            RouteStep("hunt", "soul_tab", "soul"),
        ])
        path = graph.path("main_city", "soul")
        self.assertEqual([s.anchor for s in path], ["arena_entry", "hunt_entry", "soul_tab"])
        self.assertIsNone(graph.path("soul", "main_city"))

    def test_navigate_sequence(self):
        class Nav(object):
            def __init__(self):
                self.page = "main_city"
                self.taps = []
            def current_page(self):
                return PageMatch(self.page, 1.0, 0, 0, 10, 10)
            def tap_anchor(self, name):
                self.taps.append(name)
                self.page = {"arena_entry": "arena", "hunt_entry": "hunt",
                             "soul_tab": "soul"}[name]
                return True
            def wait_page(self, name, timeout=12.0):
                return PageMatch(name, 1.0, 0, 0, 10, 10)

        graph = NavigationGraph([
            RouteStep("main_city", "arena_entry", "arena"),
            RouteStep("arena", "hunt_entry", "hunt"),
            RouteStep("hunt", "soul_tab", "soul"),
        ])
        nav = Nav()
        done = graph.navigate(nav, "soul")
        self.assertEqual(nav.taps, ["arena_entry", "hunt_entry", "soul_tab"])
        self.assertEqual(len(done), 3)


class SchedulerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="qsm_sched_"))
        self.state = self.tmp / "state.json"
        self.now = [1000.0]
        self.s = TaskScheduler(state_path=self.state, clock=lambda: self.now[0])

    def test_priority_and_cooldown(self):
        calls = []
        self.s.add("low", lambda ctx: calls.append("low") or "low", priority=1,
                   cooldown_seconds=0)
        self.s.add("high", lambda ctx: calls.append("high") or "high", priority=10,
                   cooldown_seconds=30)
        first = self.s.run_once()
        self.assertEqual(first["task"], "high")
        self.assertEqual(calls, ["high"])
        second = self.s.run_once()
        self.assertEqual(second["task"], "low")
        self.assertEqual(calls, ["high", "low"])

    def test_persistence_continues(self):
        self.s.add("daily", lambda ctx: "ok", cooldown_seconds=100, max_runs=1)
        self.s.run_once()
        reloaded = TaskScheduler(state_path=self.state, clock=lambda: self.now[0])
        reloaded.add("daily", lambda ctx: "again", cooldown_seconds=100, max_runs=1)
        self.assertEqual(reloaded.tasks["daily"].runs, 1)
        self.assertIsNone(reloaded.run_once())

    def test_failure_is_recorded_and_does_not_raise(self):
        def bad(ctx):
            raise RuntimeError("boom")
        self.s.add("bad", bad, cooldown_seconds=10)
        result = self.s.run_once()
        self.assertFalse(result["ok"])
        self.assertIn("boom", result["error"])
        self.assertIn("boom", self.s.tasks["bad"].last_error)
        self.assertIsNone(self.s.run_once())

    def test_dry_run_does_not_call(self):
        called = []
        self.s.add("x", lambda ctx: called.append(1))
        result = self.s.run_once(dry_run=True)
        self.assertTrue(result["dry_run"])
        self.assertEqual(called, [])


if __name__ == "__main__":
    unittest.main()
