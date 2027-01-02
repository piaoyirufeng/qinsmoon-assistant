# -*- coding: utf-8 -*-
"""问鼎挑战：开始挑战、跳过战斗、购买次数、领取奖励。"""
from __future__ import print_function

import argparse
import os
import sys
import time
from pathlib import Path

import cv2

from bot.config import Config
from bot.adb_serial import normalize_serial
from bot.device import AdbDevice
from bot.ocr import ocr_words_enhanced
from bot.recognition import Recognition
from bot.treasure import build_logger
from bot.vision import imread_unicode, imwrite_unicode


class WendingBot(object):
    def __init__(self, cfg, device=None):
        self.cfg = cfg
        self.device = device or AdbDevice(
            cfg.get("device.adb", "auto"),
            cfg.get("device.serial", "127.0.0.1:16416"),
            connect=bool(cfg.get("device.connect", True)),
        )
        self.start_button = tuple(int(v) for v in cfg.get("wending.start_button", [720, 2000]))
        self.reward_tab = tuple(int(v) for v in cfg.get("wending.reward_tab", [1110, 360]))
        self.board_tab = tuple(int(v) for v in cfg.get("wending.board_tab", [200, 330]))
        self.skip_button = tuple(int(v) for v in cfg.get("wending.skip_button", [720, 2420]))
        self.skip_offset = tuple(int(v) for v in cfg.get("wending.skip_click_offset", [0, 45]))
        self.skip_points = [
            tuple(int(v) for v in p)
            for p in cfg.get("wending.skip_click_points", [[480, 2360], [720, 2360], [960, 2360]])
        ]
        self.skip_grid = tuple(int(v) for v in cfg.get("wending.skip_grid", [300, 2240, 1140, 2470]))
        self.skip_grid_step = int(cfg.get("wending.skip_grid_step", 110))
        self.skip_window_click = bool(cfg.get("wending.skip_window_click", False))
        self.skip_input_device = str(cfg.get("wending.skip_input_device", "/dev/input/event4"))
        self.continue_button = tuple(int(v) for v in cfg.get("wending.continue_button", [720, 2220]))
        self.buy_button = tuple(int(v) for v in cfg.get("wending.buy_button", [1200, 1350]))
        self.buy_confirm = tuple(int(v) for v in cfg.get("wending.buy_confirm", [980, 1800]))
        self.buy_close = tuple(int(v) for v in cfg.get("wending.buy_close", [1270, 790]))
        self.buy_confirm_template = None
        buy_tpl = str(cfg.get("wending.buy_confirm_template", "") or "").strip()
        if buy_tpl:
            bp = cfg.resolve(buy_tpl)
            if bp.exists():
                self.buy_confirm_template = imread_unicode(bp)
        self.guard = imread_unicode(cfg.resolve(cfg.get("wending.guard")))
        self.claim = imread_unicode(cfg.resolve(cfg.get("wending.claim_template")))
        self.skip_template = None
        skip_path = str(cfg.get("wending.skip_template", "") or "").strip()
        if skip_path:
            p = cfg.resolve(skip_path)
            if p.exists():
                self.skip_template = imread_unicode(p)
        self.guard_threshold = float(cfg.get("wending.claim_threshold", 0.85))
        self.claim_threshold = float(cfg.get("wending.claim_threshold", 0.85))
        self.max_challenges = int(cfg.get("wending.max_challenges", 10))
        self.buy_attempts = bool(cfg.get("wending.buy_attempts", True))
        self.max_buys = int(cfg.get("wending.max_buys", 10))
        self.claim_rewards = bool(cfg.get("wending.claim_rewards", True))
        self.claim_orange = bool(cfg.get("wending.claim_orange", True))
        self.claim_x = int(cfg.get("wending.claim_x", 1050))
        self.claim_orange_region = tuple(int(v) for v in cfg.get("wending.claim_orange_region", [100, 450, 1250, 2020]))
        self.claim_scroll = tuple(int(v) for v in cfg.get("wending.claim_scroll", [800, 1550, 800, 850]))
        self.claim_scroll_times = int(cfg.get("wending.claim_scroll_times", 4))
        self.click_ms = int(cfg.get("wending.click_ms", 80))
        self.wait_click = float(cfg.get("wending.wait_after_click", 0.8))
        self.battle_timeout = float(cfg.get("wending.battle_timeout", 20))
        self.skip_timeout = float(cfg.get("wending.skip_timeout", 8))
        self.max_minutes = float(cfg.get("wending.max_minutes", 30))

        log_dir = cfg.resolve(cfg.get("paths.logs", "logs"))
        self.logger, self.logfile = build_logger(log_dir)
        self.rec = Recognition(cfg, logger=self.log)
        self.challenges = 0
        self.buys = 0

    def log(self, msg):
        self.logger.info(msg)

    def _shot(self):
        return self.device.screenshot()

    def _match(self, screen, template):
        res = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        h, w = template.shape[:2]
        return float(score), loc[0] + w // 2, loc[1] + h // 2

    def _match_all(self, screen, template, threshold=0.85):
        res = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        ys, xs = (res >= threshold).nonzero()
        pts = []
        h, w = template.shape[:2]
        for y, x in zip(ys.tolist(), xs.tolist()):
            cx, cy = x + w // 2, y + h // 2
            if all(abs(cx - px) > 30 or abs(cy - py) > 20 for px, py in pts):
                pts.append((cx, cy))
        return pts

    def _is_board(self, screen):
        score, _, _ = self._match(screen, self.guard)
        return score >= self.guard_threshold, score

    def _ensure_board(self, context, screens=8):
        for i in range(screens):
            try:
                screen = self._shot()
            except Exception as exc:
                self.log("截图失败: %s" % exc)
                time.sleep(1.0)
                continue
            ok, score = self._is_board(screen)
            if ok:
                return screen
            if self.buy_confirm_template is not None:
                bs, bx, by = self._match(screen, self.buy_confirm_template)
                if bs >= 0.8:
                    self.log("检测到购买次数弹窗，点击确认恢复 (%d,%d) score=%.3f" % (bx, by, bs))
                    self.device.tap(bx, by, self.click_ms)
                    time.sleep(self.wait_click)
                    continue
            self.log("等待问鼎页面（%s，%d/%d，score=%.3f）" % (context, i + 1, screens, score))
            time.sleep(1.0)
        return None

    def _require_manual_page(self):
        """Read-only preflight: refuse to start unless 问鼎 is already visible."""
        deadline = time.time() + 1.5
        screen = None
        score = 0.0
        while True:
            screen = self._shot()
            ok, score = self._is_board(screen)
            if ok:
                return screen
            if time.time() >= deadline:
                break
            time.sleep(0.4)
        raise RuntimeError(
            "当前不在问鼎挑战页面（guard=%.3f）。请先在游戏中手动进入：主城 → 擂台 → 论剑 → 问鼎，"
            "再点击开始；本工具不会自动导航。" % score)

    def _orange_claims(self, screen):
        """Detect orange-highlighted reward rows and return claim click points."""
        if not self.claim_orange:
            return []
        x1, y1, x2, y2 = self.claim_orange_region
        h, w = screen.shape[:2]
        crop = screen[max(0, y1):min(h, y2), max(0, x1):min(w, x2)]
        if crop.size == 0:
            return []
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (5, 90, 110), (35, 255, 255))
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 3))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        pts = []
        for cnt in contours:
            x, y, ww, hh = cv2.boundingRect(cnt)
            if ww < 300 or hh < 35 or hh > 220:
                continue
            cy = max(0, y1) + y + hh // 2
            # Only one click per reward row.
            if any(abs(cy - py) < 25 for px, py in pts):
                continue
            pts.append((self.claim_x, cy))
        return sorted(pts, key=lambda p: p[1])

    def _claim_rewards(self):
        self.log("打开问鼎奖励页")
        self.device.tap(self.reward_tab[0], self.reward_tab[1], self.click_ms)
        time.sleep(self.wait_click)
        total = 0
        for page in range(self.claim_scroll_times + 1):
            screen = self._shot()
            pts = self._match_all(screen, self.claim, self.claim_threshold)
            if not pts and self.claim_orange:
                pts = self._orange_claims(screen)
                if pts:
                    self.log("按橙色高亮发现 %d 个可领取奖励" % len(pts))
            if pts:
                self.log("发现 %d 个可领取奖励" % len(pts))
            if not pts:
                if page >= self.claim_scroll_times:
                    break
                x1, y1, x2, y2 = self.claim_scroll
                self.device.swipe(x1, y1, x2, y2, 500)
                time.sleep(self.wait_click)
                continue
            self.log("发现 %d 个可领取奖励" % len(pts))
            for x, y in pts:
                self.device.tap(x, y, self.click_ms)
                total += 1
                time.sleep(0.45)
            time.sleep(self.wait_click)
            # After claiming, the list often jumps; scroll to expose lower tiers.
            if page < self.claim_scroll_times:
                x1, y1, x2, y2 = self.claim_scroll
                self.device.swipe(x1, y1, x2, y2, 450)
                time.sleep(self.wait_click)
        self.log("奖励领取点击 %d 次" % total)
        self.device.tap(self.board_tab[0], self.board_tab[1], self.click_ms)
        time.sleep(self.wait_click)
        return self._ensure_board("领奖后")

    def _window_click(self, x, y):
        """Windows mouse click fallback for emulator battle buttons."""
        if os.name != "nt":
            return False
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                try:
                    user32.SetProcessDPIAware()
                except Exception:
                    pass

            class RECT(ctypes.Structure):
                _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                            ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            candidates = []

            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def enum_proc(hwnd, lparam):
                if not user32.IsWindowVisible(hwnd):
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value
                if "MuMu" not in title:
                    return True
                rect = RECT()
                if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
                    return True
                w = rect.right - rect.left
                h = rect.bottom - rect.top
                if w > 200 and h > 400:
                    candidates.append((w * h, hwnd, w, h))
                return True

            user32.EnumWindows(enum_proc, 0)
            if not candidates:
                return False
            _, hwnd, w, h = max(candidates, key=lambda item: item[0])
            pt = POINT(0, 0)
            user32.ClientToScreen(hwnd, ctypes.byref(pt))
            sx = int(pt.x + float(x) * w / 1440.0)
            sy = int(pt.y + float(y) * h / 2560.0)
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.15)
            user32.SetCursorPos(sx, sy)
            user32.mouse_event(0x0002, 0, 0, 0, 0)
            time.sleep(0.06)
            user32.mouse_event(0x0004, 0, 0, 0, 0)
            self.log("窗口点击 (%d,%d) -> 屏幕 (%d,%d)" % (x, y, sx, sy))
            return True
        except Exception as exc:
            self.log("窗口点击失败: %s" % exc)
            return False

    def _confirm_buy_dialog(self, screen=None):
        """If the purchase dialog is visible, click 确认恢复 and return True."""
        if self.buy_confirm_template is None:
            return False
        if screen is None:
            screen = self._shot()
        bs, bx, by = self._match(screen, self.buy_confirm_template)
        if bs < 0.8:
            return False
        self.log("检测到购买次数弹窗，点击确认恢复 (%d,%d) score=%.3f" % (bx, by, bs))
        self.device.tap(bx, by, self.click_ms)
        time.sleep(self.wait_click)
        self.buys += 1
        return True

    def _buy(self):
        screen = self._ensure_board("购买前", screens=4)
        if screen is None:
            self.log("购买前不在问鼎页面，先点击继续/返回")
            self.device.tap(self.continue_button[0], self.continue_button[1], self.click_ms)
            time.sleep(1.0)
            screen = self._ensure_board("购买前恢复", screens=4)
        if screen is None:
            self.log("无法回到问鼎页面，取消购买")
            return None
        self.log("尝试购买问鼎挑战次数 (%d,%d)" % self.buy_button)
        self.device.tap(self.buy_button[0], self.buy_button[1], self.click_ms)
        time.sleep(self.wait_click)
        # Purchase dialog: 返回 is left, 确认恢复 is right.
        dialog = self._shot()
        if self.buy_confirm_template is not None:
            bs, bx, by = self._match(dialog, self.buy_confirm_template)
        else:
            bs, bx, by = 0.0, self.buy_confirm[0], self.buy_confirm[1]
        if bs >= 0.8:
            self.log("点击确认恢复 (%d,%d) score=%.3f" % (bx, by, bs))
            self.device.tap(bx, by, self.click_ms)
        else:
            # Template can fail on a different dialog skin; OCR the known
            # purchase wording before using the fixed confirm point.
            path = Path(self.cfg.root) / "logs" / "wending_buy.png"
            imwrite_unicode(str(path), dialog)
            text = "".join(str(w.get("text", "")) for w in ocr_words_enhanced(str(path)))
            if "购买次数" in text or "确认恢复" in text:
                self.log("OCR识别到购买弹窗，点击确认恢复 (%d,%d)" % self.buy_confirm)
                self.device.tap(self.buy_confirm[0], self.buy_confirm[1], self.click_ms)
            else:
                self.device.tap(self.buy_confirm[0], self.buy_confirm[1], self.click_ms)
        time.sleep(self.wait_click)
        screen = self._ensure_board("购买后", screens=3)
        if screen is None:
            self.log("确认恢复后仍不在问鼎页面，尝试关闭购买弹窗")
            self.device.tap(self.buy_close[0], self.buy_close[1], self.click_ms)
            time.sleep(self.wait_click)
            screen = self._ensure_board("关闭购买弹窗后", screens=3)
        if screen is None:
            self.log("购买弹窗关闭失败")
            return None
        self.log("购买次数点击完成（第 %d 次）" % self.buys)
        return screen

    def _challenge_once(self):
        self.log("点击开始挑战 (%d,%d)" % self.start_button)
        self.device.tap(self.start_button[0], self.start_button[1], self.click_ms)
        # With 0 attempts the game opens the purchase dialog right away.
        time.sleep(1.2)
        screen = self._shot()
        if self._confirm_buy_dialog(screen):
            self.log("初始次数不足，已购买一次")
            return "bought"
        board_ok, _ = self._is_board(screen)
        skip_now, _, _ = self._match(screen, self.skip_template) if self.skip_template is not None else (0.0, 0, 0)
        if board_ok and skip_now < 0.8:
            self.log("点击开始后仍在问鼎页面，尝试打开购买次数")
            self.device.tap(self.buy_button[0], self.buy_button[1], self.click_ms)
            time.sleep(self.wait_click)
            if self._confirm_buy_dialog():
                self.log("初始次数不足，已购买一次")
                return "bought"
            return False
        # The battle screen first shows a loading animation; poll for the
        # skip button instead of clicking once too early.
        skip_deadline = time.time() + self.skip_timeout
        skipped = False
        if self.skip_template is not None:
            # Poll patiently for the bottom "跳过战斗" button; it appears
            # only after the loading animation, often 3-5 seconds after start.
            while time.time() < skip_deadline:
                time.sleep(0.6)
                screen = self._shot()
                score, x, y = self._match(screen, self.skip_template)
                if score >= 0.8:
                    self.log("点击跳过战斗 (%d,%d) score=%.3f" % (x, y, score))
                    # The button is a normal in-game control. Tap its matched
                    # center directly; raw event injection was unreliable in
                    # the old path and caused the skip button to stay open.
                    self.device.tap(x, y, max(150, self.click_ms))
                    time.sleep(0.8)
                    try:
                        screen = self._shot()
                        again, _, _ = self._match(screen, self.skip_template)
                        if again < 0.8:
                            skipped = True
                    except Exception:
                        pass
                    if skipped:
                        break
                    # First try a real Windows mouse click on the emulator
                    # window. Some emulator builds ignore ADB taps here.
                    if self.skip_window_click and self._window_click(x, y):
                        time.sleep(0.9)
                        screen = self._shot()
                        again, _, _ = self._match(screen, self.skip_template)
                        if again < 0.8:
                            skipped = True
                    if skipped:
                        break
                    # Keep tapping while the orange button is still present.
                    # The first tap can land during a non-interactive intro.
                    gx1, gy1, gx2, gy2 = self.skip_grid
                    step = max(60, self.skip_grid_step)
                    grid_points = [
                        (px, py)
                        for py in range(gy1, gy2 + 1, step)
                        for px in range(gx1, gx2 + 1, step)
                    ]
                    while time.time() < skip_deadline:
                        for px, py in grid_points:
                            self.device.tap(px, py, max(120, self.click_ms))
                            time.sleep(0.1)
                            try:
                                screen = self._shot()
                            except Exception:
                                break
                            again, _, _ = self._match(screen, self.skip_template)
                            if again < 0.8:
                                skipped = True
                                break
                            if time.time() >= skip_deadline:
                                break
                        if skipped:
                            break
                        time.sleep(0.2)
                    if not skipped:
                        self.log("跳过按钮仍在，等待战斗自然结束")
                    break
        else:
            time.sleep(2.5)
            self.device.tap(self.skip_button[0], self.skip_button[1], self.click_ms)
            self.log("点击跳过战斗固定点 (%d,%d)" % self.skip_button)
            skipped = True
        if not skipped:
            self.log("没有点掉跳过按钮，等待战斗自然结束")

        deadline = time.time() + self.battle_timeout
        while time.time() < deadline:
            time.sleep(1.0)
            screen = self._shot()
            ok, score = self._is_board(screen)
            if ok:
                return True
            # Victory/defeat screen: tap the bottom "点击屏幕继续".
            self.device.tap(self.continue_button[0], self.continue_button[1], self.click_ms)
        return False

    def run(self):
        self.log("=" * 60)
        self.log("问鼎自动挑战")
        self.log("日志: %s" % self.logfile)
        self.device.connect()
        self._require_manual_page()
        screen = self._ensure_board("启动")
        if screen is None:
            raise RuntimeError("无法识别问鼎页面。请先手动打开：论剑 → 问鼎，再重新开始")

        start = time.time()
        reason = ""
        while True:
            if self.max_minutes > 0 and (time.time() - start) / 60.0 > self.max_minutes:
                reason = "达到最长运行时间"
                break
            if self.max_challenges > 0 and self.challenges >= self.max_challenges:
                reason = "达到挑战次数 %d" % self.max_challenges
                break

            screen = self._ensure_board("挑战前")
            if screen is None:
                reason = "无法恢复问鼎页面"
                break

            result = self._challenge_once()
            if result == "bought":
                if self.max_buys > 0 and self.buys >= self.max_buys:
                    reason = "达到购买次数上限 %d" % self.max_buys
                    break
                self.log("购买次数后继续挑战")
                continue
            if not result:
                if self.buy_attempts and self.buys < self.max_buys:
                    screen = self._buy()
                    if screen is None:
                        reason = "购买次数后无法恢复页面"
                        break
                    continue
                reason = "挑战未完成且未购买次数"
                break

            self.challenges += 1
            self.log("挑战进度: %d 次" % self.challenges)

        if self.claim_rewards and self.challenges > 0:
            self.log("挑战结束，统一领取问鼎奖励")
            board = self._ensure_board("统一领奖前", screens=4)
            if board is not None:
                self._claim_rewards()
            else:
                self.log("统一领奖前无法回到问鼎页面，跳过领奖")

        self.log("-" * 60)
        if reason:
            self.log("停止：%s" % reason)
        self.log("结束：挑战 %d 次，购买 %d 次，用时 %.1f 分钟" % (
            self.challenges, self.buys, (time.time() - start) / 60.0
        ))
        return {"challenges": self.challenges, "buys": self.buys, "stopped": reason}


