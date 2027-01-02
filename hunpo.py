# -*- coding: utf-8 -*-
"""魂魄招募与魂魄兑换：按当前手动打开的页面执行单一操作。

``--mode recruit`` 只要求停在“招募弟子”页面并执行十连；
``--mode exchange`` 只要求停在“魂魄兑换”页面并执行兑换/刷新。
本模块不会自动进入、返回或切换游戏页面。
"""
from __future__ import print_function

import argparse
import sys
import time
from pathlib import Path

import cv2

from bot.config import Config
from bot.adb_serial import normalize_serial
from bot.manual import require_page
from bot.page_locator import PageLocator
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
        self.page = PageLocator.from_config(cfg, device=device, logger=self.log)
        self.rec = Recognition(cfg, logger=self.log)
        self.popups = PopupDetector(cfg, self.rec, self.page.anchors, self.log)
        raw_colors = cfg.get("hunpo.colors", ["orange", "purple", "blue"]) or []
        if isinstance(raw_colors, str):
            raw_colors = [c.strip() for c in raw_colors.split(",")]
        self.colors = [str(c).strip().lower() for c in raw_colors
                       if str(c).strip().lower() in ("orange", "purple", "blue")]
        if not self.colors:
            self.colors = ["orange", "purple", "blue"]
        # Number of ten-draw batches used only by the separate recruit mode.
        # The exchange mode never draws.
        self.draw_batches = max(0, int(cfg.get("hunpo.draw_batches", 0) or 0))

    def draw_ten(self, batches=None):
        hit = self.page.anchor("hunpo_recruit_ten")
        if not hit:
            raise RuntimeError("找不到十次万众瞩目")
        batches = self.draw_batches if batches is None else max(1, int(batches))
        for _ in range(batches):
            self.page.device.tap(hit.x, hit.y, 120)
            self.log("点击十次万众瞩目 (%d,%d)" % (hit.x, hit.y))
            time.sleep(3.0)
            # Dismiss the recruit result popup(s) until the ten-draw button
            # is visible again.
            for _ in range(8):
                if self.page.anchor("hunpo_recruit_ten"):
                    break
                self.page.device.tap(715, 1690, 120)
                time.sleep(0.8)
        self.log("招募完成")

    def _no_spirit(self, screen=None):
        """Detect the game's own 灵元不足 prompt via the popup state machine."""
        screen = screen if screen is not None else self.page.screenshot()
        state = self.popups.detect(screen)
        return bool(state and state.kind == "no_spirit")

    def _close_no_spirit_popup(self):
        confirm = self.page.anchor("hunpo_confirm")
        if confirm:
            self.page.device.tap(confirm.x, confirm.y, 100)
        time.sleep(0.8)

    def _confirm_reward(self):
        """Wait for the reward popup via OCR consensus + anchor fallback."""
        screens = []
        for _ in range(10):
            hit = self.page.anchor("hunpo_confirm")
            if hit:
                self.page.device.tap(hit.x, hit.y, 100)
                return True
            screen = self.page.screenshot()
            screens.append(screen)
            state = self.popups.detect(screen)
            if not state and len(screens) >= 2:
                # Animated reward banners are often readable only in one
                # frame; require two-frame consensus before the blind fallback.
                kind, _ = self.rec.popup_kind_multi(screens[-2:], min_votes=2)
                if kind == "reward":
                    self.page.device.tap(720, 1745, 100)
                    return True
            if state and state.kind == "reward":
                if self.popups.confirm(self.page, state):
                    return True
                # OCR identified the dialog but no anchor template matched.
                self.page.device.tap(720, 1745, 100)
                return True
            time.sleep(0.25)
        self.log("兑换后没有出现奖励确认弹窗，不盲点页面")
        return False

    def _quality_rows(self, screen):
        return [(y, color) for y, color, _scores in self.rec.quality_rows(screen)]

    def exchange_loop(self):
        color_names = {"orange": "橙色", "purple": "紫色", "blue": "蓝色"}
        self.log("兑换颜色: %s" % ", ".join(color_names[c] for c in self.colors))
        max_actions = max(500, int(self.cfg.get("hunpo.max_exchanges", 200)) * 20)
        max_empty = max(5, int(self.cfg.get("hunpo.max_empty_refreshes", 30) or 30))
        empty_streak = 0
        for _ in range(max_actions):
            screen = self.page.screenshot()
            rows = self._quality_rows(screen)
            clicked = False
            for y, quality in rows:
                if quality not in self.colors:
                    continue
                self.page.device.tap(1095, y, 100)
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
            refresh = self.page.anchor("hunpo_refresh")
            if not refresh:
                self.log("找不到刷新按钮，停止")
                break
            self.log("没有目标颜色魂魄，刷新")
            self.page.device.tap(refresh.x, refresh.y, 100)
            time.sleep(1.0)
            after = self.page.screenshot()
            if self._no_spirit(after) or self.page.anchor("hunpo_confirm"):
                self.log("游戏提示灵元不足，停止刷新")
                self._close_no_spirit_popup()
                break
        self.log("魂魄兑换循环结束")
        return True

    def run(self, mode):
        """Run exactly one manually positioned operation."""
        if mode not in ("recruit", "exchange"):
            raise ValueError("mode 必须是 recruit 或 exchange")
        self.log("操作: %s" % ("魂魄招募" if mode == "recruit" else "魂魄兑换"))
        try:
            if mode == "recruit":
                require_page(
                    self.page, "recruit", "招募弟子",
                    hint="请先在游戏中手动打开“招募弟子”页面，再点击开始。",
                    anchors=("hunpo_recruit_ten",),
                )
                if self.draw_batches < 1:
                    raise RuntimeError("请先在“魂魄招募”中把十连次数设置为至少 1")
                self.log("已确认在招募弟子页面，按设置进行 %d 次十连" % self.draw_batches)
                self.draw_ten()
                return True
            require_page(
                self.page, "hunpo_exchange", "魂魄兑换",
                hint="请先在游戏中手动打开“魂魄兑换”页面，再点击开始。",
                anchors=("hunpo_refresh",),
            )
            self.log("已确认在魂魄兑换页面，开始按颜色兑换: %s" % ", ".join(self.colors))
            return self.exchange_loop()
        except Exception as exc:
            try:
                screen = self.page.screenshot()
            except Exception:
                screen = None
            if screen is not None:
                self.rec.save_failure("hunpo_failure", screen, {"error": str(exc)})
            raise


def main():
    parser = argparse.ArgumentParser(description="秦时明月·魂魄兑换")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--mode", choices=["recruit", "exchange"], required=True,
                        help="recruit=只在招募弟子页十连；exchange=只在魂魄兑换页兑换")
    parser.add_argument("--draw-batches", type=int, default=None,
                        help="招募模式下十连次数（至少 1）")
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
        HunpoBot(cfg).run(args.mode)
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print("[错误] %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
