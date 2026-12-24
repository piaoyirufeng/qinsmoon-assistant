# -*- coding: utf-8 -*-
"""Phase 2 scheduler: adapters, home navigation, cooldown and one-pass runs."""
from __future__ import print_function

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from bot.config import Config
from bot.modules import configured_modules, ensure_position, run_module
from bot.navigation import GameNavigator

ROOT = Path(__file__).resolve().parent


def load_state(path):
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f).get("tasks", {})
    except Exception:
        return {}


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"updated_at": datetime.now().isoformat(), "tasks": state}
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def due_modules(modules, state, now, ignore_cooldown=False):
    due = []
    for module in modules:
        if not module.enabled:
            continue
        last = float(state.get(module.name, {}).get("last_run", 0) or 0)
        if not ignore_cooldown and last and now - last < module.cooldown:
            continue
        due.append(module)
    due.sort(key=lambda m: -m.priority)
    return due


def main():
    parser = argparse.ArgumentParser(description="统一任务调度器")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--state", default="logs/scheduler_state.json")
    parser.add_argument("--once", action="store_true", help="只跑一轮")
    parser.add_argument("--loop", action="store_true", help="按间隔持续运行")
    parser.add_argument("--interval", type=float, default=30.0)
    parser.add_argument("--max-cycles", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--ignore-cooldown", action="store_true",
                        help="忽略持久化冷却，所有勾选模块本轮都执行")
    parser.add_argument("--reset-state", action="store_true",
                        help="清空调度状态后再运行")
    parser.add_argument("--tasks", default=None,
                        help="JSON map: {\"soul_road\": true, ...}")
    args = parser.parse_args()

    cfg = Config(args.config)
    root = Path(args.config).resolve().parent
    modules = configured_modules(cfg, root)
    if args.tasks:
        import json as _json
        try:
            selected = _json.loads(args.tasks)
            for module in modules:
                if module.name in selected:
                    module.enabled = bool(selected[module.name])
        except Exception:
            pass
    state_path = Path(args.state)
    state = {} if args.reset_state else load_state(state_path)
    cycles = 0

    while True:
        cycles += 1
        now = time.time()
        due = due_modules(modules, state, now, ignore_cooldown=args.ignore_cooldown)
        print("[scheduler] 第 %d 轮，到期任务: %s" %
              (cycles, ", ".join(m.name for m in due) or "无"))
        if args.dry_run:
            for module in due:
                run_module(module, root, dry_run=True)
        else:
            nav = GameNavigator.from_config(cfg, logger=print)
            for module in due:
                print("[scheduler] 执行 %s" % module.name)
                try:
                    max_attempts = 1 + max(0, int(getattr(module, "retries", 0) or 0))
                    code = -1
                    for attempt in range(1, max_attempts + 1):
                        if not ensure_position(cfg, module, nav, logger=print):
                            if not nav.ensure_main():
                                print("[scheduler] 无法回到主城，跳过 %s" % module.name)
                                code = -1
                                break
                            if module.name in ("soul_road", "treasure"):
                                if not ensure_position(cfg, module, nav, logger=print):
                                    print("[scheduler] 回主城后仍无法进入 %s，跳过" % module.name)
                                    code = -1
                                    break
                        code = run_module(module, root)
                        state[module.name] = {
                            "last_run": time.time(),
                            "runs": int(state.get(module.name, {}).get("runs", 0)) + 1,
                            "attempts": attempt,
                            "returncode": code,
                        }
                        if code == 0:
                            break
                        if attempt < max_attempts:
                            print("[scheduler] %s 退出码 %s，2 秒后重试 %d/%d" %
                                  (module.name, code, attempt, max_attempts))
                            time.sleep(2)
                except Exception as exc:
                    state[module.name] = {
                        "last_run": time.time(),
                        "runs": int(state.get(module.name, {}).get("runs", 0)) + 1,
                        "returncode": -1,
                        "error": str(exc),
                    }
                    print("[scheduler] %s 异常: %s" % (module.name, exc))
                save_state(state_path, state)
        if not args.loop or (args.max_cycles and cycles >= args.max_cycles):
            break
        time.sleep(max(1.0, args.interval))
    return 0


if __name__ == "__main__":
    sys.exit(main())
