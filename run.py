# -*- coding: utf-8 -*-
from __future__ import print_function

import argparse
import sys
from pathlib import Path

# Allow running as `python run.py` from any cwd.
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bot.config import Config
from bot.adb_serial import normalize_serial
from bot.device import AdbDevice
from bot.treasure import TreasureBot
from bot.vision import TemplateMatcher


def split_names(text):
    return [x.strip() for x in text.replace("，", ",").split(",") if x.strip()]


def parse_args():
    p = argparse.ArgumentParser(
        description="秦时明月·禁地寻宝：银币下方任意可换；天灯/培养丹需下方元宝；点下方“换”。"
    )
    p.add_argument("--config", default=str(ROOT / "config.yaml"), help="配置文件路径")
    p.add_argument("--live", action="store_true", help="真实点击；不加则只识别不点击")
    p.add_argument("--dry-run", action="store_true", help="强制只看不点（覆盖配置）")
    p.add_argument("--once", action="store_true", help="只处理当前版面，不刷新")
    p.add_argument("--max-exchanges", type=int, default=None, help="本次连续兑换次数，默认 0=不限")
    p.add_argument("--max-refreshes", type=int, default=None, help="刷新次数安全上限，默认 2000；0=不限")
    p.add_argument("--max-exchange-failures", type=int, default=None, help="连续几次兑换异常后停止，默认 0=失败时跳过本列并继续重试")
    p.add_argument("--max-runtime-minutes", type=float, default=None, help="最长运行分钟数，默认 180；0=不限")
    p.add_argument("--target-contribution", type=int, default=None, help="目标贡献值，达到后停止；0=不启用")
    p.add_argument("--contribution-check-interval", type=int, default=None, help="每多少次兑换检查一次贡献值，默认 10")
    p.add_argument("--contribution-near-target", type=int, default=None, help="距目标不超过该值时改为每次检查，默认 500")
    p.add_argument("--combos", default=None, help="启用的兑换组合 key，逗号分隔，例如 银币_任意,天灯_元宝")
    p.add_argument("--enable", default=None, help="兼容旧版：按上方材料名启用")
    p.add_argument("--disable", default=None, help="兼容旧版：按上方材料名禁用")
    p.add_argument("--click-ms", type=int, default=None, help="点击按压时长（毫秒），默认 80")
    p.add_argument("--fast-mode", action="store_true", help="快速模式：缩短确认/刷新等待")
    p.add_argument("--color-groups", default=None, help="颜色兑换元宝：green,blue,purple；空字符串关闭")
    p.add_argument("--color-silver-groups", default=None, help="颜色兑换银币：green,blue,purple；空字符串关闭")
    p.add_argument("--serial", default=None, help="覆盖 ADB serial，例如 127.0.0.1:16416")
    p.add_argument("--adb", default=None, help="覆盖 adb.exe 路径")
    p.add_argument("--no-navigate", action="store_true", help="不自动进入禁地/集市页面")
    p.add_argument("--version", action="store_true", help="显示版本")
    return p.parse_args()


