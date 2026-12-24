# -*- coding: utf-8 -*-
"""问鼎导航：主城 → 擂台 → 论剑 → 问鼎。"""
from __future__ import print_function

import sys
import time

from bot.config import Config
from bot.navigation import GameNavigator


class WendingNavigator(object):
    def __init__(self, cfg, device=None, logger=None):
        self.cfg = cfg
        self.log = logger or (lambda m: print("[wending-nav] " + m))
        self.nav = GameNavigator.from_config(cfg, device=device, logger=self.log)

    def _page(self):
        p = self.nav.current_page()
        return p.page if p else None

    def _tap(self, x, y, wait=1.3):
        self.nav.device.tap(x, y, 120)
        time.sleep(wait)
        return self._page()

    def _enter_arena_hub(self):
        """Main city -> 擂台/联赛 hub.

        The 擂台 label moves with the main-city scene and a single template
        center is not always clickable. Try several verified positions and
        stop as soon as the hub or the arena page is recognized.
        """
        candidates = [(1300, 1000), (1250, 1050), (1260, 1040), (1214, 1050), (1214, 985)]
        for x, y in candidates:
            self.log("尝试主城擂台入口 (%d,%d)" % (x, y))
            page = self._tap(x, y)
            if page in ("arena_hub", "arena_page", "arena_menu", "wending"):
                return page
            # A wrong building may be open; go back to the main city before
            # trying the next candidate.
            if page not in ("main_city", "main_interior", None):
                self.nav.ensure_main()
        return self._page()

    def ensure(self):
        for _ in range(5):
            page = self._page()
            if page == "wending":
                self.log("已在问鼎页面")
                return True
            if page is None:
                self.log("页面识别为空，等待稳定")
                time.sleep(1.2)
                page = self._page()
                if page is None:
                    continue
            if page in ("main_city", "main_interior"):
                page = self._enter_arena_hub()
            elif page == "arena_menu":
                # Old overlay layout: 论剑 button enters the arena page.
                hit = self.nav.tap_anchor("wending_lunjian")
                if not hit:
                    self.log("擂台菜单找不到论剑入口")
                    return False
                time.sleep(1.2)
                page = self._page()
            if page == "arena_hub":
                # League hub (联赛): bottom-left 论剑 opens the arena page.
                self.log("联赛页进入论剑")
                page = self._tap(225, 2460)
            if page == "arena_page":
                # Top tab 问鼎 (not the 论剑 title).
                self.log("论剑页进入问鼎")
                page = self._tap(1245, 180)
            if page == "wending":
                self.log("已进入问鼎页面")
                return True
        self.log("无法进入问鼎页面，当前：%s" % self._page())
        return False


def main():
    cfg = Config("config.yaml")
    nav = WendingNavigator(cfg)
    return 0 if nav.ensure() else 1


if __name__ == "__main__":
    sys.exit(main())
