# -*- coding: utf-8 -*-
"""月卡领取（手动定位）：材料月卡与超值月卡按界面拆分为独立操作。

``--mode material`` 只要求手动停在“材料月卡”页面；
``--mode super`` 只要求手动停在“超值月卡”页面。
不会自动打开活动、滑动标签、返回或切换页面；页面不符时直接拒绝且不点击。
"""
from __future__ import print_function

import argparse
import sys
import time
from pathlib import Path

from bot.config import Config
from bot.adb_serial import normalize_serial
from bot.manual import require_page
from bot.page_locator import PageLocator
from bot.popups import PopupDetector
from bot.recognition import Recognition
from bot.treasure import build_logger


class MonthCardBot(object):
    def __init__(self, cfg, logger=None, device=None):
        self.cfg = cfg
        if logger is None:
            log, logfile = build_logger(Path(cfg.root) / "logs")
            logger = log.info
            logger("月卡日志: %s" % logfile)
        self.log = logger
        self.page = PageLocator.from_config(cfg, device=device, logger=self.log)
        self.rec = Recognition(cfg, logger=self.log)
        self.popups = PopupDetector(cfg, self.rec, self.page.anchors, self.log)
        self.claim_fallback = tuple(int(v) for v in cfg.get(
            "month.claim_confirm_fallback", [720, 1745]))

    def _confirm_claim(self):
        confirm = self.page.anchor("month_claim_confirm")
        if confirm:
            self.page.device.tap(confirm.x, confirm.y, 100)
            time.sleep(0.8)
            return True
        # Template can go stale; OCR the claim dialog before using the
        # centered fallback point.
        state = self.popups.detect(self.page.screenshot())
        if state and state.kind == "month_claim":
            self.page.device.tap(self.claim_fallback[0], self.claim_fallback[1], 100)
            time.sleep(0.8)
            return True
        return False

    def claim_super(self):
        claimed = 0
        for _ in range(4):
            did = False
            for anchor in ("month_super_claim_left", "month_super_claim_right"):
                hit = self.page.anchor(anchor)
                if not hit:
                    continue
                self.page.device.tap(hit.x, hit.y, 100)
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
                hit = self.page.anchor(anchor)
                if not hit:
                    continue
                self.page.device.tap(hit.x, hit.y, 100)
                self.log("点击月卡领取：%s (%d,%d)" % (anchor, hit.x, hit.y))
                time.sleep(1.0)
                self._confirm_claim()
                claimed += 1
                did = True
                time.sleep(0.5)
            if not did:
                break
        self.log("材料月卡领取完成，共点击 %d 次" % claimed)
        return claimed

    def run(self, mode="material"):
        """Run exactly one manually positioned month-card operation."""
        if mode not in ("material", "super"):
            raise ValueError("mode 必须是 material 或 super")
        label = "超值月卡" if mode == "super" else "材料月卡"
        self.log("开始领取：%s" % label)
        try:
            if mode == "super":
                require_page(
                    self.page, "super_month", "超值月卡",
                    hint="请先在游戏中手动打开：活动 → 超值月卡，再点击开始。",
                    anchors=("month_super_claim_left", "month_super_claim_right"),
                )
                self.log("已确认当前在超值月卡页面")
                return self.claim_super()
            require_page(
                self.page, "month_card", "材料月卡",
                hint="请先在游戏中手动打开：活动 → 材料月卡，再点击开始。",
                anchors=("month_claim_senior", "month_claim_initial"),
            )
            self.log("已确认当前在材料月卡页面")
            return self.claim_all()
        except Exception as exc:
            try:
                self.rec.save_failure(
                    "month_card_failure", self.page.screenshot(),
                    {"error": str(exc), "mode": mode})
            except Exception:
                pass
            raise


def main():
    parser = argparse.ArgumentParser(description="秦时明月·月卡领取（手动定位）")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--mode", choices=["material", "super"], required=True,
                        help="material=材料月卡页；super=超值月卡页")
    parser.add_argument("--serial", default=None, help="ADB 地址，例如 127.0.0.1:16416")
    args = parser.parse_args()
    try:
        cfg = Config(args.config)
        if args.serial:
            cfg.data.setdefault("device", {})["serial"] = normalize_serial(args.serial)
        MonthCardBot(cfg).run(args.mode)
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print("[错误] %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