def main():
    parser = argparse.ArgumentParser(description="秦时明月·问鼎自动挑战")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--max-challenges", type=int, default=None)
    parser.add_argument("--max-buys", type=int, default=None)
    parser.add_argument("--no-buy", action="store_true")
    parser.add_argument("--no-claim", action="store_true")
    parser.add_argument("--serial", default=None)
    args = parser.parse_args()

    try:
        from bot.config_migrate import migrate_config
        migrate_config(Path(__file__).resolve().parent)
    except Exception as exc:
        print("配置迁移失败（继续使用原配置）: %s" % exc)

    cfg = Config(args.config)
    if args.max_challenges is not None:
        cfg.data.setdefault("wending", {})["max_challenges"] = args.max_challenges
    if args.max_buys is not None:
        cfg.data.setdefault("wending", {})["max_buys"] = args.max_buys
    if args.no_buy:
        cfg.data.setdefault("wending", {})["buy_attempts"] = False
    if args.no_claim:
        cfg.data.setdefault("wending", {})["claim_rewards"] = False
    if args.serial:
        cfg.data.setdefault("device", {})["serial"] = normalize_serial(args.serial)

    bot = WendingBot(cfg)
    try:
        bot.run()
    except KeyboardInterrupt:
        print("\n用户中断")
        return 130
    except Exception as exc:
        print("\n[错误] %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
