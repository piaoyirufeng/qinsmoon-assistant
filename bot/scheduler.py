# -*- coding: utf-8 -*-
"""Small persistent task scheduler for the automation skeleton.

Tasks are intentionally simple: each task declares a priority, a cooldown
and a callback.  The scheduler decides what is due, runs exactly one task at
a time, records the result and persists state so a restart can continue.
"""
from __future__ import print_function

import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class TaskContext(object):
    scheduler: object
    now: float
    logger: object = None

    def log(self, message):
        if self.logger:
            self.logger(message)


@dataclass
class Task(object):
    name: str
    run: object
    priority: int = 0
    cooldown_seconds: float = 0.0
    max_runs: int = 0          # 0 means unlimited
    enabled: bool = True
    last_run: float = 0.0
    runs: int = 0
    last_error: str = ""
    last_result: object = None


class TaskScheduler(object):
    def __init__(self, state_path=None, clock=None, logger=None):
        self.tasks = {}
        self.state_path = Path(state_path) if state_path else None
        self.clock = clock or time.time
        self.logger = logger
        self._lock = threading.RLock()
        self._load()

    # ------------------------------------------------------------------ state
    def _load(self):
        if not self.state_path or not self.state_path.exists():
            return
        try:
            with self.state_path.open("r", encoding="utf-8") as f:
                data = json.load(f) or {}
        except Exception as exc:
            self.log("读取调度状态失败: %s" % exc)
            return
        self._saved = data.get("tasks", {}) or {}

    def _apply_saved(self, task):
        saved = getattr(self, "_saved", {}).get(task.name)
        if not saved:
            return
        task.last_run = float(saved.get("last_run", 0) or 0)
        task.runs = int(saved.get("runs", 0) or 0)
        task.last_error = str(saved.get("last_error", "") or "")
        task.last_result = saved.get("last_result")

    def _save(self):
        if not self.state_path:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "tasks": {}}
        for name, task in self.tasks.items():
            data["tasks"][name] = {
                "last_run": round(task.last_run, 3),
                "runs": task.runs,
                "last_error": task.last_error,
                "last_result": task.last_result,
            }
        tmp = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(str(tmp), str(self.state_path))

    # ------------------------------------------------------------------ tasks
    def register(self, task):
        with self._lock:
            if task.name in self.tasks:
                raise ValueError("任务重复注册: %s" % task.name)
            self._apply_saved(task)
            self.tasks[task.name] = task
            return task

    def add(self, name, run, **kwargs):
        return self.register(Task(name=name, run=run, **kwargs))

    def set_enabled(self, name, enabled):
        with self._lock:
            task = self.tasks[name]
            task.enabled = bool(enabled)
            self._save()

    def due(self, now=None):
        now = self.clock() if now is None else float(now)
        result = []
        with self._lock:
            for task in self.tasks.values():
                if not task.enabled:
                    continue
                if task.max_runs and task.runs >= task.max_runs:
                    continue
                if task.last_run and now - task.last_run < task.cooldown_seconds:
                    continue
                result.append(task)
        result.sort(key=lambda t: (-t.priority, t.last_run, t.name))
        return result

    def next_due(self, now=None):
        due = self.due(now)
        return due[0] if due else None

    # ------------------------------------------------------------------ run
    def run_once(self, now=None, dry_run=False):
        now = self.clock() if now is None else float(now)
        task = self.next_due(now)
        if task is None:
            return None
        with self._lock:
            task.last_run = now
            task.runs += 1
        if dry_run:
            self._save()
            return {"task": task.name, "dry_run": True, "ok": None, "result": None}

        context = TaskContext(self, now, self.logger)
        ok = True
        try:
            result = task.run(context)
            task.last_error = ""
            task.last_result = result
        except Exception as exc:
            ok = False
            result = None
            task.last_error = "%s: %s" % (type(exc).__name__, exc)
            self.log("任务 %s 失败: %s" % (task.name, task.last_error))
        self._save()
        return {"task": task.name, "ok": ok, "result": result, "error": task.last_error}

    def run_forever(self, stop_event=None, poll=1.0, max_cycles=None):
        """Run until stop_event is set or max_cycles is reached."""
        stop_event = stop_event or threading.Event()
        cycles = 0
        while not stop_event.is_set():
            result = self.run_once()
            if result is None:
                if stop_event.wait(poll):
                    break
            else:
                self.log("调度结果: %s" % (result,))
            cycles += 1
            if max_cycles and cycles >= max_cycles:
                break
        return cycles

    def snapshot(self):
        with self._lock:
            return {
                "tasks": [
                    {
                        "name": t.name,
                        "enabled": t.enabled,
                        "priority": t.priority,
                        "cooldown_seconds": t.cooldown_seconds,
                        "runs": t.runs,
                        "max_runs": t.max_runs,
                        "last_run": t.last_run,
                        "last_error": t.last_error,
                    }
                    for t in sorted(self.tasks.values(), key=lambda t: -t.priority)
                ]
            }

    def log(self, message):
        if self.logger:
            self.logger(message)
