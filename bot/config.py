# -*- coding: utf-8 -*-
from __future__ import print_function

from pathlib import Path

import yaml


class Config(object):
    """Small wrapper around config.yaml with dotted lookups and path resolution."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        self.root = self.path.parent
        # Older installed configs can be schema=2 but lack newer sections
        # such as automation.pages. Ensure those keys before any module
        # builds its page recognizer.
        if self.path.name == "config.yaml":
            try:
                from bot.config_migrate import migrate_config
                migrate_config(self.root)
            except Exception:
                pass
        with self.path.open("r", encoding="utf-8") as f:
            self.data = yaml.safe_load(f) or {}

    def get(self, dotted, default=None):
        node = self.data
        for key in dotted.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def resolve(self, value):
        p = Path(value)
        if p.is_absolute():
            return p
        return (self.root / p).resolve()

    def target_templates(self):
        return dict(self.get("screen.targets", {}) or {})

    def __repr__(self):
        return "Config(%s)" % self.path
