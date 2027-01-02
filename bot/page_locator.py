# -*- coding: utf-8 -*-
"""Read-only page and anchor recognition for manual-positioning mode.

This module can only inspect the current screenshot:

- recognize which known page is on screen;
- locate configured anchors/buttons on that same screen;
- tap an anchor that is already visible (for in-page task controls).

It deliberately has no page graph, swiping, scrolling search, auto-return,
auto-enter, or fixed entry fallback. Entering the required game page is the
user's responsibility.
"""
from __future__ import print_function

import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from bot.device import AdbDevice
from bot.vision import imread_unicode


@dataclass
class PageTemplate(object):
    path: str
    image: object
    region: tuple = None
    threshold: float = 0.82
    scales: tuple = (1.0,)
    priority: int = 0


@dataclass
class PageMatch(object):
    page: str
    score: float
    x: int
    y: int
    width: int
    height: int
    priority: int = 0

    @property
    def center(self):
        return (int(self.x + self.width / 2), int(self.y + self.height / 2))


@dataclass
class AnchorSpec(object):
    name: str
    template: PageTemplate = None
    base: str = None
    point: tuple = None
    offset: tuple = (0, 0)
    region: tuple = None
    threshold: float = 0.85


@dataclass
class AnchorHit(object):
    name: str
    x: int
    y: int
    score: float
    source: str = "template"


def _region_of(screen, region):
    if not region:
        h, w = screen.shape[:2]
        return screen, 0, 0
    x1, y1, x2, y2 = [int(v) for v in region]
    h, w = screen.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    return screen[y1:y2, x1:x2], x1, y1


