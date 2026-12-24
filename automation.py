# -*- coding: utf-8 -*-
"""CLI for the page-recognition / anchor / scheduler skeleton."""
from __future__ import print_function

import argparse
import json
import sys
from pathlib import Path

from bot.config import Config
from bot.navigation import AnchorLocator, GameNavigator, PageRecognizer
from bot.scheduler import TaskScheduler


def load_nav(cfg):
    return GameNavigator.from_config(cfg, logger=lambda m: print("[nav] " + m))


def cmd_probe(args):
    cfg = Config(args.config)
    nav = load_nav(cfg)
    result = nav.probe(anchor_names=args.anchor or None)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_list(args):
    cfg = Config(args.config)
    pages = PageRecognizer.from_config(cfg)
    anchors = AnchorLocator.from_config(cfg)
    state = Path(args.state)
    scheduler = TaskScheduler(state_path=state)
    payload = {
        "pages": pages.page_names(),
        "anchors": sorted(anchors.anchors.keys()),
        "scheduler": scheduler.snapshot(),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_locate(args):
    cfg = Config(args.config)
    nav = load_nav(cfg)
    names = args.anchor or ([n for n in nav.anchors.anchors if n.startswith("main_")]
                            if args.all else [])
    result = {}
    if args.scan and args.scroll and len(names) > 1:
        hits, screens = nav.locate_all_scroll(names, args.scroll)
        for name, hit in hits.items():
            result[name] = (
                {"x": hit.x, "y": hit.y, "score": round(hit.score, 4)}
                if hit else None
            )
        result["_scenes"] = len(screens)
    else:
        # Individual searches are slower but reliable when scenes are close
        # together; the one-pass scanner can skip a narrow carousel page.
        for name in names:
            hit = nav.find_anchor(name, scroll=args.scroll)
            result[name] = (
                {"x": hit.x, "y": hit.y, "score": round(hit.score, 4)}
                if hit else None
            )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_route(args):
    from bot.navigation import NavigationGraph
    cfg = Config(args.config)
    nav = load_nav(cfg)
    graph = NavigationGraph.from_config(cfg)
    current = nav.current_page()
    payload = {
        "current": current.page if current else None,
        "target": args.to,
        "route": [],
    }
    if current:
        route = graph.path(current.page, args.to)
        payload["route"] = [{"from": s.source, "tap": s.anchor, "to": s.target,
                             "scroll": s.scroll}
                            for s in (route or [])]
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.execute and payload["route"]:
        done = graph.navigate(nav, args.to)
        print(json.dumps({"executed": [s.anchor for s in done]},
                         ensure_ascii=False, indent=2))
    return 0


def cmd_schedule(args):
    scheduler = TaskScheduler(state_path=Path(args.state))
    if args.register_soul:
        from bot.tasks_impl import register_soul_road
        register_soul_road(scheduler, args.config)
    payload = scheduler.snapshot()
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.once:
        result = scheduler.run_once(dry_run=True)
        print(json.dumps({"once": result}, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="秦时明月小助手自动化骨架")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--state", default="logs/scheduler_state.json")
    sub = parser.add_subparsers(dest="cmd")

    p = sub.add_parser("probe", help="截图并识别当前页面/锚点")
    p.add_argument("--anchor", action="append", help="只检测指定锚点")
    p.set_defaults(func=cmd_probe)

    p = sub.add_parser("list", help="列出页面、锚点和调度任务")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("locate", help="定位主城模块锚点")
    p.add_argument("--anchor", action="append", help="锚点名称，可重复")
    p.add_argument("--all", action="store_true", help="扫描所有 main_ 锚点")
    p.add_argument("--scroll", default="main_city", help="滚动配置名")
    p.add_argument("--scan", action="store_true", help="先扫描所有场景再批量匹配（更快，可能跳过窄场景）")
    p.set_defaults(func=cmd_locate)

    p = sub.add_parser("route", help="规划/执行页面路线")
    p.add_argument("--to", default="soul_road")
    p.add_argument("--execute", action="store_true", help="实际点击执行路线")
    p.set_defaults(func=cmd_route)

    p = sub.add_parser("schedule", help="查看调度骨架状态")
    p.add_argument("--once", action="store_true", help="试运行一个到期任务")
    p.add_argument("--register-soul", action="store_true", help="注册魂道任务")
    p.set_defaults(func=cmd_schedule)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
