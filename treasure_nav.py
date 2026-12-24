# -*- coding: utf-8 -*-
"""禁地兑换导航：主城 → 活动 → 禁地寻宝 / 季节集市。"""
from __future__ import print_function

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2

from bot.config import Config
from bot.device import AdbDevice
from bot.navigation import GameNavigator
from bot.ocr import ocr_words, ocr_words_enhanced
from bot.vision import imread_unicode, imwrite_unicode


def season_label(month):
    if 3 <= month <= 5:
        return "春季集市"
    if 6 <= month <= 8:
        return "夏季集市"
    if 9 <= month <= 11:
        return "秋季集市"
    return "冬季集市"


def target_label(now=None):
    now = now or datetime.now()
    if now.weekday() <= 2:  # Monday-Wednesday
        return season_label(now.month)
    return "禁地寻宝"


class TreasureNavigator(object):
    def __init__(self, cfg, device=None, logger=None):
        self.cfg = cfg
        self.log = logger or (lambda m: print("[nav] " + m))
        self.nav = GameNavigator.from_config(cfg, device=device, logger=self.log)
        guard_path = cfg.resolve(cfg.get("screen.page_guard", "assets/templates/page_guard.png"))
        self.treasure_guard = imread_unicode(guard_path) if guard_path.exists() else None

    def _looks_treasure(self, screen):
        if self.treasure_guard is None:
            return False
        result = cv2.matchTemplate(screen, self.treasure_guard, cv2.TM_CCOEFF_NORMED)
        return float(result.max()) >= 0.78

    def _page(self):
        p = self.nav.current_page()
        return p.page if p else None

    def ensure_activity(self):
        if self._page() == "activity":
            return
        if self._page() is None:
            # Unknown page: still let open_tab() try the activity tab strip.
            return
        if self._page() not in ("main_city", "main_interior"):
            self.log("当前不在主城/室内，先回主城：%s" % self._page())
            if not self.nav.ensure_main():
                raise RuntimeError("无法回到主城")
            if self._page() not in ("main_city", "main_interior"):
                raise RuntimeError("当前不在主城/室内，无法打开活动：%s" % self._page())
        hit = self.nav.tap_anchor("month_activity")
        if not hit:
            self.log("活动锚点未命中，使用固定入口")
            self.nav.device.tap(1200, 450, 120)
        # Activity tabs scroll horizontally, so the fixed page template may
        # not match after the user/previous run scrolled to another tab.
        # Verify by the tab strip itself in open_tab() instead.
        time.sleep(1.2)

    def _tab_x(self, screen, label):
        path = Path(self.cfg.root) / "logs" / "treasure_tab.png"
        imwrite_unicode(str(path), screen)
        words = ocr_words_enhanced(str(path)) or ocr_words(str(path))
        chars = [w for w in words
                 if 280 <= int(w.get("y", 0)) <= 380
                 and str(w.get("text")) in list(label)]
        # OCR often drops one stylized character (e.g. 集 in 冬季集市).
        # The first two characters are enough to identify the tab uniquely.
        key = label[:2]
        for first in [w for w in chars if w["text"] == key[0]]:
            near = [w for w in chars
                    if first["x"] <= w["x"] <= first["x"] + 260]
            if all(any(w["text"] == ch for w in near) for ch in key):
                xs = [w["x"] for w in near]
                return (min(xs) + max(xs)) // 2
        return None

    def open_tab(self, label):
        self.ensure_activity()
        # Seasonal tabs have stylized labels that OCR sometimes misses.
        # Use the winter-market icon template when available.
        if label == "冬季集市":
            hit = self.nav.anchor("winter_market_tab")
            if hit:
                # The winter-market tab and the 禁地寻宝 event share the same
                # page shell; once the tab is visible the page is already
                # the target. Clicking the center can hit the label and do
                # nothing, so do not require a page switch.
                self.log("已找到冬季商市页面（模板）")
                return self.nav.screenshot()
        # The requested tab may already be visible (e.g. already on the
        # winter-market page). Check before resetting the strip.
        x = self._tab_x(self.nav.screenshot(), label)
        if x is not None:
            self.log("点击当前活动标签: %s (%d,190)" % (label, x))
            self.nav.device.tap_plain(x, 190)
            time.sleep(1.5)
            return self.nav.screenshot()
        # Reset the horizontal tab strip, then find the requested label.
        for _ in range(20):
            self.nav.device.swipe(200, 170, 1300, 170, 300)
            time.sleep(0.12)
        for attempt in range(18):
            if label == "冬季集市":
                hit = self.nav.anchor("winter_market_tab")
                if hit:
                    self.log("已找到冬季商市页面（模板）")
                    return self.nav.screenshot()
            x = self._tab_x(self.nav.screenshot(), label)
            if x is not None:
                self.log("点击活动标签: %s (%d,190)" % (label, x))
                self.nav.device.tap_plain(x, 190)
                time.sleep(1.5)
                return self.nav.screenshot()
            self.nav.device.swipe(1300, 170, 1000, 170, 300)
            time.sleep(0.25)
        raise RuntimeError("活动标签中找不到: %s" % label)

    def open(self, now=None):
        label = target_label(now)
        self.log("日期分支: %s" % label)
        screen = self.nav.screenshot()
        if label == "禁地寻宝" and (self._page() == "treasure" or self._looks_treasure(screen)):
            self.log("已经在禁地寻宝页面")
            return label, screen
        try:
            screen = self.open_tab(label)
        except Exception:
            try:
                from bot.recognition import Recognition
                Recognition(self.cfg, logger=self.log).save_failure(
                    "treasure_nav", self.nav.screenshot(), {"target": label})
            except Exception:
                pass
            raise
        if label == "禁地寻宝":
            page = self.nav.current_page(screen)
            self.log("禁地寻宝页面识别: %s" % (page.page if page else "未知"))
        return label, screen


def main():
    parser = argparse.ArgumentParser(description="禁地兑换导航")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--tab", default=None, help="手动指定活动标签，便于测试季节集市")
    args = parser.parse_args()
    cfg = Config(args.config)
    try:
        nav = TreasureNavigator(cfg)
        label, screen = nav.open() if not args.tab else (args.tab, nav.open_tab(args.tab))
        print("导航完成: %s" % label)
        return 0
    except Exception as exc:
        print("[错误] %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
