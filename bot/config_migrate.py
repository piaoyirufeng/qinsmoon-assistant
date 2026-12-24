# -*- coding: utf-8 -*-
"""Migrate old config.yaml / gui_settings.json across releases."""
from __future__ import print_function

import copy
import datetime
import json
from pathlib import Path

import yaml

SCHEMA = 2


def _load_yaml(path):
    with Path(path).open("r", encoding="utf-8-sig") as f:
        return yaml.safe_load(f) or {}


def _save_yaml(path, data):
    with Path(path).open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)


def _merge_missing(dst, src):
    for key, value in src.items():
        if key not in dst:
            dst[key] = copy.deepcopy(value)
        elif isinstance(dst[key], dict) and isinstance(value, dict):
            _merge_missing(dst[key], value)


def _backup(path):
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = Path(str(path) + ".bak_%s" % stamp)
    if Path(path).exists():
        dst.write_bytes(Path(path).read_bytes())
    return dst


def _has_missing(dst, src):
    for key, value in src.items():
        if key not in dst:
            return True
        if isinstance(dst[key], dict) and isinstance(value, dict):
            if _has_missing(dst[key], value):
                return True
    return False


def migrate_config(root):
    """Upgrade old config and add keys introduced by newer releases."""
    root = Path(root)
    current_path = root / "config.yaml"
    default_path = root / "config.default.yaml"
    if not current_path.exists() or not default_path.exists():
        return None
    try:
        current = _load_yaml(current_path)
        default = _load_yaml(default_path)
    except Exception:
        return None
    try:
        schema = int(current.get("config_schema", 1))
    except (TypeError, ValueError):
        schema = 1

    # A user config from an older release can already be schema=2 while
    # lacking a whole new section (for example automation.pages). Merge
    # missing keys even when the numeric schema did not change.
    if schema >= SCHEMA:
        if not _has_missing(current, default):
            return None
        backup = _backup(current_path)
        _merge_missing(current, default)
        _save_yaml(current_path, current)
        return {
            "from_schema": schema,
            "to_schema": schema,
            "backup": str(backup),
            "combinations": len((current.get("screen") or {}).get("combinations", {}) or {}),
        }

    backup = _backup(current_path)
    old_screen = current.get("screen", {}) or {}
    old_combos = old_screen.get("combinations", {}) or {}
    new_screen = default.get("screen", {}) or {}
    new_combos = new_screen.get("combinations", {}) or {}

    _merge_missing(current, default)

    behavior = current.setdefault("behavior", {})
    # The old default enabled debug screenshots; disable it for migrated users.
    behavior["save_debug_screenshots"] = False
    behavior["debug_screenshot_keep_runs"] = 3

    screen = current.setdefault("screen", {})
    screen["color_mode"] = True
    screen["color_groups"] = copy.deepcopy(new_screen.get("color_groups", ["green", "blue", "purple"]))
    if "top_yuanbao_template" not in screen:
        screen["top_yuanbao_template"] = new_screen.get("top_yuanbao_template", "")

    # Keep only combinations supported by the new schema. Stale equipment /
    # fragment keys are dropped; old enabled choices are preserved.
    kept = {}
    for key, item in new_combos.items():
        entry = copy.deepcopy(item)
        if key in old_combos:
            entry["enabled"] = bool(old_combos[key].get("enabled", entry.get("enabled", False)))
        else:
            # New silver-producing combos are the point of the upgrade; turn
            # them on for migrated users. Other new combos stay opt-in.
            entry["enabled"] = key.startswith("silver_") and bool(entry.get("enabled", True))
        kept[key] = entry
    screen["combinations"] = kept
    screen["enabled"] = {key: bool(item.get("enabled", False)) for key, item in kept.items()}

    # New reward/design recognition fields must exist even for old configs.
    for key in ("claim_confirm_template", "claim_confirm_threshold",
                "claim_done_template", "claim_done_threshold",
                "claim_buttons"):
        if key in (default.get("soul_road", {}) or {}):
            current.setdefault("soul_road", {})[key] = copy.deepcopy(default["soul_road"][key])
    if "wending" in default:
        current.setdefault("wending", {})
        _merge_missing(current["wending"], default["wending"])

    current["config_schema"] = SCHEMA
    _save_yaml(current_path, current)

    # Old gui_settings may contain keys for removed combinations.
    settings_path = root / "gui_settings.json"
    if settings_path.exists():
        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8-sig") or "{}")
        except Exception:
            settings = {}
        if isinstance(settings.get("combos"), dict):
            settings["combos"] = {
                key: bool(settings["combos"].get(key, False)) for key in kept
            }
        settings["color_groups"] = copy.deepcopy(screen["color_groups"])
        settings_path.write_text(
            json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    return {
        "from_schema": schema,
        "to_schema": SCHEMA,
        "backup": str(backup),
        "combinations": len(kept),
    }
