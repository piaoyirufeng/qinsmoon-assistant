# -*- coding: utf-8 -*-
"""魂魄兑换：招募弟子十连攒灵元，兑换橙色魂魄，用完并刷新。"""
from __future__ import print_function

import argparse
import sys
import time
from pathlib import Path

import cv2

from bot.config import Config
from bot.adb_serial import normalize_serial
from bot.navigation import GameNavigator
from bot.ocr import ocr_words
from bot.recognition import Recognition
from bot.popups import PopupDetector
from bot.treasure import build_logger
from bot.vision import imwrite_unicode


class HunpoBot(object):
    def __init__(self, cfg, logger=None, device=None):
        self.cfg = cfg
        if logger is None:
            log, logfile = build_logger(Path(cfg.root) / "logs")
            logger = log.info
            logger("魂魄兑换日志: %s" % logfile)
        self.log = logger
        self.nav = GameNavigator.from_config(cfg, device=device, logger=self.log)
        self.rec = Recognition(cfg, logger=self.log)
        self.popups = PopupDetector(cfg, self.rec, self.nav.anchors, self.log)
        raw_colors = cfg.get("hunpo.colors", ["orange", "purple", "blue"]) or []
        if isinstance(raw_colors, str):
            raw_colors = [c.strip() for c in raw_colors.split(",")]
        self.colors = [str(c).strip().lower() for c in raw_colors
                       if str(c).strip().lower() in ("orange", "purple", "blue")]
        if not self.colors:
            self.colors = ["orange", "purple", "blue"]
        # Kept for the legacy --draw-batches path; normal color mode never
        # performs a mandatory draw.
        self.draw_batches = max(1, int(cfg.get("hunpo.draw_batches", 1) or 1))

    def _page(self):
        p = self.nav.current_page()
        return p.page if p else None

    def ensure_recruit(self):
        if self._page() == "recruit":
            return
        # The fixed page template can miss while the recruit page is still
        # fully visible; the ten-draw button is the reliable anchor.
        if self.nav.anchor("hunpo_recruit_ten"):
            self.log("通过十连按钮确认已在招募页")
            return
        # If the previous run left us on the exchange page, use the in-game
        # 招募弟子 button instead of forcing a trip through the main city.
        if self._page() == "hunpo_exchange":
            hit = self.nav.anchor("hunpo_to_recruit")
            if hit:
                self.log("从兑换页返回招募弟子")
                self.nav.device.tap(hit.x, hit.y, 100)
                if self.nav.wait_page("recruit", timeout=6):
                    return
        for attempt in range(2):
            if self._page() not in ("main_city", "main_interior"):
                self.log("当前不在主城/招募页，先回主城（%s）" % self._page())
                if not self.nav.ensure_main():
                    raise RuntimeError("无法回到主城")
            # The recruit icon lives at the fixed top-right position on the
            # main city. Try the current screen first; a full horizontal
            # scan is slow and can miss scene-specific templates.
            hit = self.nav.anchor("hunpo_recruit_entry") or self.nav.anchor("hunpo_recruit_entry_alt")
            if hit:
                self.nav.device.tap(hit.x, hit.y, 120)
            else:
                self.nav.device.tap(1200, 810, 120)
            if self.nav.wait_page("recruit", timeout=6):
                return
            # Last resort: scan the main-city carousel.
            hit = self.nav.find_anchor("hunpo_recruit_entry", scroll="main_city")
            if not hit:
                hit = self.nav.find_anchor("hunpo_recruit_entry_alt", scroll="main_city")
            if hit:
                self.nav.device.tap(hit.x, hit.y, 120)
            if self.nav.wait_page("recruit", timeout=6):
                return
            self.log("招募弟子入口未打开，重试 %d/2" % (attempt + 1))
            time.sleep(1.0)
        raise RuntimeError("没有进入招募弟子页面")

    def draw_ten(self, batches=None):
        hit = self.nav.anchor("hunpo_recruit_ten")
        if not hit:
            raise RuntimeError("找不到十次万众瞩目")
        batches = self.draw_batches if batches is None else max(1, int(batches))
        for _ in range(batches):
            self.nav.device.tap(hit.x, hit.y, 120)
            self.log("点击十次万众瞩目 (%d,%d)" % (hit.x, hit.y))
            time.sleep(3.0)
            # Dismiss the recruit result popup(s) until the ten-draw button
            # is visible again.
            for _ in range(8):
                if self.nav.anchor("hunpo_recruit_ten"):
                    break
                self.nav.device.tap(715, 1690, 120)
                time.sleep(0.8)
        self.log("招募完成")

    def enter_exchange(self):
        if self._page() == "hunpo_exchange":
            return
        hit = self.nav.anchor("hunpo_enter_exchange")
        if hit:
            self.nav.device.tap(hit.x, hit.y, 100)
        else:
            self.nav.device.tap(240, 1240, 100)
        time.sleep(1.2)
        if not self.nav.wait_page("hunpo_exchange", timeout=6):
            raise RuntimeError("没有进入魂魄兑换页面")

    def _no_spirit(self, screen=None):
        """Detect the game's own 灵元不足 prompt via the popup state machine."""
        screen = screen if screen is not None else self.nav.screenshot()
        state = self.popups.detect(screen)
        return bool(state and state.kind == "no_spirit")

    def _close_no_spirit_popup(self):
        confirm = self.nav.anchor("hunpo_confirm")
        if confirm:
            self.nav.device.tap(confirm.x, confirm.y, 100)
        time.sleep(0.8)

    def _confirm_reward(self):
        """Wait for the reward popup via OCR consensus + anchor fallback."""
        screens = []
        for _ in range(10):
            hit = self.nav.anchor("hunpo_confirm")
            if hit:
                self.nav.device.tap(hit.x, hit.y, 100)
                return True
            screen = self.nav.screenshot()
            screens.append(screen)
            state = self.popups.detect(screen)
            if not state and len(screens) >= 2:
                # Animated reward banners are often readable only in one
                # frame; require two-frame consensus before the blind fallback.
                kind, _ = self.rec.popup_kind_multi(screens[-2:], min_votes=2)
                if kind == "reward":
                    self.nav.device.tap(720, 1745, 100)
                    return True
            if state and state.kind == "reward":
                if self.popups.confirm(self.nav, state):
                    return True
                # OCR identified the dialog but no anchor template matched.
                self.nav.device.tap(720, 1745, 100)
                return True
            time.sleep(0.25)
        self.log("兑换后没有出现奖励确认弹窗，不盲点页面")
        return False

    def _quality_rows(self, screen):
        return [(y, color) for y, color, _scores in self.rec.quality_rows(screen)]

    def _draw_again(self):
        self.log("灵元不足以继续刷新，返回招募弟子十连补充")
        hit = self.nav.anchor("hunpo_to_recruit")
        if hit:
            self.nav.device.tap(hit.x, hit.y, 100)
            time.sleep(1.2)
        if not self.nav.wait_page("recruit", timeout=6):
            if not self.nav.anchor("hunpo_recruit_ten"):
                return False
        self.draw_ten()
        self.enter_exchange()
        return True

    def exchange_loop(self):
        color_names = {"orange": "橙色", "purple": "紫色", "blue": "蓝色"}
        self.log("兑换颜色: %s" % ", ".join(color_names[c] for c in self.colors))
        max_actions = max(500, int(self.cfg.get("hunpo.max_exchanges", 200)) * 20)
        max_empty = max(5, int(self.cfg.get("hunpo.max_empty_refreshes", 30) or 30))
        empty_streak = 0
        for _ in range(max_actions):
            screen = self.nav.screenshot()
            rows = self._quality_rows(screen)
            clicked = False
            for y, quality in rows:
                if quality not in self.colors:
                    continue
                self.nav.device.tap(1095, y, 100)
                self.log("兑换%s魂魄，行 y=%d" % (color_names[quality], y))
                self._confirm_reward()
                clicked = True
                time.sleep(0.8)
                break
            if clicked:
                empty_streak = 0
                continue
            # No selected-color soul on this page: refresh. Do not draw
            # unless the user starts the recruitment module separately.
            empty_streak += 1
            if empty_streak > max_empty:
                self.log("连续刷新 %d 次没有目标颜色，停止" % empty_streak)
                break
            refresh = self.nav.anchor("hunpo_refresh")
            if not refresh:
                self.log("找不到刷新按钮，停止")
                break
            self.log("没有目标颜色魂魄，刷新")
            self.nav.device.tap(refresh.x, refresh.y, 100)
            time.sleep(1.0)
            after = self.nav.screenshot()
            if self._no_spirit(after) or self.nav.anchor("hunpo_confirm"):
                self.log("游戏提示灵元不足，停止刷新")
                self._close_no_spirit_popup()
                break
        self.log("魂魄兑换循环结束")
        return True

    def run(self):
        self.log("按颜色兑换: %s" % ", ".join(self.colors))
        try:
            self.ensure_recruit()
            if self.draw_batches > 0:
                self.log("按设置先进行 %d 次十连" % self.draw_batches)
                self.draw_ten()
            self.enter_exchange()
            return self.exchange_loop()
        except Exception as exc:
            try:
                screen = self.nav.screenshot()
            except Exception:
                screen = None
            if screen is not None:
                self.rec.save_failure("hunpo_failure", screen, {"error": str(exc)})
            raise


def main():
    parser = argparse.ArgumentParser(description="秦时明月·魂魄兑换")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--draw-batches", type=int, default=None,
                        help="可选：兑换前显式十连次数，0=不抽")
    parser.add_argument("--color", action="append", default=None,
                        choices=["orange", "purple", "blue"],
                        help="可重复：orange / purple / blue")
    parser.add_argument("--serial", default=None, help="ADB 地址，例如 127.0.0.1:16416")
    args = parser.parse_args()
    cfg = Config(args.config)
    if args.serial:
        cfg.data.setdefault("device", {})["serial"] = normalize_serial(args.serial)
    if args.draw_batches is not None:
        cfg.data.setdefault("hunpo", {})["draw_batches"] = max(0, args.draw_batches)
    if args.color:
        cfg.data.setdefault("hunpo", {})["colors"] = args.color
    try:
        HunpoBot(cfg).run()
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print("[错误] %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
