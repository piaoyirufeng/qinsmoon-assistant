# -*- coding: utf-8 -*-
from __future__ import print_function

import hashlib
import logging
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2

from .digits import DigitReader
from .recognition import Recognition


def build_logger(log_dir):
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    logfile = log_dir / ("run_%s.log" % datetime.now().strftime("%Y%m%d_%H%M%S"))
    logger = logging.getLogger("qinsmoon_treasure")
    logger.setLevel(logging.INFO)
    logger.handlers[:] = []
    fmt = logging.Formatter("%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    fh = logging.FileHandler(str(logfile), encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(sh)
    logger.addHandler(fh)
    return logger, logfile


class TreasureBot(object):
    def __init__(self, cfg, device, vision, live=False):
        self.cfg = cfg
        self.device = device
        self.vision = vision
        self.live = bool(live)
        self.click_ms = int(cfg.get("behavior.click_ms", 80))
        self.wait_click = float(cfg.get("behavior.wait_after_click", 0.20))
        self.wait_confirm = float(cfg.get("behavior.wait_after_confirm", 0.20))
        self.wait_refresh = float(cfg.get("behavior.wait_after_refresh", 0.10))
        self.poll_interval = float(cfg.get("behavior.poll_interval", 0.12))
        self.confirm_timeout = float(cfg.get("behavior.confirm_timeout", 1.2))
        self.confirm_click_delay = float(cfg.get("behavior.confirm_click_delay", 0.10))
        self.exchange_timeout = float(cfg.get("behavior.exchange_timeout", 1.2))
        self.refresh_timeout = float(cfg.get("behavior.refresh_timeout", 1.5))
        self.max_exchanges = int(cfg.get("behavior.max_exchanges", 0))
        self.max_refreshes = int(cfg.get("behavior.max_refreshes", 2000))
        self.max_minutes = float(cfg.get("behavior.max_runtime_minutes", 180))
        self.target_contribution = int(cfg.get("behavior.target_contribution", 0))
        self.contribution_check_interval = max(
            1, int(cfg.get("behavior.contribution_check_interval", 10) or 10))
        self.contribution_near_target = max(
            0, int(cfg.get("behavior.contribution_near_target", 500) or 500))
        self.contribution_checks_since = 0
        self.max_contribution_read_failures = int(cfg.get("behavior.max_contribution_read_failures", 3))
        self.contribution = None
        self.contribution_read_failures = 0
        self.rec = Recognition(cfg)
        self.digit_reader = None
        if self.target_contribution > 0:
            region = cfg.get("screen.contribution_region", [950, 590, 1330, 665])
            self.digit_reader = DigitReader(region)
        self.max_slot_attempts = int(cfg.get("behavior.max_slot_attempts", 2))
        self.max_exchange_failures = int(cfg.get("behavior.max_exchange_failures", 3))
        self.max_refresh_failures = int(cfg.get("behavior.max_refresh_failures", 2))
        self.fast_mode = bool(cfg.get("behavior.fast_mode", False))
        if self.fast_mode:
            # Aggressive but still waits for the game's click/confirm animation.
            self.poll_interval = min(self.poll_interval, 0.06)
            self.wait_click = min(self.wait_click, 0.10)
            self.wait_confirm = min(self.wait_confirm, 0.10)
            self.wait_refresh = min(self.wait_refresh, 0.10)
            self.confirm_timeout = min(self.confirm_timeout, 0.8)
            self.confirm_click_delay = min(self.confirm_click_delay, 0.03)
            self.exchange_timeout = min(self.exchange_timeout, 0.8)
            self.refresh_timeout = min(self.refresh_timeout, 1.5)
            self.max_slot_attempts = min(self.max_slot_attempts, 1)
            self.max_refresh_failures = max(self.max_refresh_failures, 3)
        self.save_debug = bool(cfg.get("behavior.save_debug_screenshots", False))
        self.keep_debug_runs = int(cfg.get("behavior.debug_screenshot_keep_runs", 3))
        self.unknown_seen = set()
        self.last_screen = None

        log_dir = cfg.resolve(cfg.get("paths.logs", "logs"))
        self.logger, self.logfile = build_logger(log_dir)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.shot_dir = log_dir / ("shots_%s" % stamp)
        self._cleanup_debug_shots(log_dir)
        if self.save_debug:
            self.shot_dir.mkdir(parents=True, exist_ok=True)
        self.unknown_dir = log_dir / "unknown_fragments"
        self.unknown_dir.mkdir(parents=True, exist_ok=True)
        self.shot_seq = 0

    def log(self, msg):
        self.logger.info(msg)

    def _cleanup_debug_shots(self, log_dir):
        """Keep only the newest N debug screenshot folders."""
        if self.keep_debug_runs <= 0:
            return
        shots = sorted(
            [p for p in Path(log_dir).glob("shots_*") if p.is_dir()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in shots[self.keep_debug_runs:]:
            try:
                shutil.rmtree(str(old))
                self.log("清理旧截图目录: %s" % old.name)
            except Exception as exc:
                self.log("清理旧截图失败 %s: %s" % (old.name, exc))

    def save_shot(self, screen, label, targets=None, page_score=0.0):
        if not self.save_debug:
            return
        self.shot_seq += 1
        name = "%03d_%s.png" % (self.shot_seq, label)
        try:
            if targets is not None:
                im = self.vision.annotate(screen, targets, True, page_score)
                im.save(str(self.shot_dir / name))
            else:
                from .vision import imwrite_unicode
                imwrite_unicode(self.shot_dir / name, screen)
        except Exception as exc:
            self.log("保存截图失败: %s" % exc)

    def _capture_unknown(self, screen):
        """Save unknown top icons when the bottom target is 元宝.

        This is for a fragment that has no template yet.  It never clicks or
        guesses the equipment name; the saved crop can be added as a template.
        """
        try:
            found_tops = {t.column for t in self.vision.find_top_targets(screen)}
            bottoms = self.vision.find_bottom_targets(screen)
        except Exception:
            return
        for col, cx in enumerate(self.vision.columns):
            if col in found_tops:
                continue
            bottom = bottoms.get(col)
            if bottom is None or bottom.name != "元宝":
                continue
            y = self.vision.top_y
            crop = screen[y - 70:y + 70, cx - 70:cx + 70]
            if crop.size == 0:
                continue
            digest = hashlib.md5(crop.tobytes()).hexdigest()[:12]
            if digest in self.unknown_seen:
                continue
            self.unknown_seen.add(digest)
            path = self.unknown_dir / ("unknown_%s.png" % digest)
            try:
                from .vision import imwrite_unicode
                imwrite_unicode(path, crop)
                self.log("发现未收录的上方碎片，已保存: %s" % path)
            except Exception as exc:
                self.log("保存未收录碎片失败: %s" % exc)

    def _require_page(self, screen):
        ok, score = self.vision.has_page_guard(screen)
        if not ok:
            raise RuntimeError(
                "当前不在“禁地寻宝”或对应的季节集市页面（page_guard=%.3f）。"
                "请先在游戏中手动打开对应活动页面，再点击开始；本工具不会自动导航或滑动活动标签。"
                % score
            )
        return score

    def _read_contribution(self, screen):
        if self.target_contribution <= 0 or self.digit_reader is None:
            return None
        value = self.digit_reader.read(screen)
        if value is None:
            self.contribution_read_failures += 1
            self.log(
                "读取贡献值失败 (%d/%d)"
                % (self.contribution_read_failures, self.max_contribution_read_failures)
            )
            if self.contribution_read_failures >= self.max_contribution_read_failures:
                raise RuntimeError(
                    "连续 %d 次无法读取“当前贡献值”，已自动停止。"
                    "请检查游戏是否仍在禁地寻宝页面，或重新截取贡献数字区域。"
                    % self.max_contribution_read_failures
                )
            return None
        self.contribution_read_failures = 0
        self.contribution = value
        self.log("当前贡献值: %d / 目标 %d" % (value, self.target_contribution))
        return value

    def _maybe_read_contribution(self, screen):
        """Read contribution on a cadence, switching to every operation near target."""
        if self.target_contribution <= 0:
            return None
        self.contribution_checks_since += 1
        interval = self.contribution_check_interval
        if (self.contribution is not None
                and self.target_contribution - self.contribution <= self.contribution_near_target):
            interval = 1
        if self.contribution_checks_since < interval:
            return None
        value = self._read_contribution(screen)
        if value is not None:
            self.contribution_checks_since = 0
        return value

    def _target_reached(self):
        return (
            self.target_contribution > 0
            and self.contribution is not None
            and self.contribution >= self.target_contribution
        )

    @staticmethod
    def _board_signature(screen):
        """Coarse fingerprint of the board, used to detect a refresh that did nothing."""
        crop = screen[700:1900, 100:1320]
        small = cv2.resize(crop, (64, 64), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        return hashlib.md5(gray.tobytes()).hexdigest()

    def _poll_confirm(self, timeout):
        deadline = time.time() + max(0.0, timeout)
        last = None
        while True:
            last = self.device.screenshot()
            confirm = self.vision.find_confirm(last)
            if confirm is not None:
                return last, confirm
            if time.time() >= deadline:
                return last, None
            time.sleep(self.poll_interval)

    def _dismiss_reward_popup(self, screen=None, allow_ocr=True):
        """Close the 恭喜/确认 reward dialog even if its template missed.

        When the template already found and clicked the dialog, skip the
        expensive Windows OCR path; only the template check is needed.
        """
        deadline = time.time() + max(1.0, self.exchange_timeout + 1.5)
        ocr_checked = False
        while time.time() < deadline:
            if screen is None:
                screen = self.device.screenshot()
            confirm = self.vision.find_confirm(screen)
            if confirm is None:
                if not allow_ocr or ocr_checked:
                    return screen
                # One OCR attempt only.  Repeated OCR here made a failed
                # exchange look frozen for several seconds.
                kind, _ = self.rec.popup_kind(screen)
                ocr_checked = True
                if kind != "reward":
                    return screen
            if confirm is not None:
                x, y = confirm.x, confirm.y
            else:
                x, y = 720, 1745
            self.log("  检测到奖励确认弹窗，关闭后再继续")
            self.device.tap(x, y, self.click_ms)
            time.sleep(max(0.25, self.wait_confirm))
            screen = self.device.screenshot()
        self.log("  奖励弹窗仍未关闭，保存现场")
        self.save_shot(screen, "reward_popup_stuck")
        return screen

    def _poll_exchanged(self, column, timeout):
        deadline = time.time() + max(0.0, timeout)
        last = None
        while True:
            last = self.device.screenshot()
            if not self.vision.button_is_orange(last, column):
                return last, True
            if time.time() >= deadline:
                return last, False
            time.sleep(self.poll_interval)

    def _exchange_trade(self, screen, trade):
        """Click the bottom '换' under yuanbao and the confirm dialog."""
        # Consecutive trades reuse the previous board screenshot. Take a
        # fresh frame so the 元宝 safety guard sees the current top row.
        try:
            screen = self.device.screenshot()
        except Exception:
            pass
        col_x = self.vision.columns[trade.column]
        target_name = trade.bottom_name or ("任意" if trade.rule == "any" else "元宝")
        label = trade.label or ("%s->%s" % (trade.name, target_name))
        is_color_trade = str(trade.key or "").startswith("color_")
        # Verify the current upper item against the expected trade.  This
        # catches a stale batch/trade list before it can spend 元宝 on a
        # different item such as 天灯.
        if (not is_color_trade
                and not self.vision.top_matches(screen, trade.column, trade.top_name)):
            # A refresh/exchange animation may still be settling.  Retake
            # once before rejecting a valid material/silver/design trade.
            time.sleep(0.10)
            screen = self.device.screenshot()
            if not self.vision.top_matches(screen, trade.column, trade.top_name):
                self.log("  [%s] 上排当前素材与组合不一致，拒绝点击" % label)
                return False
        if self.vision.top_is_yuanbao(screen, trade.column):
            if trade.top_name == "元宝":
                # Design artwork templates were historically mislabeled.
                # Accept an OCR-confirmed design label as a substitute, but
                # never trust a stale design_* key alone: if the column has
                # changed to 天灯/other item, reject the click.
                if (not self.vision.bottom_is_design(screen, trade.column)
                        and not self.vision.bottom_label_is_design(screen, trade.column)):
                    self.log("  [%s] 上排是元宝但下排不是机关兽设计图，拒绝兑换" % label)
                    return False
            else:
                time.sleep(0.12)
                screen = self.device.screenshot()
                if self.vision.top_is_yuanbao(screen, trade.column):
                    self.log("  [%s] 上排截图与组合不一致（元宝），跳过本列" % label)
                    return False
        if is_color_trade:
            if self.vision._is_excluded_item(screen, col_x, self.vision.top_y):
                self.log("  [%s] 上排是禁止兑换的材料，跳过" % label)
                return False
            # Use the same resolver as the initial scan.  Items such as
            # 天河霓裳 need the explicit override because their artwork hides
            # the quality cloud; sampling alone would reject a valid trade.
            current_color = (self.vision._known_top_quality(screen, col_x)
                             or self.vision._quality_color(screen, col_x, self.vision.top_y))
            if current_color != trade.top_name:
                self.log("  [%s] 兑换前颜色复核不一致（%s），跳过"
                         % (label, current_color or "未知"))
                return False
        for attempt in range(1, self.max_slot_attempts + 1):
            if not self.vision.button_is_orange(screen, trade.column):
                self.log("  [%s] 按钮已不是橙色（可能已换/不可用），跳过" % label)
                return True
            self.log("  [%s] 第%d次点击下方“换” (%d,%d)" % (label, attempt, col_x, self.vision.button_y))
            self.device.tap(col_x, self.vision.button_y, self.click_ms)
            time.sleep(self.wait_click)

            after, confirm = self._poll_confirm(self.confirm_timeout)
            reward_checked = False
            if confirm:
                self.log("  发现确认弹窗，点击“确认” (%d,%d) score=%.3f" % (confirm.x, confirm.y, confirm.score))
                if self.confirm_click_delay > 0:
                    time.sleep(self.confirm_click_delay)
                self.device.tap(confirm.x, confirm.y, self.click_ms)
                time.sleep(self.wait_confirm)
                after, exchanged = self._poll_exchanged(trade.column, self.exchange_timeout)
            else:
                self.log("  未发现确认弹窗，检查奖励弹窗/按钮状态")
                # Template matching sometimes misses the 恭喜 dialog. OCR
                # the dialog and close it before deciding whether the
                # exchange succeeded.
                # No confirmation usually means insufficient materials.
                # Do not run reward OCR on this failure path; it was the
                # main reason failed exchanges took 4-5 seconds instead of
                # about one second.  Template check is cheap and still
                # catches a known reward dialog.
                after = self._dismiss_reward_popup(after, allow_ocr=False)
                # If the button did turn gray, the success path below will
                # do a single OCR pass to close a template-missed reward
                # dialog.  On failure we return before that, so no OCR.
                reward_checked = False
                after, exchanged = self._poll_exchanged(trade.column, 0.2)
                if not exchanged:
                    # Missing materials normally shows no confirmation dialog.
                    # Do not click the same slot a second time; that extra
                    # confirmation is what makes the bot look stuck.
                    self.log("  没有确认弹窗且按钮仍为橙色，判断材料不足，不再重复点击")
                    self.save_shot(after, "exchange_no_confirm_%s" % trade.name)
                    return False

            if exchanged:
                # Never return a dimmed board with a reward dialog on top:
                # contribution OCR would read the dialog instead of the HUD.
                if not reward_checked:
                    after = self._dismiss_reward_popup(
                        after, allow_ocr=(confirm is None))
                self.last_screen = after
                self.log("  [%s] 兑换成功，该列已变为“已换”" % label)
                self.save_shot(after, "exchanged_%s" % trade.name)
                return True
            self.log("  [%s] 按钮仍是橙色，可能点击未生效" % label)
            screen = after
        self.save_shot(screen, "exchange_failed_%s" % trade.name)
        return False

    def _refresh(self, before_sig):
        x = int(self.cfg.get("screen.refresh_x", 980))
        y = int(self.cfg.get("screen.refresh_y", 2130))
        self.log("刷新一次（消耗 50 元宝，贡献 +100）")
        self.device.tap(x, y, self.click_ms)
        time.sleep(self.wait_refresh)

        deadline = time.time() + max(0.0, self.refresh_timeout)
        last = None
        stable_sig = None
        stable_count = 0
        while True:
            last = self.device.screenshot()
            ok, _ = self.vision.has_page_guard(last)
            sig = self._board_signature(last)
            if ok and sig != before_sig:
                # Wait for two identical boards; returning on the first
                # changed frame catches the refresh animation halfway and
                # makes later top-item verification falsely reject.
                if sig == stable_sig:
                    stable_count += 1
                else:
                    stable_sig = sig
                    stable_count = 1
                if stable_count >= 2:
                    return last
            else:
                stable_sig = None
                stable_count = 0
            if time.time() >= deadline:
                return last
            time.sleep(self.poll_interval)

    def run(self, once=False):
        self.log("=" * 60)
        self.log("模式: %s" % ("LIVE 会真实点击" if self.live else "DRY-RUN 只看不点"))
        fail_text = (
            "连续异常 %d 次自动停止" % self.max_exchange_failures
            if self.max_exchange_failures > 0
            else "兑换失败只跳过本列并继续"
        )
        if self.max_exchanges > 0:
            self.log("本次目标: 连续兑换 %d 次；%s" % (self.max_exchanges, fail_text))
        else:
            self.log("本次目标: 不限兑换次数；%s" % fail_text)
        if self.target_contribution > 0:
            self.log("目标贡献值: %d（达到后自动停止）" % self.target_contribution)
        self.log("日志: %s" % self.logfile)
        self.device.connect()
        expected = (
            int(self.cfg.get("screen.width", 1440)),
            int(self.cfg.get("screen.height", 2560)),
        )
        actual = self.device.size()
        if actual and tuple(actual) != expected:
            raise RuntimeError(
                "当前模拟器分辨率是 %sx%s，脚本按 %sx%s 标定。"
                "请把 MuMu 分辨率改成 %sx%s 后再运行。"
                % (actual[0], actual[1], expected[0], expected[1], expected[0], expected[1])
            )
        screen = self.device.screenshot()
        page_score = self._require_page(screen)
        self.save_shot(screen, "initial", [], page_score)
        if self.target_contribution > 0:
            self._read_contribution(screen)

        start = time.time()
        refreshes = 0
        exchanged = 0
        failed_columns = set()
        consumed_columns = set()
        refresh_failures = 0
        exchange_failures = 0

        while True:
            page_ok, page_score = self.vision.has_page_guard(screen)
            if not page_ok:
                self.log("页面已离开禁地寻宝（guard=%.3f），停止" % page_score)
                break
            if self.max_minutes > 0 and (time.time() - start) / 60.0 > self.max_minutes:
                self.log("达到最长运行时间 %.1f 分钟，停止" % self.max_minutes)
                break
            if self._target_reached():
                self.log("已达到目标贡献值 %d，停止" % self.target_contribution)
                break
            if self.max_exchanges > 0 and exchanged >= self.max_exchanges:
                self.log("达到目标兑换次数 %d，停止" % self.max_exchanges)
                break

            trades = self.vision.find_trades(screen)
            disabled_designs = getattr(self.vision, "disabled_design_labels", [])
            if disabled_designs:
                self.log("版面有设计图但对应组合未保存启用: %s" % ", ".join(disabled_designs))
            trades = [
                t for t in trades
                if t.column not in failed_columns
                and t.column not in consumed_columns
            ]
            if trades:
                desc = ", ".join(
                    "%s col%d top=%.3f bottom=%.3f"
                    % (t.label or t.name, t.column, t.top_score, t.yuanbao_score)
                    for t in trades
                )
                self.log("发现组合: %s" % desc)
                self.save_shot(screen, "trades", trades, page_score)
                if not self.live:
                    self.log("DRY-RUN: 不点击。确认无误后加 --live 运行。")
                    break
                stop_run = False
                for t in trades:
                    if not self.vision.button_is_orange(screen, t.column):
                        self.log("  [%s] 该列已经是“已换”，本版面跳过" % (t.label or t.name))
                        consumed_columns.add(t.column)
                        continue
                    if self._exchange_trade(screen, t):
                        exchanged += 1
                        exchange_failures = 0
                        consumed_columns.add(t.column)
                        if self.max_exchanges > 0:
                            self.log("兑换进度: %d/%d" % (exchanged, self.max_exchanges))
                        else:
                            self.log("兑换进度: 已完成 %d 次" % exchanged)
                        # Always advance to the post-exchange board so the
                        # next trade in this batch is validated against the
                        # current top row, even when no contribution target.
                        screen = self.last_screen if self.last_screen is not None else screen
                        if self.target_contribution > 0:
                            self._maybe_read_contribution(screen)
                            if self._target_reached():
                                self.log("已达到目标贡献值 %d，停止" % self.target_contribution)
                                break
                        if self.max_exchanges > 0 and exchanged >= self.max_exchanges:
                            break
                        # Settle and refresh the frame before validating the
                        # next column.  Keeping the current batch avoids a
                        # full find_trades scan after every success while the
                        # fresh frame prevents the stale-animation bug that
                        # skipped a second identical combination.
                        time.sleep(max(0.15, self.wait_confirm))
                        screen = self.device.screenshot()
                    else:
                        failed_columns.add(t.column)
                        exchange_failures += 1
                        self.log(
                            "兑换失败/材料不足，跳过本列，刷新后继续尝试：%s"
                            % (t.label or t.name)
                        )
                        # 不要按返回键：没有弹窗时返回键会直接退出禁地到主城。
                        # 材料不足提示通常会在下一次刷新/点击时消失。
                        try:
                            time.sleep(0.15)
                            screen = self.device.screenshot()
                        except Exception as exc:
                            self.log("兑换失败后截图出错: %s" % exc)
                        if self.max_exchange_failures > 0 and exchange_failures >= self.max_exchange_failures:
                            self.log("连续兑换异常达到阈值 %d，停止" % self.max_exchange_failures)
                            stop_run = True
                            break
                if stop_run:
                    break
                if self._target_reached():
                    break
                if self.max_exchanges > 0 and exchanged >= self.max_exchanges:
                    self.log("达到目标兑换次数 %d，停止" % self.max_exchanges)
                    break
                screen = self.device.screenshot()
                page_ok, page_score = self.vision.has_page_guard(screen)
                if not page_ok:
                    self.log("兑换后页面已离开禁地寻宝（guard=%.3f），停止" % page_score)
                    break
                if once:
                    break
                continue

            self._capture_unknown(screen)
            if once:
                self.log("当前版面没有目标材料，--once 结束")
                break
            if not self.live:
                self.log("当前版面没有目标材料；LIVE 模式会刷新，DRY-RUN 结束")
                break
            if self.max_refreshes > 0 and refreshes >= self.max_refreshes:
                self.log("达到最大刷新次数 %d，停止" % self.max_refreshes)
                break

            before_sig = self._board_signature(screen)
            screen = self._refresh(before_sig)
            refreshes += 1
            page_score = 1.0
            failed_columns.clear()
            consumed_columns.clear()
            if self.target_contribution > 0:
                self._maybe_read_contribution(screen)
                if self._target_reached():
                    self.log("已达到目标贡献值 %d，停止" % self.target_contribution)
                    break

            if self._board_signature(screen) == before_sig:
                refresh_failures += 1
                self.log("刷新后版面没有变化（%d/%d），可能刷新被限制或点击未生效" % (refresh_failures, self.max_refresh_failures))
                if refresh_failures >= self.max_refresh_failures:
                    self.log("连续刷新无效，停止")
                    break
            else:
                refresh_failures = 0
                self.log("已刷新 %d/%d 次" % (refreshes, self.max_refreshes))

        self.log("-" * 60)
        if self.max_exchanges > 0:
            self.log(
                "结束：刷新 %d 次，兑换 %d/%d 次（材料->目标），用时 %.1f 分钟"
                % (refreshes, exchanged, self.max_exchanges, (time.time() - start) / 60.0)
            )
        else:
            self.log(
                "结束：刷新 %d 次，兑换 %d 次（材料->目标），用时 %.1f 分钟"
                % (refreshes, exchanged, (time.time() - start) / 60.0)
            )
        if self.target_contribution > 0:
            self.log(
                "贡献值: %s / 目标 %d"
                % ("无法读取" if self.contribution is None else self.contribution, self.target_contribution)
            )
        return {"refreshes": refreshes, "exchanged": exchanged}
