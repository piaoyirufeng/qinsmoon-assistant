# -*- coding: utf-8 -*-
"""Strict current-page preconditions for manual-positioning mode.

Every module calls these helpers before its first game click. When the game
is not already on the required page the helper raises ManualPageError without
swiping, pressing Back, or tapping any fallback entry.
"""
from __future__ import print_function

import time


class ManualPageError(RuntimeError):
    """Raised when the user has not positioned the game on the required page."""


def require_page(locator, page_key, label, hint="", anchors=(), timeout=1.5, settle=0.3):
    """Return the current screenshot if the required page is visible.

    Recognition is read-only. ``anchors`` are optional extra evidence for
    pages whose full-page template can be stale; a visible in-page anchor
    (for example the ten-draw button on the recruit page) is enough.
    """
    deadline = time.time() + max(0.0, float(timeout))
    last_page = None
    while True:
        screen = locator.screenshot()
        match = locator.current_page(screen)
        last_page = match.page if match else None
        if last_page == page_key:
            return screen
        for name in anchors:
            if locator.anchor(name, screen):
                return screen
        if time.time() >= deadline:
            break
        time.sleep(settle)
    message = "请先手动进入“%s”页面后再启动（当前识别：%s）。" % (
        label, last_page or "未识别")
    if hint:
        message += " " + str(hint)
    raise ManualPageError(message)