def main():
    args = parse_args()
    if args.version:
        from bot import __version__
        print(__version__)
        return 0

    try:
        from bot.config_migrate import migrate_config
        migrate_config(ROOT)
    except Exception as exc:
        print("配置迁移失败（继续使用原配置）: %s" % exc)

    cfg = Config(args.config)
    behavior = cfg.data.setdefault("behavior", {})
    if args.max_exchanges is not None:
        behavior["max_exchanges"] = args.max_exchanges
    if args.max_refreshes is not None:
        behavior["max_refreshes"] = args.max_refreshes
    if args.max_exchange_failures is not None:
        behavior["max_exchange_failures"] = args.max_exchange_failures
    if args.max_runtime_minutes is not None:
        behavior["max_runtime_minutes"] = args.max_runtime_minutes
    if args.fast_mode:
        behavior["fast_mode"] = True
    if args.click_ms is not None:
        behavior["click_ms"] = args.click_ms
    if args.target_contribution is not None:
        behavior["target_contribution"] = args.target_contribution
    if args.contribution_check_interval is not None:
        behavior["contribution_check_interval"] = max(1, args.contribution_check_interval)
    if args.contribution_near_target is not None:
        behavior["contribution_near_target"] = max(0, args.contribution_near_target)

    color_groups = None
    color_groups_silver = None
    if args.color_groups is not None:
        color_groups = [g for g in split_names(args.color_groups) if g in ("green", "blue", "purple")]
        cfg.data.setdefault("screen", {})["color_groups"] = color_groups
    if args.color_silver_groups is not None:
        color_groups_silver = [g for g in split_names(args.color_silver_groups) if g in ("green", "blue", "purple")]
        cfg.data.setdefault("screen", {})["color_groups_silver"] = color_groups_silver
    if color_groups is not None or color_groups_silver is not None:
        screen_cfg = cfg.data.setdefault("screen", {})
        screen_cfg["color_mode"] = bool(color_groups or color_groups_silver)
        screen_cfg["color_groups"] = color_groups if color_groups is not None else list(screen_cfg.get("color_groups") or [])
        screen_cfg["color_groups_silver"] = (
            color_groups_silver if color_groups_silver is not None
            else list(screen_cfg.get("color_groups_silver") or [])
        )

    all_targets = list(cfg.target_templates().keys())
    enabled = dict(cfg.get("screen.enabled", {}) or {})
    combo_keys = []
    if args.combos is not None:
        combo_keys = split_names(args.combos)
        if not combo_keys and not color_groups and not color_groups_silver:
            print("[错误] --combos 不能为空（除非已启用花纹颜色兑换）")
            return 2
        cfg.data.setdefault("screen", {})["enabled_combos"] = combo_keys
    if args.enable and args.disable:
        print("[错误] --enable 和 --disable 不能同时使用")
        return 2
    if args.enable:
        names = split_names(args.enable)
        unknown = [n for n in names if n not in all_targets]
        if unknown:
            print("[错误] 未知组合: %s；可用: %s" % (", ".join(unknown), ", ".join(all_targets)))
            return 2
        enabled = {name: False for name in all_targets}
        for name in names:
            enabled[name] = True
    if args.disable:
        names = split_names(args.disable)
        unknown = [n for n in names if n not in all_targets]
        if unknown:
            print("[错误] 未知组合: %s；可用: %s" % (", ".join(unknown), ", ".join(all_targets)))
            return 2
        for name in names:
            enabled[name] = False
    active_targets = [name for name in all_targets if bool(enabled.get(name, True))]
    if not active_targets and not color_groups and not color_groups_silver:
        print("[错误] 所有识别组合都被关闭，至少保留一个")
        return 2
    cfg.data.setdefault("screen", {})["enabled"] = enabled

    adb_path = args.adb or cfg.get("device.adb", "auto")
    serial = normalize_serial(args.serial or cfg.get("device.serial", "127.0.0.1:16416"))
    connect = bool(cfg.get("device.connect", True))
    live = bool(args.live) or (not bool(cfg.get("behavior.dry_run", True)) and not args.dry_run)
    if args.dry_run:
        live = False

    print("=" * 60)
    print("秦时明月 · 禁地寻宝自动兑换")
    print("模式: %s" % ("LIVE 真实点击" if live else "DRY-RUN 只看不点"))
    print("配置: %s" % cfg.path)
    print("设备: %s" % serial)
    if color_groups:
        names = {"green": "绿色", "blue": "蓝色", "purple": "紫色"}
        print("颜色兑换: 顶部 %s 花纹 → 底部元宝" % " / ".join(names.get(g, g) for g in color_groups))
    elif combo_keys:
        combo_cfg = cfg.get("screen.combinations", {}) or {}
        labels = []
        for key in combo_keys:
            item = combo_cfg.get(key, {}) if isinstance(combo_cfg, dict) else {}
            labels.append(item.get("label") or key)
        print("组合: %s" % ", ".join(labels))
    else:
        print("目标: %s" % ", ".join(active_targets))
    target_exchanges = int(cfg.get("behavior.max_exchanges", 0))
    if target_exchanges > 0:
        print("本次运行: 连续兑换 %d 次后自动停止" % target_exchanges)
    else:
        print("本次运行: 不限兑换次数")
    target_contribution = int(cfg.get("behavior.target_contribution", 0))
    if target_contribution > 0:
        print("目标贡献值: %d（达到后自动停止）" % target_contribution)
    print("规则: 按控制台启用的「上方道具 → 下方目标」组合兑换；点下方“换”")
    print("=" * 60)

    device = AdbDevice(adb_path, serial, connect=connect)
    vision = TemplateMatcher(cfg)
    if not args.no_navigate:
        try:
            from treasure_nav import TreasureNavigator
            nav = TreasureNavigator(cfg, device=device, logger=print)
            label, _ = nav.open()
            print("已进入活动页面: %s" % label)
        except Exception as exc:
            print("[导航警告] %s" % exc)
    bot = TreasureBot(cfg, device, vision, live=live)

    try:
        bot.run(once=args.once)
    except KeyboardInterrupt:
        print("\n用户中断")
        return 130
    except Exception as exc:
        print("\n[错误] %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
