# -*- coding: utf-8 -*-
"""Page recognition and anchor-based UI positioning.

This is the first layer of the automation core:

    screenshot -> page recognizer -> anchor locator -> tap

Coordinates are never assumed to be absolute.  An anchor is found by a
template (or derived from another anchor), so a resolution/UI offset only
needs one anchored element to recover the rest of the controls.
"""
from __future__ import print_function

import time
from dataclasses import dataclass, field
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


@dataclass
class RouteStep(object):
    source: str
    anchor: str
    target: str
    scroll: str = None
    swipe: str = None
    distance: int = 0
    edge: bool = False
    count: int = 1


@dataclass
class ScrollSpec(object):
    """Describes how to pan a horizontally scrollable page."""
    name: str
    direction: str = "right"   # right: look right; left: look left; both: try both
    region: tuple = None
    max_swipes: int = 4
    swipe_ms: int = 500
    settle: float = 0.7
    step: int = 0              # 0 = use 76% of region width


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
    """Template-based page classifier with optional per-page regions."""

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
            # ALAS-style Page.check_button: one template used to prove that
            # the page is active. Keep templates[] for multi-state pages.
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
                # Specific pages get a small boost so an overlay (arena menu)
                # wins over the main-city background that is still visible.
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


class NavigationGraph(object):
    """Page graph: named pages connected by anchor clicks."""

    def __init__(self, steps):
        self.steps = list(steps)

    @classmethod
    def from_config(cls, cfg):
        steps = []
        for item in cfg.get("automation.routes", []) or []:
            if not isinstance(item, dict):
                continue
            source = str(item.get("from", "")).strip()
            anchor = str(item.get("anchor", "")).strip()
            target = str(item.get("to", "")).strip()
            scroll = str(item.get("scroll", "") or "").strip() or None
            swipe = str(item.get("swipe", "") or "").strip() or None
            distance = int(item.get("distance", 0) or 0)
            edge = bool(item.get("edge", False))
            count = max(1, int(item.get("count", 1) or 1))
            if source and target and (anchor or swipe):
                steps.append(RouteStep(source, anchor, target, scroll, swipe, distance, edge, count))
        return cls(steps)

    def path(self, start, target):
        """Return the shortest list of RouteStep, or None."""
        if start == target:
            return []
        queue = [(start, [])]
        visited = {start}
        while queue:
            page, path = queue.pop(0)
            for step in self.steps:
                if step.source != page or step.target in visited:
                    continue
                next_path = path + [step]
                if step.target == target:
                    return next_path
                visited.add(step.target)
                queue.append((step.target, next_path))
        return None

    def navigate(self, nav, target, start=None, timeout=12.0):
        """Execute the shortest route without using the Android back key."""
        current = nav.current_page()
        if current is None:
            raise RuntimeError("当前页面无法识别，不能规划路线")
        if current.page == target:
            return []
        route = self.path(current.page, target)
        if route is None:
            raise RuntimeError("没有从 %s 到 %s 的页面路线" % (current.page, target))
        done = []
        for step in route:
            page = nav.current_page()
            if page is None or page.page != step.source:
                raise RuntimeError("预期在 %s，实际为 %s" %
                                   (step.source, page.page if page else "unknown"))
            if step.swipe:
                nav.swipe_page(step.swipe, step.distance or 900, edge=step.edge,
                               stop_page=step.target, count=step.count)
            elif step.scroll and hasattr(nav, "tap_anchor"):
                hit = nav.tap_anchor(step.anchor, scroll=step.scroll)
                if not hit:
                    raise RuntimeError("找不到页面锚点: %s" % step.anchor)
            else:
                hit = nav.tap_anchor(step.anchor)
                if not hit:
                    raise RuntimeError("找不到页面锚点: %s" % step.anchor)
            match = nav.wait_page(step.target, timeout=timeout)
            if match is None:
                raise RuntimeError("点击 %s 后没有进入 %s" % (step.anchor, step.target))
            done.append(step)
        return done


