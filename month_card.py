# -*- coding: utf-8 -*-
"""每日月卡领取：活动 → 材料月卡 → 领取奖励。"""
from __future__ import print_function

import argparse
import sys
import time
from pathlib import Path

from bot.config import Config
from bot.adb_serial import normalize_serial
from bot.navigation import GameNavigator
from bot.ocr import ocr_words
from bot.popups import PopupDetector
from bot.recognition import Recognition
from bot.treasure import build_logger
from bot.vision import imwrite_unicode


class MonthCardBot(object):
    def __init__(self, cfg, logger=None, device=None):
        self.cfg = cfg
        if logger is None:
            log, logfile = build_logger(Path(cfg.root) / "logs")
            logger = log.info
            logger("月卡日志: %s" % logfile)
        self.log = logger
        self.nav = GameNavigator.from_config(cfg, device=device, logger=self.log)
        self.rec = Recognition(cfg, logger=self.log)
        self.popups = PopupDetector(cfg, self.rec, self.nav.anchors, self.log)
        self.claim_fallback = tuple(int(v) for v in cfg.get(
            "month.claim_confirm_fallback", [720, 1745]))

    def _page(self):
        p = self.nav.current_page()
        return p.page if p else None

    def _tap_activity_tab(self, label):
        for _ in range(20):
            self.nav.device.swipe(200, 170, 1300, 170, 300)
            time.sleep(0.12)
        for _ in range(16):
            path = Path(self.cfg.root) / "logs" / "month_tab_ocr.png"
            imwrite_unicode(str(path), self.nav.screenshot())
            words = ocr_words(str(path))
            chars = [w for w in words
                     if 280 <= int(w.get("y", 0)) <= 380
                     and str(w.get("text")) in list(label)]
            candidates = []
            for first in [w for w in chars if w["text"] == label[0]]:
                near = [w for w in chars
                        if first["x"] <= w["x"] <= first["x"] + 300]
                if all(any(w["text"] == ch for w in near) for ch in label):
                    xs = [w["x"] for w in near]
                    candidates.append((min(xs) + max(xs)) // 2)
            if candidates:
                self.nav.device.tap_plain(candidates[0], 190)
                time.sleep(1.2)
                return True
            self.nav.device.swipe(1300, 170, 1000, 170, 300)
            time.sleep(0.25)
        return False

    def ensure_month_page(self):
        page = self._page()
        if page == "month_card":
            return
        if page == "super_month":
            self.nav.device.tap(1240, 2460, 100)
            time.sleep(1.2)
            page = self._page()
            if page == "month_card":
                return
        if page not in ("activity",):
            if page not in ("main_city", "main_interior"):
                self.log("当前页面不是主城/活动，先回主城（%s）" % page)
                if not self.nav.ensure_main():
                    raise RuntimeError("无法回到主城")
                page = self._page()
            if page not in ("main_city", "main_interior"):
                raise RuntimeError("当前页面不是主城/室内/活动：%s" % page)
            if not self.nav.tap_anchor("month_activity"):
                self.nav.device.tap(1200, 450, 120)
            time.sleep(1.2)
            # Activity page template depends on the scrolled tab strip.
        if not self.nav.tap_anchor("month_tab"):
            if not self._tap_activity_tab("材料月卡"):
                raise RuntimeError("找不到材料月卡标签")
        time.sleep(0.8)
        if not self.nav.wait_page("month_card", timeout=8):
            raise RuntimeError("没有进入材料月卡页面")
        self.log("已进入材料月卡页面")

    def ensure_activity(self):
        page = self._page()
        if page == "activity":
            return
        if page in ("month_card", "super_month"):
            self.nav.device.tap(1240, 2460, 100)
            time.sleep(1.2)
            page = self._page()
        if page in ("main_city", "main_interior"):
            if not self.nav.tap_anchor("month_activity"):
                self.nav.device.tap(1200, 450, 120)
            time.sleep(1.2)
            # The fixed activity template changes when its tab strip is
            # scrolled; trust the click and let ensure_month_page locate tabs.
        elif page != "activity":
            self.log("当前不在活动页，先回主城（%s）" % page)
            if not self.nav.ensure_main():
                raise RuntimeError("无法回到主城")
            if not self.nav.tap_anchor("month_activity"):
                self.nav.device.tap(1200, 450, 120)
            time.sleep(1.2)

    def ensure_super_page(self):
        if self._page() == "super_month":
            return
        self.ensure_activity()
        # The activity tabs are horizontally scrollable. Reset to the left,
        # then move one tab at a time until OCR sees 超值月卡.
        for _ in range(20):
            self.nav.device.swipe(200, 170, 1300, 170, 300)
            time.sleep(0.12)
        for i in range(14):
            path = Path(self.cfg.root) / "logs" / "month_tab.png"
            imwrite_unicode(str(path), self.nav.screenshot())
            words = ocr_words(str(path))
            chars = [w for w in words if str(w.get("text")) in ("超", "值", "月", "卡")]
            for w in words:
                if str(w.get("text")) != "超":
                    continue
                near = [v for v in chars if abs(v["x"] - w["x"]) < 500]
                if all(any(v["text"] == ch for v in near) for ch in ("值", "月", "卡")):
                    x = int(w["x"] + 150)
                    self.log("找到超值月卡标签 (%d,190)" % x)
                    self.nav.device.tap_plain(x, 190)
                    time.sleep(1.5)
                    if self.nav.wait_page("super_month", timeout=6):
                        return
            self.nav.device.swipe(1300, 170, 1050, 170, 300)
            time.sleep(0.25)
        raise RuntimeError("在活动标签中没有找到超值月卡")

    def _confirm_claim(self):
        confirm = self.nav.anchor("month_claim_confirm")
        if confirm:
            self.nav.device.tap(confirm.x, confirm.y, 100)
            time.sleep(0.8)
            return True
        # Template can go stale; OCR the claim dialog before using the
        # centered fallback point.
        state = self.popups.detect(self.nav.screenshot())
        if state and state.kind == "month_claim":
            self.nav.device.tap(self.claim_fallback[0], self.claim_fallback[1], 100)
            time.sleep(0.8)
            return True
        return False

    def claim_super(self):
        claimed = 0
        for _ in range(4):
            did = False
            for anchor in ("month_super_claim_left", "month_super_claim_right"):
                hit = self.nav.anchor(anchor)
                if not hit:
                    continue
                self.nav.device.tap(hit.x, hit.y, 100)
                self.log("点击超值月卡领取：%s" % anchor)
                time.sleep(1.0)
                self._confirm_claim()
                claimed += 1
                did = True
            if not did:
                break
        self.log("超值月卡领取完成，共点击 %d 次" % claimed)
        return claimed

    def claim_all(self):
        claimed = 0
        # There are normally senior + initial cards; repeat in case claiming
        # one refreshes the other's button.
        for _ in range(4):
            did = False
            for anchor in ("month_claim_senior", "month_claim_initial"):
                hit = self.nav.anchor(anchor)
                if not hit:
                    continue
                self.nav.device.tap(hit.x, hit.y, 100)
                self.log("点击月卡领取：%s (%d,%d)" % (anchor, hit.x, hit.y))
                time.sleep(1.0)
                self._confirm_claim()
                claimed += 1
                did = True
                time.sleep(0.5)
            if not did:
                break
        self.log("月卡领取完成，共点击 %d 次" % claimed)
        return claimed

    def run(self):
        try:
            self.ensure_month_page()
            material = self.claim_all()
            self.ensure_activity()
            self.ensure_super_page()
            super_value = self.claim_super()
            self.log("月卡总计：材料月卡 %d 次，超值月卡 %d 次" % (material, super_value))
            return material + super_value
        except Exception as exc:
            try:
                self.rec.save_failure("month_card_failure", self.nav.screenshot(),
                                      {"error": str(exc)})
            except Exception:
                pass
            raise


def main():
    parser = argparse.ArgumentParser(description="秦时明月·每日月卡领取")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--serial", default=None, help="ADB 地址，例如 127.0.0.1:16416")
    args = parser.parse_args()
    try:
        cfg = Config(args.config)
        if args.serial:
            cfg.data.setdefault("device", {})["serial"] = normalize_serial(args.serial)
        MonthCardBot(cfg).run()
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print("[错误] %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
