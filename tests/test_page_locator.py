# -*- coding: utf-8 -*-
"""Offline tests for the read-only page locator used in manual mode."""
from __future__ import print_function

import inspect
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bot.manual import ManualPageError, require_page
from bot.page_locator import (AnchorLocator, AnchorSpec, PageLocator,
                              PageMatch, PageRecognizer, PageTemplate)


def make_template(h=40, w=50, value=255):
    tpl = np.zeros((h, w, 3), dtype=np.uint8)
    tpl[:, :] = (value, value // 2, 255 - value // 2)
    tpl[4:12, 6:42] = (0, 255, 0)
    return tpl


class PageLocatorTest(unittest.TestCase):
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

    def test_locator_taps_only_visible_current_screen_anchor(self):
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
            "missing": AnchorSpec("missing", template=PageTemplate("m", make_template(20, 20, 50), threshold=0.99)),
        })
        locator = PageLocator(dev, page, anchors, wait=0)
        self.assertIsNotNone(locator.tap_anchor("ok"))
        self.assertEqual(dev.taps, [(440, 275)])
        self.assertIsNone(locator.tap_anchor("missing"))
        self.assertEqual(dev.taps, [(440, 275)])

    def test_locator_has_no_navigation_methods(self):
        for name in ("ensure_main", "swipe_page", "scan_screens", "find_anchor",
                     "navigate", "locate_all_scroll"):
            self.assertFalse(hasattr(PageLocator, name), name)
        sig = inspect.signature(PageLocator.tap_anchor)
        self.assertEqual(list(sig.parameters), ["self", "name", "screen", "press_ms"])


class ManualPositionTest(unittest.TestCase):
    def _locator(self, page=None, anchor_found=False):
        class Device(object):
            def __init__(self):
                self.taps = []
            def tap(self, x, y, ms=0):
                self.taps.append((x, y))

        class Locator(object):
            def __init__(self):
                self.device = Device()
                self.taps = self.device.taps
                self.swipes = 0
            def screenshot(self):
                return np.zeros((8, 8, 3), dtype=np.uint8)
            def current_page(self, screen=None):
                if page is None:
                    return None
                return PageMatch(page, 0.95, 1, 1, 4, 4)
            def anchor(self, name, screen=None):
                if anchor_found and name == "expected_anchor":
                    return object()
                return None

        return Locator()

    def test_wrong_page_is_rejected_without_any_click(self):
        locator = self._locator(page="main_city")
        with self.assertRaises(ManualPageError) as ctx:
            require_page(locator, "daixing", "代行司", timeout=0)
        self.assertIn("请先手动进入", str(ctx.exception))
        self.assertIn("代行司", str(ctx.exception))
        self.assertEqual(locator.taps, [])
        self.assertEqual(locator.swipes, 0)

    def test_unknown_page_is_rejected_without_any_click(self):
        locator = self._locator(page=None)
        with self.assertRaises(ManualPageError):
            require_page(locator, "month_card", "材料月卡", timeout=0)
        self.assertEqual(locator.taps, [])

    def test_matching_page_is_accepted_without_click(self):
        locator = self._locator(page="daixing")
        screen = require_page(locator, "daixing", "代行司", timeout=0)
        self.assertIsNotNone(screen)
        self.assertEqual(locator.taps, [])

    def test_anchor_can_confirm_page_without_click(self):
        locator = self._locator(page=None, anchor_found=True)
        screen = require_page(locator, "recruit", "招募弟子",
                              anchors=("expected_anchor",), timeout=0)
        self.assertIsNotNone(screen)
        self.assertEqual(locator.taps, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
