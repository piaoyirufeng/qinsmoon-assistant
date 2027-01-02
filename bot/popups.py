# -*- coding: utf-8 -*-
"""Uniform popup detection for game dialogs.

The detector combines OCR keywords with optional anchor templates.  Modules
can ask "what is blocking the screen?" before clicking anything, instead of
each one hard-coding a confirmation point.
"""
from __future__ import print_function

from dataclasses import dataclass


@dataclass
class PopupState(object):
    kind: str
    text: str = ""
    anchor: object = None
    confidence: float = 0.0


class PopupDetector(object):
    def __init__(self, cfg, recognition, anchor_locator, logger=None):
        self.cfg = cfg
        self.rec = recognition
        self.anchors = anchor_locator
        self.log = logger or (lambda m: None)
        self.rules = cfg.get("popups", {}) or {}

    def detect(self, screen):
        # OCR keyword states first (reward/no-spirit/buy etc.).
        kind, text = self.rec.popup_kind(screen)
        if kind:
            rule = self.rules.get(kind, {}) or {}
            anchor = None
            anchor_name = str(rule.get("anchor") or "")
            if anchor_name and self.anchors is not None:
                anchor = self.anchors.locate(anchor_name, screen)
            return PopupState(kind, text, anchor, 0.8)
        # Optional anchor-only states (for popups with no readable text).
        for kind, rule in self.rules.items():
            if not isinstance(rule, dict):
                continue
            anchor_name = str(rule.get("anchor") or "")
            if not anchor_name or self.anchors is None:
                continue
            hit = self.anchors.locate(anchor_name, screen)
            if hit:
                return PopupState(kind, "", hit, hit.score)
        return None

    def confirm(self, locator, state):
        """Click the state's configured confirm anchor, if present."""
        if state and state.anchor:
            locator.device.tap(state.anchor.x, state.anchor.y, 100)
            return True
        return False
