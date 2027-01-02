# -*- coding: utf-8 -*-
"""魂道自动挑战：选择 5 个目标中战力最低的，结算后返回继续。

现场经常在连续挑战几次后出现加载/弹窗，导致技能读不到而中断。
这里所有关键步骤都带重试：
- 截图失败自动 re-adb
- 战力分区域重读，允许 3/5 个目标成功
- 结算等待更久，必要时按返回键关弹窗
- 页面无法恢复时保存截图并干净停止，不抛异常刷屏
"""
from __future__ import print_function

import argparse
import sys
import time
from datetime import datetime

import cv2

from bot.config import Config
from bot.adb_serial import normalize_serial
from bot.device import AdbDevice
from bot.digits import PowerReader
from bot.treasure import build_logger
from bot.vision import imread_unicode, imwrite_unicode


class SoulRoadBot(object):
    def __init__(self, cfg, device=None):
        self.cfg = cfg
        self.device = device or AdbDevice(
            cfg.get("device.adb", "auto"),
            cfg.get("device.serial", "127.0.0.1:16416"),
            connect=bool(cfg.get("device.connect", True)),
        )
        self.regions = [tuple(int(v) for v in r) for r in cfg.get("soul_road.power_regions", [])]
        self.buttons = [tuple(int(v) for v in r) for r in cfg.get("soul_road.challenge_buttons", [])]
        if len(self.regions) != 5 or len(self.buttons) != 5:
            raise RuntimeError("soul_road.power_regions / challenge_buttons 必须各配置 5 个")
        self.reader = PowerReader()
        self.guard = imread_unicode(cfg.resolve(cfg.get("soul_road.guard")))
        self.return_button = imread_unicode(cfg.resolve(cfg.get("soul_road.return_button")))
        self.exit_cancel = imread_unicode(cfg.resolve(cfg.get("soul_road.exit_cancel", "assets/templates/exit_cancel.png")))
        self.guard_threshold = float(cfg.get("soul_road.guard_threshold", 0.85))
        self.return_threshold = float(cfg.get("soul_road.return_threshold", 0.85))
        self.exit_threshold = float(cfg.get("soul_road.exit_cancel_threshold", 0.85))
        self.max_challenges = int(cfg.get("soul_road.max_challenges", 0))
        self.max_minutes = float(cfg.get("soul_road.max_runtime_minutes", 60))
        self.max_power = float(cfg.get("soul_road.max_power", 0))
        self.free_refreshes = int(cfg.get("soul_road.free_refreshes", 5))
        self.free_refreshes_left = self.free_refreshes
        self.refresh_button = tuple(int(v) for v in cfg.get("soul_road.refresh_button", [1100, 2000]))
        self.refresh_wait = float(cfg.get("soul_road.refresh_wait", 1.2))
        self.click_ms = int(cfg.get("soul_road.click_ms", 80))
        self.result_timeout = float(cfg.get("soul_road.result_timeout", 15.0))
        self.return_wait = float(cfg.get("soul_road.return_wait", 1.2))
        self.claim_enabled = bool(cfg.get("soul_road.claim_rewards", True))
        self.claim_button = tuple(int(v) for v in cfg.get("soul_road.claim_button", [885, 2150]))
        raw_buttons = cfg.get("soul_road.claim_buttons", [])
        self.claim_buttons = [tuple(int(v) for v in p) for p in raw_buttons] if raw_buttons else [self.claim_button]
        self.claim_region = tuple(int(v) for v in cfg.get("soul_road.claim_region", [780, 2050, 1010, 2250]))
        self.claim_max = max(1, int(cfg.get("soul_road.claim_max", 30)))
        self.claim_wait = float(cfg.get("soul_road.claim_wait", 0.7))
        self.claim_settle = float(cfg.get("soul_road.claim_settle", 3.0))
        self.claim_template = None
        claim_tpl = str(cfg.get("soul_road.claim_template", "") or "").strip()
        if claim_tpl:
            p = cfg.resolve(claim_tpl)
            if p.exists():
                self.claim_template = imread_unicode(p)
        self.claim_threshold = float(cfg.get("soul_road.claim_threshold", 0.85))
        self.claim_confirm = None
        confirm_tpl = str(cfg.get("soul_road.claim_confirm_template", "") or "").strip()
        if confirm_tpl:
            cp = cfg.resolve(confirm_tpl)
            if cp.exists():
                self.claim_confirm = imread_unicode(cp)
        self.claim_confirm_threshold = float(cfg.get("soul_road.claim_confirm_threshold", 0.85))
        self.claim_done = None
        done_tpl = str(cfg.get("soul_road.claim_done_template", "") or "").strip()
        if done_tpl:
            dp = cfg.resolve(done_tpl)
            if dp.exists():
                self.claim_done = imread_unicode(dp)
        self.claim_done_threshold = float(cfg.get("soul_road.claim_done_threshold", 0.85))
        self.read_retries = max(1, int(cfg.get("soul_road.read_retries", 4)))
        self.read_consensus = max(1, int(cfg.get("soul_road.read_consensus", 2)))
        self.min_valid_targets = max(1, min(5, int(cfg.get("soul_road.min_valid_targets", 3))))
        self.recovery_attempts = max(1, int(cfg.get("soul_road.recovery_attempts", 5)))
        self.recovery_wait = float(cfg.get("soul_road.recovery_wait", 1.5))
        self.challenge_retries = max(1, int(cfg.get("soul_road.challenge_retries", 2)))

        log_dir = cfg.resolve(cfg.get("paths.logs", "logs"))
        self.logger, self.logfile = build_logger(log_dir)
        self.shot_dir = log_dir
        self.challenges = 0
        self.last_screen = None

    def log(self, msg):
        self.logger.info(msg)

    def _match(self, screen, template):
        res = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        h, w = template.shape[:2]
        return float(score), loc[0] + w // 2, loc[1] + h // 2

    def _screenshot(self, retries=3):
        last = None
        for attempt in range(max(1, retries)):
            try:
                screen = self.device.screenshot()
                self.last_screen = screen
                return screen
            except Exception as exc:
                last = exc
                self.log("截图失败 (%d/%d): %s" % (attempt + 1, retries, exc))
                try:
                    self.device.reconnect()
                except Exception as reconnect_exc:
                    self.log("ADB 重连失败: %s" % reconnect_exc)
                time.sleep(1.0 + attempt * 0.5)
        raise RuntimeError("连续截图失败: %s" % last)

    @staticmethod
    def _consensus(samples, need):
        """Pick a stable power value from several frame reads."""
        if not samples:
            return None
        buckets = {}
        for value in samples:
            key = round(float(value), 2)
            buckets[key] = buckets.get(key, 0) + 1
        key, count = max(buckets.items(), key=lambda item: item[1])
        # One valid frame is still better than stopping; only reject when
        # several frames produced conflicting values.
        if count < need and len(samples) > 1:
            return None
        # Average only values from the winning bucket (handles tiny rounding).
        near = [v for v in samples if abs(float(v) - key) <= max(1.0, key * 0.002)]
        return sum(near) / float(len(near))

    def _read_power_value(self, screen, region):
        """Try the tuned region, then small paddings to survive clipping."""
        x1, y1, x2, y2 = region
        # Power labels grow wider with large 万 values (e.g. 5377.7万) and
        # card positions can shift slightly between seasons.  Search a
        # horizontal halo; PowerReader drops the leading flame icon itself.
        # Longer values such as 9064.2万 extend well beyond the nominal box;
        # allowing 96/128 px still avoids dragging in the adjacent HUD.
        for pad in (0, 8, 24, 48, 64, 96, 128):
            r = (max(0, x1 - pad), max(0, y1 - 6), x2 + pad, y2 + 6)
            try:
                result = self.reader.read(screen, r)
            except Exception:
                result = None
            if result and result[0] and result[0] > 0:
                return result[0]
        return None

    def _read_powers(self, screen, retries=None):
        """Read 5 power labels over several frames and keep a consensus.

        A single misread (especially 3 vs 8 or 亿 vs 万) used to be accepted
        permanently. Now each target needs the same value in multiple frames.
        """
        retries = self.read_retries if retries is None else max(1, retries)
        samples = [[] for _ in range(5)]
        current = screen
        for attempt in range(retries):
            for i in range(5):
                value = self._read_power_value(current, self.regions[i])
                if value:
                    samples[i].append(value)
            if attempt + 1 < retries:
                time.sleep(0.18)
                try:
                    current = self._screenshot(retries=1)
                except Exception:
                    pass

        need = min(self.read_consensus, retries)
        values = [self._consensus(s, need) for s in samples]
        missing = [i + 1 for i, v in enumerate(values) if v is None]
        if missing:
            self.log("目标 %s 战力读取不一致/失败（本轮继续用其他目标）" %
                     ",".join(str(i) for i in missing))
        return values

    def _valid_count(self, values):
        return sum(1 for v in values if v is not None)

    def _board_values(self, screen):
        score, _, _ = self._match(screen, self.guard)
        if score < self.guard_threshold:
            return None
        values = self._read_powers(screen)
        if self._valid_count(values) < self.min_valid_targets:
            return None
        return values

    def _find_return(self, screen):
        return self._match(screen, self.return_button)

    def _click_return(self, x, y, score):
        self.log("战斗结束，点击“返回” (%d,%d) score=%.3f" % (x, y, score))
        self.device.tap(x, y, self.click_ms)
        time.sleep(self.return_wait)

    def _handle_exit_dialog(self, screen):
        """The Android back key can open the game's exit dialog. Cancel it."""
        score, x, y = self._match(screen, self.exit_cancel)
        if score >= self.exit_threshold:
            self.log("检测到“退出游戏”确认框，点击“取消” (%d,%d) score=%.3f" % (x, y, score))
            self.device.tap(x, y, self.click_ms)
            time.sleep(1.0)
            return True
        return False

    def _wait_return(self, before_values=None):
        """Wait for the result popup; tolerate loading and one stray popup."""
        deadline = time.time() + self.result_timeout
        while time.time() < deadline:
            try:
                screen = self._screenshot()
            except Exception as exc:
                self.log("结算时截图失败: %s" % exc)
                time.sleep(1.0)
                continue
            score, x, y = self._find_return(screen)
            if score >= self.return_threshold:
                self._click_return(x, y, score)
                return True
            if self._handle_exit_dialog(screen):
                return False
            # Sometimes the popup is skipped automatically and the board is
            # already back. Only count it if the opponents actually changed.
            values = self._board_values(screen)
            if values is not None:
                if before_values is None:
                    return True
                old = [v for v in before_values if v is not None]
                new = [v for v in values if v is not None]
                if old and new and old != new:
                    self.log("结算已自动返回，对手已刷新")
                    return True
            time.sleep(0.5)

        # Never send a blind Android back key here. On the soul-road page it
        # can open the game's exit dialog and drop the account back to town.
        self.log("等待结算超时，停止本次运行（不再按返回键，避免退出到主城）")
        return False

    def _ensure_board(self, context, allow_back=True):
        """Recover the 5-target page after loading/modal; return (screen, values)."""
        saw_exit = False
        for attempt in range(1, self.recovery_attempts + 1):
            try:
                screen = self._screenshot()
            except Exception as exc:
                self.log("恢复页面截图失败 (%d/%d): %s" % (attempt, self.recovery_attempts, exc))
                time.sleep(self.recovery_wait)
                continue

            score, x, y = self._find_return(screen)
            if score >= self.return_threshold:
                self._click_return(x, y, score)
                time.sleep(self.recovery_wait)
                continue

            if self._handle_exit_dialog(screen):
                # 取消退出后通常已经回到主城，不能再按返回键，否则只会再次弹退出。
                saw_exit = True
                self.log("已取消“退出游戏”，当前不在魂道页面")
                time.sleep(self.recovery_wait)
                continue

            values = self._board_values(screen)
            if values is not None:
                return screen, values

            guard_score, _, _ = self._match(screen, self.guard)
            if guard_score >= self.guard_threshold:
                self.log("页面已识别，但战力读取失败（%s，%d/%d），等待重试"
                         % (context, attempt, self.recovery_attempts))
            else:
                self.log("页面未就绪（%s，%d/%d），等待或关闭弹窗"
                         % (context, attempt, self.recovery_attempts))
            # Do not use Android back here: it can leave the soul-road page
            # and return to the main city. Wait for the board instead.
            time.sleep(self.recovery_wait)
        return None, None

    def _require_manual_page(self):
        """Read-only preflight: refuse to start unless 魂道 is already visible.

        No click, Back key, swipe or page return happens before this check
        succeeds. The in-task recovery logic below still handles transient
        result/return dialogs after the user has positioned the page.
        """
        deadline = time.time() + 1.5
        screen = None
        score = 0.0
        while True:
            screen = self._screenshot()
            score, _, _ = self._match(screen, self.guard)
            if score >= self.guard_threshold:
                return screen
            if time.time() >= deadline:
                break
            time.sleep(0.4)
        self._save_failure(screen, "manual_page")
        raise RuntimeError(
            "当前不在魂道页面（guard=%.3f）。请先在游戏中手动进入魂道挑战页面（5 个对手），"
            "再点击开始；本工具不会自动导航。" % score)

    def _save_failure(self, screen, tag):
        if screen is None:
            return ""
        path = self.shot_dir / ("soul_fail_%s_%s.png" % (datetime.now().strftime("%Y%m%d_%H%M%S"), tag))
        try:
            imwrite_unicode(str(path), screen)
            self.log("已保存现场截图: %s" % path)
            return str(path)
        except Exception as exc:
            self.log("保存现场截图失败: %s" % exc)
            return ""

    def _refresh_opponents(self):
        x, y = self.refresh_button
        self.log("高于最高战力，点击刷新对手 (%d,%d)" % (x, y))
        self.device.tap(x, y, self.click_ms)
        time.sleep(self.refresh_wait)
        self.free_refreshes_left = max(0, self.free_refreshes_left - 1)
        self.log("免费刷新剩余: %d" % self.free_refreshes_left)
        screen = self._screenshot()
        return screen

    def _match_region(self, screen, template, region):
        x1, y1, x2, y2 = region
        h, w = screen.shape[:2]
        x1, x2 = max(0, x1), min(w, x2)
        y1, y2 = max(0, y1), min(h, y2)
        crop = screen[y1:y2, x1:x2]
        if crop.size == 0 or crop.shape[0] < template.shape[0] or crop.shape[1] < template.shape[1]:
            return 0.0, self.claim_button[0], self.claim_button[1]
        res = cv2.matchTemplate(crop, template, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        th, tw = template.shape[:2]
        return float(score), x1 + loc[0] + tw // 2, y1 + loc[1] + th // 2

    def _claim_signature(self, screen):
        x1, y1, x2, y2 = self.claim_region
        h, w = screen.shape[:2]
        crop = screen[max(0, y1):min(h, y2), max(0, x1):min(w, x2)]
        return crop.tobytes()

    def _claim_rewards(self, screen, context="挑战后"):
        """领完右下角连胜奖励；没有可领取项时停止。"""
        if not self.claim_enabled:
            return screen
        claimed = 0
        all_done = False
        for round_no in range(1, self.claim_max + 1):
            changed = False
            if self.claim_done is not None:
                h, w = screen.shape[:2]
                dscore, _, _ = self._match_region(screen, self.claim_done, (0, 0, w, h))
                if dscore >= self.claim_done_threshold:
                    self.log("检测到“已领取”，连胜奖励已领完")
                    all_done = True
                    break
            for x, y in self.claim_buttons:
                if self.claim_template is not None:
                    score, _, _ = self._match_region(screen, self.claim_template, self.claim_region)
                    if score < self.claim_threshold:
                        continue
                before = self._claim_signature(screen)
                self.device.tap(x, y, self.click_ms)
                time.sleep(self.claim_wait)
                try:
                    screen = self._screenshot(retries=1)
                except Exception as exc:
                    self.log("领取奖励后截图失败: %s" % exc)
                    continue
                # 领取后会弹出“奖励”面板，必须点“确认”才真正到账。
                if self.claim_confirm is not None:
                    h, w = screen.shape[:2]
                    cscore, cx, cy = self._match_region(screen, self.claim_confirm, (0, 0, w, h))
                    if cscore >= self.claim_confirm_threshold:
                        self.log("领取弹窗确认 (%d,%d) score=%.3f" % (cx, cy, cscore))
                        self.device.tap(cx, cy, self.click_ms)
                        time.sleep(self.claim_wait)
                        try:
                            screen = self._screenshot(retries=1)
                        except Exception:
                            pass
                if self.claim_done is not None:
                    h, w = screen.shape[:2]
                    dscore, _, _ = self._match_region(screen, self.claim_done, (0, 0, w, h))
                    if dscore >= self.claim_done_threshold:
                        self.log("检测到“已领取”，连胜奖励已领完")
                        all_done = True
                        break
                after = self._claim_signature(screen)
                if after != before:
                    claimed += 1
                    changed = True
                    self.log("%s领取连胜奖励 (%d,%d)" % (context, x, y))
            if all_done:
                break
            if not changed:
                break
        if claimed:
            self.log("连胜奖励已领取 %d 次" % claimed)
            # Wait out the reward animation before reading the board again.
            time.sleep(self.claim_settle)
            try:
                screen = self._screenshot(retries=1)
            except Exception:
                pass
        return screen

    def _challenge(self, index, before_values):
        for attempt in range(1, self.challenge_retries + 1):
            x, y = self.buttons[index]
            self.log("点击目标%d挑战 (%d,%d)%s" % (
                index + 1, x, y, "" if attempt == 1 else " 第%d次尝试" % attempt
            ))
            self.device.tap(x, y, self.click_ms)
            if self._wait_return(before_values):
                return True
            self.log("第%d次挑战没有确认到结算，检查页面" % attempt)
            board = self._ensure_board("挑战后", allow_back=False)
            if board[0] is not None:
                old = [v for v in before_values if v is not None]
                new = [v for v in board[1] if v is not None]
                if old and new and old != new:
                    return True
                # Same board: the tap probably did not register, retry once.
                continue
            return False
        return False

    def run(self, dry_run=False):
        self.log("=" * 60)
        self.log("魂道自动挑战")
        self.log("日志: %s" % self.logfile)
        self.device.connect()
        self._require_manual_page()
        screen, values = self._ensure_board("启动")
        if screen is None:
            raise RuntimeError("无法识别魂道页面，请确认已进入主城→擂台→狩魂→魂道")

        start = time.time()
        stopped_reason = ""
        while True:
            if self.max_minutes > 0 and (time.time() - start) / 60.0 > self.max_minutes:
                stopped_reason = "达到最长运行时间 %.1f 分钟" % self.max_minutes
                break
            if self.max_challenges > 0 and self.challenges >= self.max_challenges:
                stopped_reason = "达到挑战次数 %d" % self.max_challenges
                break

            if values is None or self._valid_count(values) < self.min_valid_targets:
                screen, values = self._ensure_board("重新读取战力")
                if screen is None:
                    stopped_reason = "连续无法读取战力，可能挑战次数已用完或出现弹窗"
                    self._save_failure(self.last_screen, "read")
                    break

            valid_indexes = [i for i, v in enumerate(values) if v is not None]
            index = min(valid_indexes, key=lambda i: values[i])
            desc = ", ".join(
                "目标%d=%s" % (i + 1, self._fmt(v)) if v is not None else "目标%d=?" % (i + 1)
                for i, v in enumerate(values)
            )
            self.log("战力: %s（有效 %d/5）" % (desc, len(valid_indexes)))

            if self.max_power > 0 and values[index] > self.max_power * 1e8:
                if self.free_refreshes_left > 0:
                    self.log(
                        "最低战力 %s 高于最高战力 %.1f亿，准备刷新（剩余 %d 次）"
                        % (self._fmt(values[index]), self.max_power, self.free_refreshes_left)
                    )
                    if dry_run:
                        self.log("DRY-RUN: 不刷新。")
                        break
                    screen = self._refresh_opponents()
                    screen, values = self._ensure_board("刷新后")
                    if screen is None:
                        stopped_reason = "刷新后无法恢复页面"
                        self._save_failure(self.last_screen, "refresh")
                        break
                    continue
                self.log("免费刷新已用完，强行挑战最低战力 %s" % self._fmt(values[index]))

            self.log("选择目标%d（最低 %s）" % (index + 1, self._fmt(values[index])))
            if dry_run:
                self.log("DRY-RUN: 不点击。")
                break

            if not self._challenge(index, values):
                stopped_reason = "挑战后无结算，可能狩魂次数已用完"
                self._save_failure(self.last_screen, "challenge")
                break

            self.challenges += 1
            self.log("挑战进度: %d 次" % self.challenges)
            screen, values = self._ensure_board("结算后")
            if screen is None:
                stopped_reason = "结算后无法恢复魂道页面"
                self._save_failure(self.last_screen, "after_return")
                break

        if self.claim_enabled and self.challenges > 0 and not dry_run:
            self.log("挑战结束，统一领取魂道奖励")
            board_screen, board_values = self._ensure_board("统一领奖前", allow_back=False)
            if board_screen is not None:
                self._claim_rewards(board_screen, "统一领奖")
            else:
                self.log("统一领奖前无法回到魂道页面，跳过领奖")

        self.log("-" * 60)
        if stopped_reason:
            self.log("停止：%s" % stopped_reason)
        self.log("结束：挑战 %d 次，用时 %.1f 分钟" % (self.challenges, (time.time() - start) / 60.0))
        return {"challenges": self.challenges, "stopped": stopped_reason}

    @staticmethod
    def _fmt(value):
        if value >= 1e8:
            return "%.1f亿" % (value / 1e8)
        if value >= 1e4:
            return "%.0f万" % (value / 1e4)
        return "%.0f" % value


def main():
    parser = argparse.ArgumentParser(description="秦时明月·魂道自动挑战")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--dry-run", action="store_true", help="只读取战力，不挑战")
    parser.add_argument("--max-challenges", type=int, default=None)
    parser.add_argument("--max-runtime-minutes", type=float, default=None)
    parser.add_argument("--max-power", type=float, default=None, help="最高战力（亿），例如 3.5；0=不限")
    parser.add_argument("--free-refreshes", type=int, default=None)
    parser.add_argument("--serial", default=None, help="ADB 地址，例如 127.0.0.1:16416")
    args = parser.parse_args()

    try:
        from pathlib import Path
        from bot.config_migrate import migrate_config
        migrate_config(Path(__file__).resolve().parent)
    except Exception as exc:
        print("配置迁移失败（继续使用原配置）: %s" % exc)

    cfg = Config(args.config)
    if args.max_challenges is not None:
        cfg.data.setdefault("soul_road", {})["max_challenges"] = args.max_challenges
    if args.max_runtime_minutes is not None:
        cfg.data.setdefault("soul_road", {})["max_runtime_minutes"] = args.max_runtime_minutes
    if args.max_power is not None:
        cfg.data.setdefault("soul_road", {})["max_power"] = args.max_power
    if args.free_refreshes is not None:
        cfg.data.setdefault("soul_road", {})["free_refreshes"] = args.free_refreshes
    if args.serial:
        cfg.data.setdefault("device", {})["serial"] = normalize_serial(args.serial)

    bot = SoulRoadBot(cfg)
    try:
        bot.run(dry_run=args.dry_run)
    except KeyboardInterrupt:
        print("\n用户中断")
        return 130
    except Exception as exc:
        print("\n[错误] %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