def _match(screen, template, region=None, threshold=0.82, scales=(1.0,)):
    """Return (score, center_x, center_y, width, height) or None."""
    roi, ox, oy = _region_of(screen, region)
    if roi.size == 0 or template is None or getattr(template, "size", 0) == 0:
        return None
    best = None
    for scale in scales or (1.0,):
        if abs(scale - 1.0) < 1e-6:
            tpl = template
        else:
            tpl = cv2.resize(template, None, fx=scale, fy=scale,
                             interpolation=cv2.INTER_AREA)
        th, tw = tpl.shape[:2]
        if th > roi.shape[0] or tw > roi.shape[1] or th < 4 or tw < 4:
            continue
        result = cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED)
        _, score, _, max_loc = cv2.minMaxLoc(result)
        if best is None or score > best[0]:
            x, y = max_loc
            best = (float(score), ox + x + tw // 2, oy + y + th // 2, tw, th)
    if best is None or best[0] < threshold:
        return None
    return best


class PageRecognizer(object):
    """Template-based classifier for the page currently displayed."""

    def __init__(self, pages, threshold=0.82):
        self.pages = pages
        self.threshold = float(threshold)

    @classmethod
    def from_config(cls, cfg):
        default_threshold = float(cfg.get("automation.page_threshold", 0.82))
        default_scales = tuple(float(v) for v in cfg.get("automation.page_scales", [1.0]))
        pages = {}
        raw = cfg.get("automation.pages", {}) or {}
        for name, node in raw.items():
            if isinstance(node, str):
                node = {"templates": [node]}
            templates = node.get("templates", []) if isinstance(node, dict) else []
            if isinstance(templates, str):
                templates = [templates]
            # One template can be used to prove that the page is active.
            # Keep templates[] for multi-state pages.
            if not templates and isinstance(node, dict) and node.get("check_button"):
                templates = [node["check_button"]]
            threshold = float(node.get("threshold", default_threshold))
            scales = tuple(float(v) for v in node.get("scales", default_scales))
            priority = int(node.get("priority", 0))
            region = node.get("region")
            if region:
                region = tuple(int(v) for v in region)
            loaded = []
            for rel in templates:
                path = cfg.resolve(rel)
                if not path.exists():
                    raise FileNotFoundError("页面模板不存在: %s" % path)
                loaded.append(PageTemplate(
                    path=str(path), image=imread_unicode(path),
                    region=region, threshold=threshold, scales=scales,
                    priority=priority,
                ))
            if loaded:
                pages[name] = loaded
        return cls(pages, default_threshold)

    def recognize(self, screen):
        best = None
        for name, templates in self.pages.items():
            for tpl in templates:
                found = _match(screen, tpl.image, tpl.region, tpl.threshold, tpl.scales)
                if not found:
                    continue
                score, x, y, w, h = found
                # Specific pages get a small boost so an overlay wins over
                # the background page that is still visible.
                rank = score + tpl.priority / 100.0
                if best is None or rank > best[0]:
                    best = (rank, PageMatch(name, score, x, y, w, h, tpl.priority))
        return best[1] if best else None

    def page_names(self):
        return sorted(self.pages.keys())


class AnchorLocator(object):
    """Find named controls from anchor templates or relative offsets."""

    def __init__(self, anchors, threshold=0.85):
        self.anchors = anchors
        self.threshold = float(threshold)
        self._cache = {}

    @classmethod
    def from_config(cls, cfg):
        default_threshold = float(cfg.get("automation.anchor_threshold", 0.85))
        default_scales = tuple(float(v) for v in cfg.get("automation.anchor_scales", [1.0]))
        anchors = {}
        raw = cfg.get("automation.anchors", {}) or {}
        for name, node in raw.items():
            if isinstance(node, str):
                node = {"template": node}
            node = node if isinstance(node, dict) else {}
            template = None
            rel = node.get("template")
            if rel:
                path = cfg.resolve(rel)
                if not path.exists():
                    raise FileNotFoundError("锚点模板不存在: %s" % path)
                template = PageTemplate(
                    path=str(path), image=imread_unicode(path),
                    region=tuple(int(v) for v in node["region"]) if node.get("region") else None,
                    threshold=float(node.get("threshold", default_threshold)),
                    scales=tuple(float(v) for v in node.get("scales", default_scales)),
                )
            point = node.get("point")
            if point:
                point = (int(point[0]), int(point[1]))
            offset = node.get("offset", [0, 0])
            offset = (int(offset[0]), int(offset[1]))
            anchors[name] = AnchorSpec(
                name=name, template=template, base=node.get("base"),
                point=point, offset=offset,
                region=tuple(int(v) for v in node["region"]) if node.get("region") else None,
                threshold=float(node.get("threshold", default_threshold)),
            )
        return cls(anchors, default_threshold)

    def _locate(self, name, screen, seen):
        if name in seen:
            raise RuntimeError("锚点循环引用: %s" % " -> ".join(list(seen) + [name]))
        spec = self.anchors.get(name)
        if spec is None:
            raise KeyError("未配置锚点: %s" % name)

        if spec.base:
            base = self._locate(spec.base, screen, seen | {name})
            return AnchorHit(name, base.x + spec.offset[0], base.y + spec.offset[1],
                             base.score, source=spec.base)
        if spec.point:
            return AnchorHit(name, spec.point[0] + spec.offset[0],
                             spec.point[1] + spec.offset[1], 1.0, source="point")
        if spec.template is None:
            raise RuntimeError("锚点既没有模板也没有 base/point: %s" % name)

        found = _match(screen, spec.template.image, spec.template.region,
                       spec.template.threshold, spec.template.scales)
        if not found:
            return None
        score, x, y, _, _ = found
        return AnchorHit(name, x + spec.offset[0], y + spec.offset[1], score,
                         source="template")

    def locate(self, name, screen):
        key = (name, id(screen))
        if key in self._cache:
            return self._cache[key]
        hit = self._locate(name, screen, set())
        self._cache[key] = hit
        return hit

    def locate_all(self, screen, names=None):
        result = {}
        for name in names or self.anchors.keys():
            try:
                hit = self.locate(name, screen)
            except Exception:
                hit = None
            if hit:
                result[name] = hit
        return result

    def clear_cache(self, screen=None):
        if screen is None:
            self._cache.clear()
        else:
            self._cache = {k: v for k, v in self._cache.items() if k[1] != id(screen)}


class PageLocator(object):
    """Current-screen recognition facade used by manual-positioning modules.

    It exposes only screenshot, page recognition, anchor lookup and tapping a
    visible in-page anchor. There is intentionally no navigation method.
    """

    def __init__(self, device, pages, anchors, logger=None, wait=0.6):
        self.device = device
        self.pages = pages
        self.anchors = anchors
        self.log = logger or (lambda msg: None)
        self.wait = float(wait)

    @classmethod
    def from_config(cls, cfg, device=None, logger=None):
        device = device or AdbDevice(
            cfg.get("device.adb", "auto"),
            cfg.get("device.serial", "127.0.0.1:16416"),
            connect=bool(cfg.get("device.connect", True)),
        )
        return cls(device, PageRecognizer.from_config(cfg),
                   AnchorLocator.from_config(cfg), logger=logger)

    def screenshot(self):
        return self.device.screenshot()

    def current_page(self, screen=None):
        return self.pages.recognize(screen if screen is not None else self.screenshot())

    def anchor(self, name, screen=None):
        screen = screen if screen is not None else self.screenshot()
        return self.anchors.locate(name, screen)

    def tap_anchor(self, name, screen=None, press_ms=100):
        """Tap an anchor already visible on the current screen."""
        hit = self.anchor(name, screen)
        if not hit:
            return None
        self.device.tap(hit.x, hit.y, press_ms)
        time.sleep(self.wait)
        return hit

    def wait_page(self, name, timeout=10.0, interval=0.5):
        """Wait for the visible page to become ``name``; never clicks."""
        deadline = time.time() + float(timeout)
        last = None
        while time.time() < deadline:
            match = self.current_page()
            last = match
            if match and match.page == name:
                return match
            time.sleep(interval)
        return last if last and last.page == name else None

    def probe(self, anchor_names=None):
        screen = self.screenshot()
        match = self.current_page(screen)
        hits = self.anchors.locate_all(screen, anchor_names)
        return {
            "page": match.page if match else None,
            "page_score": round(match.score, 4) if match else None,
            "anchors": {
                name: {"x": hit.x, "y": hit.y, "score": round(hit.score, 4)}
                for name, hit in hits.items()
            },
        }
