# -*- coding: utf-8 -*-
"""代行司日常模块：手动进入页面后的补充体力、开始执行、等待和领奖。

不会自动进入、返回或切换游戏页面；页面不符时直接拒绝且不点击。
"""
from __future__ import print_function

import argparse
import re
import sys
import time
from pathlib import Path

from bot.config import Config
from bot.adb_serial import normalize_serial
from bot.manual import require_page
from bot.page_locator import PageLocator
from bot.ocr import ocr_words
from bot.popups import PopupDetector
from bot.recognition import Recognition
from bot.treasure import build_logger
from bot.vision import imwrite_unicode


def _digits(text):
    return "".join(ch for ch in str(text or "") if ch.isdigit())


class DaixingBot(object):
    def __init__(self, cfg, logger=None, device=None):
        self.cfg = cfg
        if logger is None:
            log, logfile = build_logger(Path(cfg.root) / "logs")
            logger = log.info
            logger("代行司日志: %s" % logfile)
        self.log = logger
        self.page = PageLocator.from_config(cfg, device=device, logger=self.log)
        self.rec = Recognition(cfg, logger=self.log)
        self.popups = PopupDetector(cfg, self.rec, self.page.anchors, self.log)
        self.stamina_target = int(cfg.get("daixing.stamina_extra", 480) or 0)
        self.stamina_source = str(cfg.get("daixing.stamina_source", "yuanbao"))
        self.stamina_step = max(1, int(cfg.get("daixing.stamina_step", 20) or 20))
        self.run_timeout = float(cfg.get("daixing.run_timeout", 900))
        self.poll = float(cfg.get("daixing.poll_interval", 2.0))
        self.stamina_region = tuple(int(v) for v in cfg.get(
            "daixing.stamina_value_region", [650, 900, 850, 1050]))

    def ensure_page(self):
        """Refuse to start unless the game is already on the 代行司 page."""
        require_page(
            self.page, "daixing", "代行司",
            hint="请先在游戏中手动进入：主城/室内 → 更多 → 代行司，再点击开始。",
            anchors=("daixing_start", "daixing_stage_on"),
        )
        self.log("已确认当前在代行司页面")

    def _anchor_is_orange(self, name):
        hit = self.page.anchor(name)
        if not hit:
            return None, None
        screen = self.page.screenshot()
        h, w = screen.shape[:2]
        x1, y1 = max(0, hit.x - 70), max(0, hit.y - 45)
        x2, y2 = min(w, hit.x + 70), min(h, hit.y + 45)
        crop = screen[y1:y2, x1:x2]
        if crop.size == 0:
            return hit, False
        b, g, r = crop[:, :, 0].astype(int), crop[:, :, 1].astype(int), crop[:, :, 2].astype(int)
        orange = ((r > 180) & (g > 70) & (g < 190) & (b < 100)).mean()
        return hit, bool(orange > 0.04)

    def open_stage_sweep(self):
        # Orange highlight means the switch is already ON. Tapping it again
        # would turn it OFF and hide the stamina controls.
        hit, is_on = self._anchor_is_orange("daixing_stage_on")
        if not hit:
            raise RuntimeError("找不到普通关卡自动扫荡开关")
        if is_on:
            self.log("普通关卡已经是开启状态，跳过点击")
            return
        self.page.device.tap(hit.x, hit.y, 100)
        time.sleep(0.6)
        self.log("已开启：普通关卡自动扫荡")

    def select_high_level(self):
        hit = self.page.anchor("daixing_high")
        if not hit:
            raise RuntimeError("找不到“只扫高级关卡”")
        self.page.device.tap(hit.x, hit.y, 100)
        time.sleep(0.4)
        self.log("已勾选：只扫高级关卡")

    def select_stamina_source(self):
        name = "daixing_chicken" if self.stamina_source == "chicken" else "daixing_yuanbao"
        hit = self.page.anchor(name)
        if not hit:
            raise RuntimeError("找不到体力补充来源：%s" % self.stamina_source)
        screen = self.page.screenshot()
        h, w = screen.shape[:2]
        crop = screen[max(0, hit.y - 35):min(h, hit.y + 35),
                      max(0, hit.x - 35):min(w, hit.x + 35)]
        checked = False
        if crop.size:
            b, g, r = crop[:, :, 0].astype(int), crop[:, :, 1].astype(int), crop[:, :, 2].astype(int)
            checked = ((g > 100) & (r < 110) & (b < 120)).mean() > 0.03
        if checked:
            self.log("体力来源已经勾选，跳过点击")
            return
        self.page.device.tap(hit.x, hit.y, 100)
        time.sleep(0.4)
        self.log("已选择体力来源：%s" % ("烧鸡" if self.stamina_source == "chicken" else "元宝"))

    def _read_extra_stamina(self):
        path = Path(self.cfg.root) / "logs" / "daixing_stamina.png"
        imwrite_unicode(str(path), self.page.screenshot())
        words = ocr_words(str(path))
        values = [_digits(w.get("text")) for w in words]
        values = [v for v in values if v]
        # The page has several numbers; the extra-stamina box is the closest
        # one to the configured region. Prefer a value near that region.
        best = None
        x1, y1, x2, y2 = self.stamina_region
        for w in words:
            if not (x1 <= w.get("x", 0) <= x2 and y1 <= w.get("y", 0) <= y2):
                continue
            v = _digits(w.get("text"))
            if v:
                best = int(v)
        return best

    def add_stamina(self):
        if self.stamina_target <= 0:
            self.log("额外补充体力为 0，跳过")
            return
        self.select_stamina_source()
        value = self._read_extra_stamina()
        self.log("额外补充体力当前: %s，目标: %s" % (value, self.stamina_target))
        hit = self.page.anchor("daixing_plus")
        if not hit:
            raise RuntimeError("找不到体力 + 按钮")
        if value is None:
            # The stylized number is not always readable by OCR. The game
            # increments by a fixed step (20 in the current UI).
            clicks = int((self.stamina_target + self.stamina_step - 1) // self.stamina_step)
            self.log("数字无法读取，按每步 %d 点击 %d 次" % (self.stamina_step, clicks))
            for _ in range(clicks):
                self.page.device.tap(hit.x, hit.y, 80)
                time.sleep(0.12)
            value = self.stamina_target
        else:
            for _ in range(40):
                if value >= self.stamina_target:
                    break
                self.page.device.tap(hit.x, hit.y, 100)
                time.sleep(0.25)
                value = self._read_extra_stamina()
                if value is None:
                    value = self.stamina_target
                    break
        self.log("额外补充体力最终: %s" % value)

    def _tap_if(self, name, label):
        hit = self.page.anchor(name)
        if hit:
            self.page.device.tap(hit.x, hit.y, 100)
            self.log("点击%s (%d,%d)" % (label, hit.x, hit.y))
            time.sleep(0.8)
            return True
        return False

    def start(self):
        if not self.page.tap_anchor("daixing_start"):
            raise RuntimeError("找不到开始执行按钮")
        self.log("已点击开始执行")
        time.sleep(1.0)
        # The game asks to confirm the selected tasks before executing.
        # The confirmation button is at a stable position in this dialog;
        # tapping the blue template alone can also match the start button.
        self.page.device.tap(715, 1525, 120)
        time.sleep(0.8)

    def _find_text(self, keyword):
        path = Path(self.cfg.root) / "logs" / "daixing_wait.png"
        imwrite_unicode(str(path), self.page.screenshot())
        for w in ocr_words(str(path)):
            text = str(w.get("text") or "")
            if keyword in text:
                return (int(w["x"] + w["w"] / 2), int(w["y"] + w["h"] / 2))
        return None

    def wait_and_claim(self):
        deadline = time.time() + self.run_timeout
        result_pages = 0
        poll_count = 0
        while time.time() < deadline:
            poll_count += 1
            # Result dialog is identified by its title, not by the blue button
            # (the start button uses the same visual style).
            if self.page.anchor("daixing_result_title"):
                self.page.device.tap(715, 1930, 120)
                result_pages += 1
                self.log("点击执行结果确认，第 %d 页" % result_pages)
                time.sleep(1.2)
                continue
            # Template can go stale after a UI update; OCR the dialog title
            # every third poll rather than OCR every loop.
            if poll_count % 3 == 0 and not result_pages:
                state = self.popups.detect(self.page.screenshot())
                if state and state.kind == "daixing_result":
                    self.page.device.tap(715, 1930, 120)
                    result_pages += 1
                    self.log("OCR识别执行结果弹窗，第 %d 页" % result_pages)
                    time.sleep(1.2)
                    continue
            # OCR fallback for a reward page without the known template.
            text_hit = self._find_text("领取") or self._find_text("领奖")
            if text_hit:
                self.log("执行完成，点击领取奖励 (%d,%d)" % text_hit)
                self.page.device.tap(text_hit[0], text_hit[1], 120)
                time.sleep(1.0)
                continue
            # After the result pages, the game returns to the daixing config
            # page. The result template is not always visible there, so this
            # is the definitive completion signal.
            if result_pages and self.page.anchor("daixing_start"):
                self.log("已回到代行司配置页，执行结束")
                return True
            # A stuck "代行中" popup has the green × in its top-right.
            close = self.page.anchor("daixing_close")
            if close:
                self.log("检测到代行异常弹窗，点击右上角 × 并重试")
                self.page.device.tap(close.x, close.y, 100)
                time.sleep(1.0)
                self.start()
                continue
            time.sleep(self.poll)
        if result_pages:
            self.log("执行结果已确认 %d 页" % result_pages)
            return True
        self.log("等待代行司执行结束超时")
        return False

    def run(self):
        try:
            self.ensure_page()
            # Order required by the in-game UI: enable stage sweep first, then
            # select the stamina source, then add stamina.
            self.open_stage_sweep()
            self.select_high_level()
            self.add_stamina()
            self.start()
            return self.wait_and_claim()
        except Exception as exc:
            try:
                self.rec.save_failure("daixing_failure", self.page.screenshot(),
                                      {"error": str(exc)})
            except Exception:
                pass
            raise


def main():
    parser = argparse.ArgumentParser(description="秦时明月·代行司日常")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--stamina", type=int, default=None)
    parser.add_argument("--source", choices=["yuanbao", "chicken"], default=None)
    parser.add_argument("--serial", default=None, help="ADB 地址，例如 127.0.0.1:16416")
    args = parser.parse_args()
    cfg = Config(args.config)
    if args.serial:
        cfg.data.setdefault("device", {})["serial"] = normalize_serial(args.serial)
    if args.stamina is not None:
        cfg.data.setdefault("daixing", {})["stamina_extra"] = args.stamina
    if args.source:
        cfg.data.setdefault("daixing", {})["stamina_source"] = args.source
    try:
        ok = DaixingBot(cfg).run()
        return 0 if ok else 1
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print("[错误] %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
