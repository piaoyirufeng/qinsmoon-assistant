# -*- coding: utf-8 -*-
from __future__ import print_function

import os
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def imread_unicode(path):
    """cv2.imread() cannot open non-ASCII paths on Windows, so go through PIL."""
    with Image.open(str(path)) as im:
        rgb = np.array(im.convert("RGB"))
    return rgb[:, :, ::-1].copy()


def imwrite_unicode(path, bgr):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    Image.fromarray(rgb).save(str(path))


def _font(size=22):
    for name in ("msyh.ttc", "simhei.ttf", "simsun.ttc", "arial.ttf"):
        p = Path(r"C:\Windows\Fonts") / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                pass
    return ImageFont.load_default()


@dataclass
class Target(object):
    name: str
    column: int
    x: int
    y: int
    score: float
    fragment: bool = False


@dataclass
class Trade(object):
    name: str
    column: int
    top_x: int
    top_y: int
    bottom_x: int
    bottom_y: int
    top_score: float
    yuanbao_score: float
    rule: str = "yuanbao"  # yuanbao: 下方必须匹配；any: 下方任意
    key: str = ""
    label: str = ""
    top_name: str = ""
    bottom_name: str = ""
    fragment: bool = False
    variant: str = ""
    variant_index: int = -1
    variants: tuple = ()


