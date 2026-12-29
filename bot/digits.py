# -*- coding: utf-8 -*-
"""Small local digit reader for the contribution counter.

The game uses a bold Microsoft YaHei-like font.  We render digit templates
from a local bold font and compare connected components.  No network / OCR
service is used.
"""
from __future__ import print_function

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\simhei.ttf",
]


def _pick_font():
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return path
    raise FileNotFoundError("找不到可用的粗体字体（msyhbd/arialbd/simhei）")


def _normalize(mask, size=32):
    h, w = mask.shape
    side = max(h, w) + 8
    canvas = np.zeros((side, side), np.uint8)
    ox, oy = (side - w) // 2, (side - h) // 2
    canvas[oy:oy + h, ox:ox + w] = mask
    return cv2.resize(canvas, (size, size), interpolation=cv2.INTER_AREA)


def _render_digit(font_path, ch, size):
    font = ImageFont.truetype(font_path, size)
    im = Image.new("L", (96, 96), 0)
    ImageDraw.Draw(im).text((12, 8), ch, fill=255, font=font)
    arr = np.array(im)
    ys, xs = np.where(arr > 0)
    if len(xs) == 0:
        return None
    return arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


class PowerReader(object):
    """Read power labels like 2.6亿 / 815 / 1.8万 for soul-road targets."""

    def __init__(self, digit_reader=None):
        if digit_reader is None:
            digit_reader = DigitReader((0, 0, 1, 1))
        self.digit_reader = digit_reader
        # A rendered unit glyph mistakenly left in the number can sit almost
        # tied with 8/2.  Real digits measured on old/new boards all have a
        # top-two margin above 0.04, so reject only near-ties.
        self.min_classify_margin = 0.02
        self.font_path = self.digit_reader.font_path
        self.units = {}
        for ch in "亿万":
            self.units[ch] = []
            for size in range(22, 42):
                mask = _render_digit(self.font_path, ch, size)
                if mask is not None:
                    self.units[ch].append(_normalize(mask).astype(np.float32) / 255.0)

        # A few actual game-font samples (the power font is bolder than the
        # contribution font; especially 3 vs 8).  Additional samples can be
        # dropped into assets/power_digits/ without touching code.
        sample_dir = Path(__file__).resolve().parent.parent / "assets" / "power_digits"
        if sample_dir.exists():
            for path in sorted(sample_dir.glob("*.png")):
                ch = path.stem.split("_")[0]
                if ch not in "0123456789":
                    continue
                try:
                    rgb = np.array(Image.open(str(path)).convert("RGB"))[:, :, ::-1]
                except Exception:
                    continue
                mask = self._gold_mask(rgb)
                if mask.sum() > 0:
                    self.digit_reader.templates.append((ch, _normalize(mask).astype(np.float32) / 255.0))

    @staticmethod
    def _gold_mask(rgb):
        b, g, r = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
        return ((r > 170) & (g > 110) & (b < 120)).astype(np.uint8) * 255

    def _unit_score(self, mask):
        a = _normalize(mask).astype(np.float32) / 255.0
        best = (0.0, None)
        for ch, templates in self.units.items():
            for tpl in templates:
                inter = np.logical_and(a > 0.4, tpl > 0.4).sum()
                union = np.logical_or(a > 0.4, tpl > 0.4).sum()
                score = inter / float(union) if union else 0.0
                if score > best[0]:
                    best = (score, ch)
        return best

    def _unit_score_margin(self, mask):
        """Return best unit score, name and the closest competing unit."""
        a = _normalize(mask).astype(np.float32) / 255.0
        per_char = {}
        for ch, templates in self.units.items():
            for tpl in templates:
                inter = np.logical_and(a > 0.4, tpl > 0.4).sum()
                union = np.logical_or(a > 0.4, tpl > 0.4).sum()
                score = inter / float(union) if union else 0.0
                per_char[ch] = max(per_char.get(ch, 0.0), score)
        ranked = sorted(per_char.items(), key=lambda item: item[1], reverse=True)
        if not ranked:
            return 0.0, None, 0.0
        best_ch, best_score = ranked[0]
        second_score = ranked[1][1] if len(ranked) > 1 else 0.0
        return best_score, best_ch, second_score

    def _text_components(self, comps):
        """Drop a leading flame/icon component while keeping the number."""
        if len(comps) <= 1:
            return comps
        max_right = -1
        max_gap = 0
        max_gap_at = 0
        heights = []
        for i, item in enumerate(comps):
            x, y, w, h = item[0], item[1], item[2], item[3]
            heights.append(h)
            if i and x > max_right:
                gap = x - max_right
                if gap > max_gap:
                    max_gap = gap
                    max_gap_at = i
            max_right = max(max_right, x + w)
        median_h = sorted(heights)[len(heights) // 2]
        # The power flame icon is separated from the first digit by a wide
        # gap; digit-to-digit gaps are only a few pixels.  Keep the suffix.
        if max_gap >= max(8, int(median_h * 0.25)):
            return comps[max_gap_at:]
        return comps

    @staticmethod
    def _merge_overlapping_components(mask, comps):
        """Merge disconnected strokes whose boxes overlap or contain each other.

        Glow/anti-aliasing can split one glyph into several components (for
        example the small top stroke of 万).  Treat them as one component
        before unit detection and digit classification.
        """
        comps = list(comps)
        changed = True
        while changed:
            changed = False
            for i in range(len(comps)):
                x1, y1, w1, h1, _, _ = comps[i]
                for j in range(i + 1, len(comps)):
                    x2, y2, w2, h2, _, _ = comps[j]
                    contains = (
                        x1 <= x2 and y1 <= y2
                        and x1 + w1 >= x2 + w2 and y1 + h1 >= y2 + h2
                    )
                    contained = (
                        x2 <= x1 and y2 <= y1
                        and x2 + w2 >= x1 + w1 and y2 + h2 >= y1 + h1
                    )
                    if not (contains or contained):
                        continue
                    nx, ny = min(x1, x2), min(y1, y2)
                    nr, nb = max(x1 + w1, x2 + w2), max(y1 + h1, y2 + h2)
                    nmask = mask[ny:nb, nx:nr]
                    comps[i] = (nx, ny, nr - nx, nb - ny,
                                int((nmask > 0).sum()), nmask)
                    comps.pop(j)
                    changed = True
                    break
                if changed:
                    break
        comps.sort(key=lambda item: item[0])
        return comps

    def _digits_from_component(self, comp):
        """Classify a digit; split touching bold-font digits when needed."""
        digit = self.digit_reader._classify(comp, min_margin=self.min_classify_margin)
        if digit is not None:
            return digit
        h, w = comp.shape[:2]
        if w < int(h * 1.15):
            return ""
        # Touching digits form a wide component with a shallow valley between
        # them.  Split at the projection minimum and classify both halves.
        projection = (comp > 0).sum(axis=0)
        lo, hi = max(1, w // 4), min(w - 1, (w * 3) // 4)
        if hi <= lo:
            return ""
        split = lo + int(np.argmin(projection[lo:hi]))
        if split <= 1 or split >= w - 1:
            return ""
        left = self.digit_reader._classify(comp[:, :split], min_margin=self.min_classify_margin)
        right = self.digit_reader._classify(comp[:, split:], min_margin=self.min_classify_margin)
        if left is not None and right is not None:
            return left + right
        return ""

    def read(self, screen, region):
        x1, y1, x2, y2 = [int(v) for v in region]
        crop = screen[y1:y2, x1:x2]
        if crop.size == 0:
            return None
        mask = self._gold_mask(crop)
        num, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        comps = []
        for i in range(1, num):
            x, y, w, h, area = stats[i]
            if area < 20 or h < 6 or w < 3:
                continue
            comps.append((x, y, w, h, area, mask[y:y + h, x:x + w]))
        comps = self._merge_overlapping_components(mask, comps)
        comps.sort(key=lambda item: item[0])
        if not comps:
            return None

        unit = None
        # Pure digits are the raw power value (e.g. 835000 = 83.5万);
        # only an explicit 万/亿 unit changes the multiplier.
        multiplier = 1.0
        last = comps[-1]
        unit_score, unit_char, unit_second = self._unit_score_margin(last[5])
        # Require a clear winner between 亿 and 万.  A near-tie is left as
        # "no unit" and rejected below if there are decimal/unknown glyphs.
        if unit_score >= 0.55 and unit_score - unit_second >= 0.08:
            unit = unit_char
            multiplier = 1e8 if unit == "亿" else 1e4
            comps = comps[:-1]

        comps = self._text_components(comps)
        text = ""
        unknown_components = 0
        for x, y, w, h, area, comp in comps:
            if w <= 14 and h <= 16 and area < 200:
                if text and not text.endswith("."):
                    text += "."
                continue
            digit = self._digits_from_component(comp)
            if not digit:
                unknown_components += 1
                continue
            text += digit
        if not text or text.count(".") > 1:
            return None
        try:
            value = float(text)
        except ValueError:
            return None
        # Three game formats are supported:
        #   pure digits (835000 = 83.5万)   -> raw value (no multiplier)
        #   digits + 万 (3410万)            -> 万 unit
        #   digits + 亿 (20.1亿)            -> 亿 unit
        # A decimal without a recognized unit, or a trailing unknown glyph
        # (the 亿 unit failed OCR), is an invalid reading -- never silently
        # default it to 万 and risk challenging a 20亿 target as 20万.
        # A skipped glyph can change the magnitude of the number.  With an
        # explicit unit this was previously accepted (e.g. 12.7亿 with a
        # missed "2" became 1.7亿), which could target an opponent ten times
        # stronger than intended.  Unknown glyphs are always a failed read;
        # the caller retries or uses another target.
        if unknown_components > 0 or (unit is None and "." in text):
            return None
        return value * multiplier, unit


class DigitReader(object):
    def __init__(self, region):
        self.region = tuple(int(v) for v in region)
        self.font_path = _pick_font()
        self.templates = []
        for ch in "0123456789":
            for size in range(28, 48):
                mask = _render_digit(self.font_path, ch, size)
                if mask is not None:
                    self.templates.append((ch, _normalize(mask).astype(np.float32) / 255.0))

    @staticmethod
    def _ink_mask(rgb):
        return (
            (rgb[:, :, 0] > 165) & (rgb[:, :, 1] > 165) & (rgb[:, :, 2] > 150)
        ).astype(np.uint8) * 255

    def _classify(self, mask, min_margin=0.0):
        h, w = mask.shape
        if h <= 0:
            return None
        # The game's "1" is a narrow stroke; font templates usually turn it into 7.
        if w / float(h) < 0.45:
            return "1"
        norm = _normalize(mask).astype(np.float32) / 255.0
        per_digit = {}
        for ch, template in self.templates:
            inter = np.logical_and(norm > 0.4, template > 0.4).sum()
            union = np.logical_or(norm > 0.4, template > 0.4).sum()
            score = inter / float(union) if union else 0.0
            if score > per_digit.get(ch, 0.0):
                per_digit[ch] = score
        ranked = sorted(per_digit.items(), key=lambda item: item[1], reverse=True)
        if not ranked:
            return None
        best_digit, best_score = ranked[0]
        if best_score < 0.42:
            return None
        if min_margin > 0 and len(ranked) > 1 and best_score - ranked[1][1] < min_margin:
            return None
        return best_digit

    def read(self, screen, region=None):
        x1, y1, x2, y2 = region or self.region
        h, w = screen.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        crop = screen[y1:y2, x1:x2]
        if crop.size == 0:
            return None
        mask = self._ink_mask(crop)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        num, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        comps = []
        for i in range(1, num):
            x, y, cw, ch, area = stats[i]
            if area < 50 or ch < 22 or ch > 34 or cw < 5 or cw > 30:
                continue
            comps.append((x, cw, ch, mask[y:y + ch, x:x + cw]))
        comps.sort(key=lambda item: item[0])
        if not comps:
            return None
        # The fixed label "当前贡献值" is immediately to the left.  There is a
        # larger gap between the last label glyph and the first digit; start
        # after the last large gap so the label cannot be read as a digit.
        start = 0
        for i in range(1, len(comps)):
            prev_x, prev_w = comps[i - 1][0], comps[i - 1][1]
            gap = comps[i][0] - (prev_x + prev_w)
            if gap >= 18:
                start = i
        comps = comps[start:]
        digits = []
        for _, _, _, comp in comps:
            digit = self._classify(comp)
            if digit is None:
                return None
            digits.append(digit)
        if not digits:
            return None
        try:
            return int("".join(digits))
        except ValueError:
            return None
