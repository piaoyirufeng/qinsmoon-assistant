# -*- coding: utf-8 -*-
"""Small shared recognition primitives: ROI/color, popups and diagnostics."""
from __future__ import print_function

import json
import time
from pathlib import Path

import cv2
import numpy as np

from bot.ocr import ocr_words, ocr_words_enhanced

QUALITY_COLORS = ("orange", "purple", "blue")


def classify_frame(frame):
    """Classify a BGR portrait-frame crop into orange/purple/blue."""
    if frame is None or getattr(frame, "size", 0) == 0:
        return None, {}
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    scores = {
        "orange": float(((H >= 5) & (H <= 35) & (S > 100) & (V > 100)).mean()),
        "blue": float(((H >= 90) & (H <= 135) & (S > 100) & (V > 60)).mean()),
        "purple": float(((H >= 135) & (H <= 175) & (S > 70) & (V > 50)).mean()),
    }
    color = max(scores, key=scores.get)
    if scores[color] < 0.08:
        return None, scores
    return color, scores


def button_enabled(button):
    if button is None or getattr(button, "size", 0) == 0:
        return False
    b, g, r = button[:, :, 0].astype(int), button[:, :, 1].astype(int), button[:, :, 2].astype(int)
    orange = ((r > 160) & (g > 70) & (g < 190) & (b < 100)).mean()
    return bool(orange > 0.08)


class Recognition(object):
    def __init__(self, cfg, logger=None):
        self.cfg = cfg
        self.root = Path(cfg.root)
        self.log = logger or (lambda m: None)
        r = cfg.get("recognition", {}) or {}
        asset = {}
        roi_path = self.root / "assets" / "recognition" / "rois.json"
        try:
            asset = json.loads(roi_path.read_text(encoding="utf-8")) if roi_path.exists() else {}
        except Exception:
            asset = {}
        quality = asset.get("quality", {}) or {}
        popup_asset = asset.get("popups", {}) or {}
        diag = asset.get("diagnostics", {}) or {}
        self.quality_y = [int(v) for v in (r.get("quality_y") or quality.get("rows_y")
                                           or [986, 1262, 1537, 1813])]
        self.frame_x = tuple(int(v) for v in (r.get("quality_frame_x") or quality.get("frame_x")
                                              or [390, 450]))
        self.button_x = tuple(int(v) for v in (r.get("quality_button_x") or quality.get("button_x")
                                               or [1000, 1200]))
        self.no_spirit_keywords = list(r.get("no_spirit_keywords")
                                       or popup_asset.get("no_spirit_keywords")
                                       or ["灵元不足", "不足"])
        self.reward_keywords = list(r.get("reward_keywords")
                                    or popup_asset.get("reward_keywords")
                                    or ["恭喜", "确认"])
        self.failure_dir = self.root / str(r.get("failure_dir")
                                           or diag.get("failure_dir", "logs/failures"))
        self.failure_keep = int(r.get("failure_keep")
                                or diag.get("failure_keep", 100) or 100)

    def quality_rows(self, screen):
        rows = []
        for y in self.quality_y:
            button = screen[max(0, y - 80):y + 80, self.button_x[0]:self.button_x[1]]
            if not button_enabled(button):
                continue
            frame = screen[max(0, y):y + 160, self.frame_x[0]:self.frame_x[1]]
            color, scores = classify_frame(frame)
            if color:
                rows.append((y + 80, color, scores))
        return rows

    def _rules(self):
        rules = {}
        rules["no_spirit"] = {"keywords": self.no_spirit_keywords}
        rules["reward"] = {"keywords": self.reward_keywords}
        for kind, rule in (self.cfg.get("popups", {}) or {}).items():
            if isinstance(rule, dict):
                merged = dict(rules.get(kind, {}))
                merged.update(rule)
                rules[kind] = merged
        return rules

    def popup_kind(self, screen):
        path = self.root / "logs" / "recognition_popup.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        from bot.vision import imwrite_unicode
        imwrite_unicode(str(path), screen)
        words = ocr_words_enhanced(str(path)) or ocr_words(str(path))
        text = "".join(str(w.get("text", "")) for w in words)
        for kind, rule in self._rules().items():
            for key in rule.get("keywords", []) or []:
                if key and key in text:
                    return kind, text
        return None, text

    def popup_kind_multi(self, screens, min_votes=2):
        """OCR consensus across frames for animated popups."""
        from bot.ocr import ocr_consensus
        from bot.vision import imwrite_unicode
        paths = []
        for i, screen in enumerate(screens):
            path = self.root / "logs" / "recognition_popup_%d.png" % i
            imwrite_unicode(str(path), screen)
            paths.append(str(path))
        text, _words = ocr_consensus(paths, min_votes=min_votes)
        for kind, rule in self._rules().items():
            for key in rule.get("keywords", []) or []:
                if key and key in text:
                    return kind, text
        return None, text

    def save_failure(self, label, screen, extra=None):
        self.failure_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        base = self.failure_dir / ("%s_%s" % (label, stamp))
        try:
            from bot.vision import imwrite_unicode
            imwrite_unicode(str(base) + ".png", screen)
            data = {"label": label, "time": stamp,
                    "image": base.name + ".png"}
            data.update(extra or {})
            (Path(str(base) + ".json")).write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            self._append_index(data)
            self.log("已保存现场: %s.png" % base)
            # Keep the diagnostics directory bounded.
            keep = int(self.failure_keep or 100)
            shots = sorted(self.failure_dir.glob("*.png"),
                           key=lambda p: p.stat().st_mtime, reverse=True)
            for old in shots[max(1, keep):]:
                try:
                    old.unlink()
                    j = old.with_suffix(".json")
                    if j.exists():
                        j.unlink()
                except OSError:
                    pass
        except Exception as exc:
            self.log("保存现场失败: %s" % exc)
        return str(base)

    def _append_index(self, entry):
        index = self.failure_dir / "index.json"
        try:
            data = json.loads(index.read_text(encoding="utf-8")) if index.exists() else []
            if not isinstance(data, list):
                data = []
            data.insert(0, entry)
            index.write_text(json.dumps(data[:200], ensure_ascii=False, indent=2),
                             encoding="utf-8")
        except Exception:
            pass