class TemplateMatcher(object):
    def __init__(self, cfg):
        self.cfg = cfg
        self.threshold = float(cfg.get("screen.threshold", 0.95))
        self.columns = [int(v) for v in cfg.get("screen.columns", [])]
        self.color_mode = bool(cfg.get("screen.color_mode", False))
        self.color_groups = set(cfg.get("screen.color_groups", ["green", "blue", "purple"]))
        self.color_groups_silver = set(cfg.get("screen.color_groups_silver", []))
        # OCR every loop costs ~0.7s.  Design templates cover the normal case;
        # OCR is an opt-in fallback for new design names.
        self.design_ocr = bool(cfg.get("screen.design_ocr", False))
        self.disabled_design_labels = []
        # Known item names whose artwork covers the quality cloud.  The ring
        # sampler can then read the clothing color instead of the quality.
        raw_overrides = cfg.get("screen.color_quality_overrides", {}) or {}
        self.color_quality_overrides = {
            str(k): str(v).strip().lower()
            for k, v in dict(raw_overrides).items()
            if str(v).strip().lower() in ("green", "blue", "purple")
        }
        self.top_y = int(cfg.get("screen.top_icon_y", 850))
        self.bottom_y = int(cfg.get("screen.bottom_icon_y", 1450))
        self.button_y = int(cfg.get("screen.bottom_button_y", 1800))
        self.targets = []
        self.top_templates = {}
        for name, rel in cfg.target_templates().items():
            path = cfg.resolve(rel)
            if not path.exists():
                raise FileNotFoundError("目标模板不存在: %s" % path)
            tpl = imread_unicode(path)
            self.targets.append((name, tpl))
            self.top_templates[name] = tpl
        if not self.targets:
            raise RuntimeError("没有配置任何上方道具模板")

        # Optional fragment variants: {"铁剑碎片": {"template": "...", "alias": "铁剑"}}
        self.fragment_targets = []
        for frag_name, item in (cfg.get("screen.fragment_templates", {}) or {}).items():
            if isinstance(item, dict):
                base = str(item.get("alias") or frag_name.replace("碎片", "")).strip()
                rel = item.get("template")
            else:
                base = frag_name.replace("碎片", "")
                rel = item
            if not rel:
                continue
            path = cfg.resolve(rel)
            if path.exists():
                self.fragment_targets.append((base, frag_name, imread_unicode(path)))
        self.fragment_names = {item[0] for item in self.fragment_targets}

        bottom_cfg = cfg.get("screen.bottom_templates", {}) or {}
        if not bottom_cfg:
            bottom_cfg = {"元宝": cfg.get("screen.bottom_yuanbao")}
        self.bottom_templates = {}
        for name, rel in bottom_cfg.items():
            path = cfg.resolve(rel)
            if not path.exists():
                raise FileNotFoundError("下方目标模板不存在: %s" % path)
            self.bottom_templates[name] = imread_unicode(path)
        self.any_bottom = dict(cfg.get("screen.any_bottom", {}) or {})
        self.yuanbao = self.bottom_templates.get("元宝")
        if self.yuanbao is None:
            self.yuanbao = imread_unicode(cfg.resolve(cfg.get("screen.bottom_yuanbao")))
        self.top_yuanbao = self.yuanbao
        top_yb = str(cfg.get("screen.top_yuanbao_template", "") or "").strip()
        if top_yb:
            p = cfg.resolve(top_yb)
            if p.exists():
                self.top_yuanbao = imread_unicode(p)
        # The top row 元宝 art differs from the bottom row; use the dedicated
        # top template for named design combos too.
        if self.top_yuanbao is not None:
            self.top_templates["元宝"] = self.top_yuanbao
        self.combinations = self._load_combinations(cfg)
        enabled_combos = cfg.get("screen.enabled_combos")
        if enabled_combos is not None:
            enabled_set = set(str(x) for x in enabled_combos)
            for combo in self.combinations:
                combo["enabled"] = combo["key"] in enabled_set
        self.design_combos = [
            c for c in self.combinations
            if c.get("enabled", True) and "设计图" in str(c.get("bottom", ""))
        ]
        if not any(c["enabled"] for c in self.combinations) and not self.color_mode:
            raise RuntimeError("所有兑换组合都被关闭，请至少打开一个")

        self.page_guard = imread_unicode(cfg.resolve(cfg.get("screen.page_guard")))
        self.page_guard_region = tuple(int(v) for v in cfg.get("screen.page_guard_region"))
        self.page_guard_threshold = float(cfg.get("screen.page_guard_threshold", 0.85))

        self.confirm = imread_unicode(cfg.resolve(cfg.get("screen.confirm_button")))
        self.confirm_region = tuple(int(v) for v in cfg.get("screen.confirm_region"))
        self.confirm_threshold = float(cfg.get("screen.confirm_threshold", 0.85))

    def _load_combinations(self, cfg):
        raw = cfg.get("screen.combinations", []) or []
        old_enabled = cfg.get("screen.enabled", {}) or {}
        out = []
        if isinstance(raw, dict):
            items = list(raw.items())
        else:
            items = []
            for item in raw:
                if isinstance(item, dict) and item.get("key"):
                    items.append((item["key"], item))
        for key, item in items:
            if not isinstance(item, dict):
                continue
            top = str(item.get("top", "")).strip()
            bottom = str(item.get("bottom", "元宝")).strip()
            variants = [str(v) for v in (item.get("variants") or [top])]
            variants = [v for v in variants if v in self.top_templates or v in self.fragment_names]
            if not variants:
                continue
            if bottom != "*" and bottom not in self.bottom_templates:
                continue
            label = str(item.get("label") or ("%s → %s" % (top, "任意" if bottom == "*" else bottom)))
            enabled = bool(item.get("enabled", True)) and bool(old_enabled.get(top, True))
            out.append({
                "key": key,
                "top": top,
                "bottom": bottom,
                "label": label,
                "enabled": enabled,
                "variants": variants,
            })
        if not out:
            # Backward compatibility: old config only had top targets + any_bottom.
            for name in self.top_templates:
                bottom = "*" if self.any_bottom.get(name, False) else "元宝"
                if bottom != "*" and bottom not in self.bottom_templates:
                    continue
                out.append({
                    "key": name,
                    "top": name,
                    "bottom": bottom,
                    "label": "%s → %s" % (name, "任意" if bottom == "*" else bottom),
                    "enabled": bool(old_enabled.get(name, True)),
                })
        return out

    @staticmethod
    def _clamp_region(region, shape):
        h, w = shape[:2]
        x1, y1, x2, y2 = [int(v) for v in region]
        x1 = max(0, min(x1, w - 1))
        y1 = max(0, min(y1, h - 1))
        x2 = max(x1 + 1, min(x2, w))
        y2 = max(y1 + 1, min(y2, h))
        return x1, y1, x2, y2

    def _match(self, screen, template, region):
        x1, y1, x2, y2 = self._clamp_region(region, screen.shape)
        crop = screen[y1:y2, x1:x2]
        th, tw = template.shape[:2]
        if crop.shape[0] < th or crop.shape[1] < tw:
            return 0.0, 0, 0
        res = cv2.matchTemplate(crop, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        cx = x1 + max_loc[0] + tw // 2
        cy = y1 + max_loc[1] + th // 2
        return float(max_val), int(cx), int(cy)

    def has_page_guard(self, screen):
        score, _, _ = self._match(screen, self.page_guard, self.page_guard_region)
        return score >= self.page_guard_threshold, score

    def find_confirm(self, screen):
        score, cx, cy = self._match(screen, self.confirm, self.confirm_region)
        if score >= self.confirm_threshold:
            return Target("确认", -1, cx, cy, score)
        return None

    def _find_targets_at_y(self, screen, y):
        """Best target material per column at a given icon row."""
        found = []
        half = 95
        for col, cx in enumerate(self.columns):
            region = (cx - half, y - half, cx + half, y + half)
            best_name, best_score, best_cx, best_cy = None, 0.0, cx, y
            second_score = 0.0
            for name, tpl in self.top_templates.items():
                score, mx, my = self._match(screen, tpl, region)
                if score > best_score:
                    second_score = best_score
                    best_name, best_score, best_cx, best_cy = name, score, mx, my
                else:
                    second_score = max(second_score, score)
            if best_name and best_score >= self.threshold and (best_score - second_score) >= 0.03:
                found.append(Target(best_name, col, best_cx, best_cy, best_score))
        return found

    def find_top_targets(self, screen, names=None):
        templates = self.top_templates
        if names is not None:
            templates = {k: v for k, v in templates.items() if k in names}
        found = self._find_at_y(screen, templates, self.top_y)
        # Fragment fallback: only for columns where the full-item template did not match.
        if self.fragment_targets:
            half = 140
            for col, cx in enumerate(self.columns):
                if col in found:
                    continue
                region = (cx - half, self.top_y - half, cx + half, self.top_y + half)
                best_name, best_tpl, best_score, best_cx, best_cy = None, None, 0.0, cx, self.top_y
                for base, frag_name, tpl in self.fragment_targets:
                    score, mx, my = self._match(screen, tpl, region)
                    if score > best_score:
                        best_name, best_score, best_cx, best_cy = base, score, mx, my
                if best_name and best_score >= self.threshold:
                    found[col] = Target(best_name, col, best_cx, best_cy, best_score, True)
        return [v for _, v in sorted(found.items())]

    def _find_at_y(self, screen, templates, y, margin=0.03):
        """Return column -> Target for the best matching template at row y."""
        found = {}
        # A little vertical tolerance: the game panel can shift by a few dozen px.
        half = 140
        for col, cx in enumerate(self.columns):
            region = (cx - half, y - half, cx + half, y + half)
            best_name, best_score, best_cx, best_cy = None, 0.0, cx, y
            second_score = 0.0
            for name, tpl in templates.items():
                score, mx, my = self._match(screen, tpl, region)
                if score > best_score:
                    second_score = best_score
                    best_name, best_score, best_cx, best_cy = name, score, mx, my
                else:
                    second_score = max(second_score, score)
            if best_name and best_score >= self.threshold and (best_score - second_score) >= margin:
                found[col] = Target(best_name, col, best_cx, best_cy, best_score)
        return found

    def find_bottom_targets(self, screen, names=None):
        templates = self.bottom_templates
        if names is not None:
            templates = {k: v for k, v in templates.items() if k in names}
        return self._find_at_y(screen, templates, self.bottom_y, margin=0.005)

    def find_bottom_yuanbao(self, screen):
        """Compatibility helper: column -> (score, cx, cy) for 元宝."""
        result = {}
        half = 140
        for col, cx in enumerate(self.columns):
            region = (cx - half, self.bottom_y - half, cx + half, self.bottom_y + half)
            score, mx, my = self._match(screen, self.yuanbao, region)
            result[col] = (score, mx, my)
        return result

    def _quality_color(self, screen, cx, y):
        """Classify the colored background pattern behind the item.

        The item artwork is in the center; the quality color is the cloud /
        pattern around it. Sample an annulus outside the central item so red
        or brown item pixels cannot dominate the result.
        """
        half = 155
        x1, x2 = max(0, cx - half), min(screen.shape[1], cx + half)
        y1, y2 = max(0, y - half), min(screen.shape[0], y + half)
        crop = screen[y1:y2, x1:x2]
        if crop.size == 0:
            return None
        h, w = crop.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        dist = np.sqrt((xx - w / 2.0) ** 2 + (yy - h / 2.0) ** 2)
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)

        def classify(lo, hi, minimum, ambiguous_is_none):
            ring = (dist >= lo) & (dist <= hi)
            mask = ring & (hsv[:, :, 1] > 80) & (hsv[:, :, 2] > 60)
            hues = hsv[:, :, 0][mask]
            if len(hues) < minimum:
                return None
            counts = {
                "orange": int(((hues >= 5) & (hues < 35)).sum()),
                "green": int(((hues >= 35) & (hues < 95)).sum()),
                "blue": int(((hues >= 95) & (hues < 135)).sum()),
                "purple": int(((hues >= 135) & (hues < 175)).sum()),
            }
            ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)
            color, count = ranked[0]
            second = ranked[1][1] if len(ranked) > 1 else 0
            if count < minimum:
                return None
            # Ambiguous clouds are safer to skip than to exchange the wrong
            # quality (e.g. orange equipment with blue/green artwork).
            if ambiguous_is_none and second and count < second * 1.15:
                return "ambiguous"
            return color

        # Books/armor occupy a 90..110px radius. Sample outside the icon so a
        # blue book cover cannot override a purple/orange quality cloud.
        outer = classify(108, 150, 150, True)
        if outer == "ambiguous":
            return None
        if outer is not None:
            return outer
        # Synthetic/very small icons have no outer cloud; fall back to the
        # inner ring only when the outer ring had no usable color.
        inner = classify(58, 105, 200, True)
        return None if inner == "ambiguous" else inner

    def _known_top_quality(self, screen, cx):
        """Resolve known problematic items before sampling the cloud ring."""
        for name, quality in self.color_quality_overrides.items():
            tpl = self.top_templates.get(name)
            if tpl is None:
                continue
            region = (cx - 140, self.top_y - 140, cx + 140, self.top_y + 140)
            score, _, _ = self._match(screen, tpl, region)
            if score >= self.threshold:
                return quality
        return None

    def _is_excluded_item(self, screen, cx, y):
        """天灯/内力丹/培养丹 are materials, never color-exchanged."""
        names = ["天灯", "内力丹", "培养丹", "蓝色锻造石"]
        # Excluded materials are safety-critical.  During a brief twinkle
        # animation an otherwise-0.999 match can dip below the normal 0.95
        # threshold; the old code then let it fall into color mode (内力丹's
        # outer cloud classifies as blue) and spend it for 元宝.
        excluded_threshold = min(self.threshold, 0.80)
        for name in names:
            tpl = self.top_templates.get(name)
            if tpl is None:
                continue
            region = (cx - 140, y - 140, cx + 140, y + 140)
            score, _, _ = self._match(screen, tpl, region)
            if score >= excluded_threshold:
                return True
        # Also exclude known bottom materials/designs, but keep the normal
        # threshold here.  Applying the relaxed 0.80 threshold to all bottom
        # templates caused ordinary colored equipment to be falsely rejected.
        for name, tpl in self.bottom_templates.items():
            if name == "元宝":
                continue
            region = (cx - 140, y - 140, cx + 140, y + 140)
            score, _, _ = self._match(screen, tpl, region)
            if score >= self.threshold:
                return True
        return False

    def top_is_yuanbao(self, screen, column):
        """Whether the upper (cost) row is 元宝 in this column."""
        cx = self.columns[column]
        half = 140
        region = (cx - half, self.top_y - half, cx + half, self.top_y + half)
        score, _, _ = self._match(screen, self.top_yuanbao, region)
        return score >= self.threshold

    def top_matches(self, screen, column, name):
        """Verify that the current upper item matches the expected name."""
        if name == "元宝":
            return self.top_is_yuanbao(screen, column)
        tpl = self.top_templates.get(name)
        if tpl is None:
            return True
        cx = self.columns[column]
        region = (cx - 140, self.top_y - 140, cx + 140, self.top_y + 140)
        score, _, _ = self._match(screen, tpl, region)
        return score >= self.threshold

    def bottom_label_is_design(self, screen, column, threshold=0.80):
        """OCR-verify a scroll reward when its template match is unreliable."""
        try:
            from .ocr import available, ocr_text, compact
        except Exception:
            return False
        if not available():
            return False
        import tempfile
        cx = self.columns[column]
        x1, x2 = max(0, cx - 180), min(screen.shape[1], cx + 180)
        crop = screen[1500:1670, x1:x2]
        if crop.size == 0:
            return False
        fd, tmp = tempfile.mkstemp(prefix="qsm_design_guard_%d_" % column, suffix=".png")
        os.close(fd)
        try:
            if not cv2.imwrite(tmp, crop):
                return False
            text = compact(ocr_text(tmp))
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
        if not text:
            return False
        for combo in self.combinations:
            if "设计图" not in str(combo.get("bottom", "")):
                continue
            name = compact(combo.get("bottom", ""))
            stem = name[:-1] if name.endswith("图") else name
            if name and (name in text or (stem and stem in text)):
                return True
        return False

    def bottom_is_design(self, screen, column):
        """Whether the lower (reward) row is a 机关兽设计图."""
        cx = self.columns[column]
        half = 140
        for name, tpl in self.bottom_templates.items():
            if "设计图" not in str(name):
                continue
            region = (cx - half, self.bottom_y - half, cx + half, self.bottom_y + half)
            score, _, _ = self._match(screen, tpl, region)
            if score >= self.threshold:
                return True
        return False

    def _color_bottom_scores(self, screen, bottom_name):
        if bottom_name == "元宝":
            return {col: v[0] for col, v in self.find_bottom_yuanbao(screen).items()}
        tpl = self.bottom_templates.get(bottom_name)
        if tpl is None:
            return {}
        result = {}
        # The bottom icon template is 140px; a 95px crop clips it and drops
        # the score to ~0.23 on real boards.
        half = 140
        for col, cx in enumerate(self.columns):
            region = (cx - half, self.bottom_y - half, cx + half, self.bottom_y + half)
            score, _, _ = self._match(screen, tpl, region)
            result[col] = score
        return result

    def find_color_trades(self, screen):
        """Top colored equipment/fragment -> configured bottom targets."""
        if not self.color_mode:
            return []
        names = {"green": "绿色", "blue": "蓝色", "purple": "紫色"}
        targets = (
            ("元宝", self.color_groups, "color_yuanbao_%s"),
            ("银币", self.color_groups_silver, "color_silver_%s"),
        )
        trades = []
        for reward_name, groups, key_fmt in targets:
            if not groups:
                continue
            # Layout: upper row is consumed, lower row is obtained.  A
            # color trade is therefore 彩色材料 -> 元宝/银币.
            scores = self._color_bottom_scores(screen, reward_name)
            for col, cx in enumerate(self.columns):
                if scores.get(col, 0.0) < self.threshold:
                    continue
                # Upper row is the consumed colored equipment/fragment.
                if self._is_excluded_item(screen, cx, self.top_y):
                    continue
                color = (self._known_top_quality(screen, cx)
                         or self._quality_color(screen, cx, self.top_y))
                if color not in groups:
                    continue
                label = "%s → %s" % (names.get(color, color), reward_name)
                trades.append(Trade(
                    name=color,
                    column=col,
                    top_x=cx,
                    top_y=self.top_y,
                    bottom_x=cx,
                    bottom_y=self.bottom_y,
                    top_score=1.0,
                    yuanbao_score=float(scores.get(col, 0.0)),
                    rule="yuanbao",
                    key=key_fmt % color,
                    label=label,
                    top_name=color,
                    bottom_name=reward_name,
                    fragment=False,
                    variant=color,
                    variant_index=0,
                    variants=(color,),
                ))
        return trades

    def _bottom_looks_like_design(self, screen, column):
        """True when the lower icon has a design-scroll appearance."""
        cx = self.columns[column]
        region = (cx - 140, self.bottom_y - 140, cx + 140, self.bottom_y + 140)
        for name, tpl in self.bottom_templates.items():
            if "设计图" not in str(name):
                continue
            score, _, _ = self._match(screen, tpl, region)
            if score >= self.threshold:
                return True
        return False

    def _bottom_matches_known(self, screen, column):
        cx = self.columns[column]
        region = (cx - 140, self.bottom_y - 140, cx + 140, self.bottom_y + 140)
        for name, tpl in self.bottom_templates.items():
            score, _, _ = self._match(screen, tpl, region)
            if score >= self.threshold:
                return True
        return False

    def find_design_ocr_trades(self, screen, only_design_like=False):
        """Read the bottom label via Windows OCR and match design names."""
        if not self.design_combos:
            return []
        try:
            from .ocr import available, ocr_text, compact
        except Exception:
            return []
        if not available():
            return []
        import tempfile
        trades = []
        self.disabled_design_labels = []
        self.disabled_design_columns = set()
        label_y1, label_y2 = 1500, 1670
        for col, cx in enumerate(self.columns):
            region = (cx - 95, self.top_y - 95, cx + 95, self.top_y + 95)
            score, _, _ = self._match(screen, self.top_yuanbao, region)
            if score < self.threshold:
                continue
            if only_design_like and not self._bottom_looks_like_design(screen, col):
                continue
            x1, x2 = max(0, cx - 180), min(screen.shape[1], cx + 180)
            crop = screen[label_y1:label_y2, x1:x2]
            if crop.size == 0:
                continue
            fd, tmp = tempfile.mkstemp(prefix="qsm_design_%d_" % col, suffix=".png")
            os.close(fd)
            try:
                if not cv2.imwrite(tmp, crop):
                    continue
                text = compact(ocr_text(tmp))
            finally:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            if not text:
                continue
            matched = False
            for combo in self.design_combos:
                name = compact(combo.get("bottom", ""))
                # Require the full design name in the OCR text.  The old
                # "text in name" fallback let a noisy single character match
                # every design and was unsafe for 元宝 exchanges.
                # The last character 图 is sometimes dropped by Windows OCR
                # (observed: 玄铁关节设计图 -> 玄铁关节设计).
                stem = name[:-1] if name.endswith("图") else name
                if name and (name in text or (stem and stem in text)):
                    trades.append(Trade(
                        name=combo.get("bottom", ""),
                        column=col,
                        top_x=cx,
                        top_y=self.top_y,
                        bottom_x=cx,
                        bottom_y=self.bottom_y,
                        top_score=float(score),
                        yuanbao_score=float(score),
                        rule="any",
                        key=combo["key"],
                        label=combo.get("label") or ("元宝 → %s" % combo.get("bottom", "")),
                        top_name="元宝",
                        bottom_name=combo.get("bottom", ""),
                        fragment=False,
                        variant="元宝",
                        variant_index=0,
                        variants=("元宝",),
                    ))
                    matched = True
                    break
            if not matched:
                # Surface a clear reason when a real design is present but
                # its checkbox was not saved/enabled.
                for combo in self.combinations:
                    if combo.get("enabled", True) or "设计图" not in str(combo.get("bottom", "")):
                        continue
                    name = compact(combo.get("bottom", ""))
                    stem = name[:-1] if name.endswith("图") else name
                    if name and (name in text or (stem and stem in text)):
                        if name not in self.disabled_design_labels:
                            self.disabled_design_labels.append(name)
                        self.disabled_design_columns.add(col)
                        break
        return trades

    def find_trades(self, screen):
        """Named combos first, then color-mode equipment/fragments."""
        self.disabled_design_labels = []
        self.disabled_design_columns = set()
        named = self._find_named_trades(screen)
        chosen = {t.column: t for t in named}
        # Design artwork templates are visually similar and were previously
        # mislabeled.  If any enabled design candidate (or a scroll-shaped
        # reward with 元宝 on top) is present, verify the lower label with
        # OCR once; this is rare compared with normal equipment boards.
        design_like = any(
            self.top_is_yuanbao(screen, col)
            and self._bottom_looks_like_design(screen, col)
            for col in range(len(self.columns))
        )
        # Also cover a design whose template is missing/mislabeled: if 元宝
        # is on top and the lower icon is not any known target, OCR it once.
        unknown_yuanbao_reward = any(
            self.top_is_yuanbao(screen, col)
            and not self._bottom_matches_known(screen, col)
            for col in range(len(self.columns))
        )
        if self.design_ocr or design_like or unknown_yuanbao_reward:
            ocr_trades = self.find_design_ocr_trades(
                screen, only_design_like=not (self.design_ocr or design_like))
            # OCR is authoritative when enabled or when a design scroll is
            # present; templates are used for fast non-design boards.
            for trade in ocr_trades:
                chosen[trade.column] = trade
            # If OCR identifies a design whose combo is disabled, do not
            # retain a similar-looking enabled design from template matching.
            # Design artwork is easy to confuse; the label is authoritative.
            for col in self.disabled_design_columns:
                current = chosen.get(col)
                if current and "设计图" in str(current.bottom_name or ""):
                    chosen.pop(col, None)
        if not self.color_mode:
            return [chosen[c] for c in sorted(chosen)]
        colors = self.find_color_trades(screen)
        for trade in colors:
            # Named material/silver rules have priority over the generic
            # color rule.  Only use a color trade when no named rule exists
            # for that column; color is intentionally the last resort.
            if trade.column not in chosen:
                chosen[trade.column] = trade

        def priority(trade):
            key = str(trade.key or "")
            if key.startswith("color_"):
                return 3
            if (key == "银币_任意" or key.startswith("item_")
                    or (trade.top_name in ("内力丹", "培养丹", "天灯")
                        and trade.bottom_name == "元宝")):
                return 0
            if key.startswith("design_"):
                return 1
            return 2

        return sorted(chosen.values(), key=lambda t: (priority(t), t.column))

    def _find_named_trades(self, screen):
        """Generic same-column combos: top item -> bottom item."""
        enabled = [c for c in self.combinations if c.get("enabled", True)]
        top_names = set()
        bottom_names = set()
        has_wildcard = False
        for combo in enabled:
            top_names.update(combo.get("variants") or [combo["top"]])
            if combo["bottom"] == "*":
                has_wildcard = True
            else:
                bottom_names.add(combo["bottom"])
        tops = self.find_top_targets(screen, top_names)
        bottoms = self.find_bottom_targets(screen, None if has_wildcard else bottom_names)
        top_by_col = {t.column: t for t in tops}
        chosen = {}
        for combo in self.combinations:
            if not combo.get("enabled", True):
                continue
            variants = combo.get("variants") or [combo["top"]]
            bottom_name = combo["bottom"]
            for vi, variant in enumerate(variants):
                for col, top in top_by_col.items():
                    if top.name != variant:
                        continue
                    # Fragments can be exchanged for both 元宝 and 银币.
                    bottom = bottoms.get(col)
                    if bottom_name != "*" and (bottom is None or bottom.name != bottom_name):
                        continue
                    exact = bottom_name != "*"
                    # Variant 0 (equipment) must be tried before variant 1 (fragment).
                    rank = (vi, 0 if exact else 1)
                    prev = chosen.get(col)
                    if prev is not None:
                        prev_rank = prev["rank"]
                        if prev_rank < rank:
                            continue
                        if prev_rank == rank and prev["top"].score >= top.score:
                            continue
                    chosen[col] = {
                        "combo": combo, "top": top, "bottom": bottom,
                        "variant": variant, "variant_index": vi,
                        "variants": tuple(variants), "rank": rank,
                    }
        trades = []
        for col in sorted(chosen, key=lambda c: (chosen[c]["variant_index"], c)):
            item = chosen[col]
            combo, top, bottom = item["combo"], item["top"], item["bottom"]
            exact = combo["bottom"] != "*"
            trades.append(Trade(
                name=combo["top"],
                column=col,
                top_x=top.x,
                top_y=top.y,
                bottom_x=bottom.x if bottom else self.columns[col],
                bottom_y=bottom.y if bottom else self.bottom_y,
                top_score=top.score,
                yuanbao_score=bottom.score if bottom else 1.0,
                rule="yuanbao" if exact else "any",
                key=combo["key"],
                label=combo["label"],
                top_name=combo["top"],
                bottom_name=combo["bottom"],
                fragment=top.fragment,
                variant=item["variant"],
                variant_index=item["variant_index"],
                variants=item["variants"],
            ))
        return trades

    def button_is_orange(self, screen, column):
        cx = self.columns[column]
        x1, y1 = cx - 65, self.button_y - 45
        x2, y2 = cx + 65, self.button_y + 45
        x1, y1, x2, y2 = self._clamp_region((x1, y1, x2, y2), screen.shape)
        patch = screen[y1:y2, x1:x2]
        if patch.size == 0:
            return False
        b, g, r = patch[:, :, 0].astype(int), patch[:, :, 1].astype(int), patch[:, :, 2].astype(int)
        mask = (r > 185) & (g > 85) & (g < 235) & (b < 120)
        return float(mask.mean()) >= 0.15

    def annotate(self, screen, trades, page_ok, page_score):
        rgb = cv2.cvtColor(screen, cv2.COLOR_BGR2RGB)
        im = Image.fromarray(rgb)
        d = ImageDraw.Draw(im)
        font = _font(24)
        color = (0, 220, 0) if page_ok else (255, 60, 60)
        d.rectangle([8, 8, 500, 48], fill=(0, 0, 0))
        d.text((16, 12), "page=%s score=%.3f" % (page_ok, page_score), fill=color, font=font)
        for t in trades:
            # top material (give) -> bottom yuanbao (get)
            d.rectangle([t.top_x - 75, t.top_y - 75, t.top_x + 75, t.top_y + 75], outline=(0, 255, 0), width=3)
            d.rectangle([t.bottom_x - 75, t.bottom_y - 75, t.bottom_x + 75, t.bottom_y + 75], outline=(0, 220, 255), width=3)
            d.rectangle([t.top_x - 85, t.top_y - 108, t.top_x + 190, t.top_y - 74], fill=(0, 0, 0))
            target_name = t.bottom_name or ("任意" if t.rule == "any" else "元宝")
            d.text((t.top_x - 80, t.top_y - 106), "%s -> %s" % (t.name, target_name), fill=(0, 255, 0), font=font)
            cx = self.columns[t.column]
            d.rectangle([cx - 70, self.button_y - 45, cx + 70, self.button_y + 45], outline=(255, 220, 0), width=3)
        return im