class GameNavigator(object):
    """Thin facade tying device screenshots to page/anchor recognition."""

    def __init__(self, device, pages, anchors, logger=None, wait=0.6, scrolls=None):
        self.device = device
        self.pages = pages
        self.anchors = anchors
        self.log = logger or (lambda msg: None)
        self.wait = float(wait)
        self.scrolls = scrolls or {}

    @classmethod
    def from_config(cls, cfg, device=None, logger=None):
        device = device or AdbDevice(
            cfg.get("device.adb", "auto"),
            cfg.get("device.serial", "127.0.0.1:16416"),
            connect=bool(cfg.get("device.connect", True)),
        )
        scrolls = {}
        for name, node in (cfg.get("automation.scrolls", {}) or {}).items():
            node = node if isinstance(node, dict) else {}
            region = node.get("region")
            scrolls[name] = ScrollSpec(
                name=name,
                direction=str(node.get("direction", "right")),
                region=tuple(int(v) for v in region) if region else None,
                max_swipes=max(1, int(node.get("max_swipes", 4))),
                swipe_ms=max(120, int(node.get("swipe_ms", 500))),
                settle=float(node.get("settle", 0.7)),
                step=max(0, int(node.get("step", 0))),
            )
        return cls(device, PageRecognizer.from_config(cfg),
                   AnchorLocator.from_config(cfg), logger=logger, scrolls=scrolls)

    def screenshot(self):
        return self.device.screenshot()

    def current_page(self, screen=None):
        return self.pages.recognize(screen if screen is not None else self.screenshot())

    def anchor(self, name, screen=None):
        screen = screen if screen is not None else self.screenshot()
        return self.anchors.locate(name, screen)

    def _swipe_look(self, screen, spec, direction):
        h, w = screen.shape[:2]
        region = spec.region or (0, int(h * 0.08), w, int(h * 0.92))
        x1, y1, x2, y2 = [int(v) for v in region]
        y = (y1 + y2) // 2
        travel = int(spec.step) if spec.step else int((x2 - x1) * 0.76)
        cx = (x1 + x2) // 2
        if direction == "left":
            # Look left: finger moves right.
            sx, ex = cx - travel // 2, cx + travel // 2
        else:
            # Look right: finger moves left.
            sx, ex = cx + travel // 2, cx - travel // 2
        self.log("左右滑屏寻找锚点: %s direction=%s" % (spec.name, direction))
        self.device.swipe(sx, y, ex, y, spec.swipe_ms)
        time.sleep(spec.settle)
        return self.screenshot()

    @staticmethod
    def _screen_fingerprint(screen):
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        return cv2.resize(gray, (64, 36), interpolation=cv2.INTER_AREA).astype(np.int16)

    def swipe_page(self, direction, distance=900, duration_ms=500, settle=0.8, edge=False,
                   stop_page=None, count=1):
        """Long swipe used at a known page boundary.

        With edge=True, first pan to the corresponding edge of the current
        carousel, then perform the longer boundary swipe.
        """
        screen = self.screenshot()
        if edge:
            spec = self.scrolls.get("main_city")
            if spec is not None:
                last = self._screen_fingerprint(screen)
                for _ in range(spec.max_swipes):
                    screen = self._swipe_look(screen, spec, direction)
                    if stop_page:
                        current = self.pages.recognize(screen)
                        if current and current.page == stop_page:
                            return screen
                    fp = self._screen_fingerprint(screen)
                    if float(np.mean(np.abs(last - fp))) < 3.0:
                        break
                    last = fp
        h, w = screen.shape[:2]
        y = int(h * 0.5)
        cx = w // 2
        d = int(distance)
        if direction == "left":
            sx, ex = cx - d // 2, cx + d // 2
        else:
            sx, ex = cx + d // 2, cx - d // 2
        for _ in range(max(1, int(count))):
            self.device.swipe(max(0, sx), y, min(w - 1, ex), y, duration_ms)
            time.sleep(settle)
            screen = self.screenshot()
            if stop_page:
                current = self.pages.recognize(screen)
                if current and current.page == stop_page:
                    return screen
        return screen

    def scan_screens(self, scroll_name, max_screens=10, threshold=6.0):
        """Collect unique horizontal scenes once, avoiding repeated swipes."""
        spec = self.scrolls.get(str(scroll_name))
        if spec is None:
            return [self.screenshot()]
        screens = [self.screenshot()]
        prints = [self._screen_fingerprint(screens[0])]

        def add(screen):
            fp = self._screen_fingerprint(screen)
            for old in prints:
                if float(np.mean(np.abs(old - fp))) < threshold:
                    return False
            screens.append(screen)
            prints.append(fp)
            return True

        directions = ["right", "left"] if spec.direction == "both" else [spec.direction]
        for direction in directions:
            scanned = 0
            for _ in range(max(1, int(max_screens))):
                screen = self._swipe_look(screens[-1], spec, direction)
                if not add(screen):
                    break
                scanned += 1
            if len(directions) > 1 and direction != directions[-1]:
                # Return to the start so the opposite direction can reveal
                # scenes on the other side instead of stopping at the origin.
                back = "left" if direction == "right" else "right"
                for _ in range(scanned):
                    self._swipe_look(screens[-1], spec, back)
        return screens

    def locate_all_scroll(self, names, scroll_name, max_screens=10):
        """Match many anchors against the unique scenes of a scrollable page."""
        screens = self.scan_screens(scroll_name, max_screens=max_screens)
        result = {}
        for name in names:
            hit = None
            for screen in screens:
                hit = self.anchors.locate(name, screen)
                if hit:
                    break
            result[name] = hit
        return result, screens

    def find_anchor(self, name, screen=None, scroll=None):
        """Find an anchor, optionally panning a scrollable page first."""
        screen = screen if screen is not None else self.screenshot()
        hit = self.anchors.locate(name, screen)
        if hit:
            return hit
        if not scroll:
            return None
        spec = scroll if isinstance(scroll, ScrollSpec) else self.scrolls.get(str(scroll))
        if spec is None:
            return None
        directions = ["left", "right"] if spec.direction == "both" else [spec.direction]
        for direction in directions:
            limit = spec.max_swipes if len(directions) == 1 else spec.max_swipes * 2
            for _ in range(limit):
                screen = self._swipe_look(screen, spec, direction)
                hit = self.anchors.locate(name, screen)
                if hit:
                    return hit
        return None

    def tap_anchor(self, name, screen=None, press_ms=100, scroll=None):
        hit = self.find_anchor(name, screen, scroll)
        if not hit:
            return None
        self.device.tap(hit.x, hit.y, press_ms)
        time.sleep(self.wait)
        return hit

    def wait_page(self, name, timeout=10.0, interval=0.5):
        deadline = time.time() + float(timeout)
        last = None
        while time.time() < deadline:
            match = self.current_page()
            last = match
            if match and match.page == name:
                return match
            time.sleep(interval)
        return last if last and last.page == name else None

    def ensure_main(self, max_steps=6, wait=1.2):
        """Return to the main city without blind taps on a loading screen.

        The bottom-right corner is "更多" on the main city, not "返回".
        Tapping it while page recognition is transiently None can open the
        More menu instead of returning home, so wait for a stable page and
        never tap that corner when the current page is main/unknown.
        """
        for _ in range(max_steps):
            page = self.current_page()
            if page and page.page == "main_city":
                return True
            if page is None:
                # Loading transition: wait for recognition instead of
                # blindly pressing the bottom-right "更多" area.
                for _ in range(6):
                    time.sleep(0.5)
                    page = self.current_page()
                    if page and page.page == "main_city":
                        return True
                continue
            screen = self.screenshot()
            h, w = screen.shape[:2]
            if page.page == "arena_menu":
                # The arena overlay has no bottom return control. Tapping
                # the arena entry again closes it back to the main city.
                self.device.tap_plain(913, 985)
            else:
                # Known non-main page: all of them expose 返回 at bottom-right.
                self.device.tap_plain(int(w * 0.86), int(h * 0.96))
            # Poll for the destination page; a screenshot immediately after
            # the tap is often still the old/loading page.
            for _ in range(6):
                time.sleep(0.4)
                page = self.current_page()
                if page and page.page == "main_city":
                    return True
                if page and page.page not in (None,):
                    break
            time.sleep(max(0.2, wait - 2.4))
        page = self.current_page()
        return bool(page and page.page == "main_city")

    def probe(self, anchor_names=None):
        screen = self.screenshot()
        page = self.pages.recognize(screen)
        hits = self.anchors.locate_all(screen, anchor_names)
        return {
            "page": page.page if page else None,
            "page_score": round(page.score, 4) if page else None,
            "anchors": {
                name: {"x": hit.x, "y": hit.y, "score": round(hit.score, 4)}
                for name, hit in hits.items()
            },
        }
