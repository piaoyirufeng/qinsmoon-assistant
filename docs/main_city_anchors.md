# 主城锚点清单

页面识别使用固定“商城”HUD，能跨横向场景识别主城；模块锚点通过红色竖牌模板定位。

## 已配置锚点

| 锚点 | 显示名 | 所属场景 |
|---|---|---|
| `main_challenge` | 挑战 | 主城 |
| `main_warehouse` | 仓库 | 主城 |
| `main_arena` | 擂台 | 主城 |
| `main_guild` | 帮会 | 主城 |
| `main_disciple` | 弟子 | 主城 |
| `main_explore` | 探索 | 主城 |
| `main_shenya` | 蜃牙 | 主城 |
| `main_money_tree` | 摇钱树 | 室内 |
| `main_soul` | 战魂 | 室内 |
| `main_equipment` | 戎装 | 室内 |
| `main_six_hall` | 六堂 | 室内 |
| `main_gold_toad` | 金蟾 | 室内 |
| `main_penglai` | 蓬莱 | 蓬莱 |
| `main_town` | 小镇 | 蓬莱 |
| `main_battlefield` | 战场 | 蓬莱 |
| `main_inscription` | 铭文 | 蓬莱 |

模板目录：

```text
assets/anchors/main/<name>.png
```

## 扫描命令

```bat
python automation.py locate --all --scroll main_city
python automation.py locate --anchor main_arena --scroll main_city
```

## 当前结果

已实测定位成功的锚点：

```text
挑战、仓库、擂台、弟子、探索、蜃牙
摇钱树、战魂、戎装、六堂、金蟾
蓬莱、小镇、战场、铭文
```

`帮会` 所在场景与默认画面重叠，粗滑容易跳过，已把主城滚动改成小步滑动（`step: 260`）。室内是最左侧独立页面 `main_interior`，需要先到边界，再执行 `distance: 1200` 的长滑动，可能需要多次（`count: 3`）。

## 后续模块接入

每个模块的点击入口直接使用对应锚点：

```python
hit = nav.tap_anchor("main_warehouse", scroll="main_city")
```

参数 `scroll="main_city"` 会在当前画面找不到时自动左右滑屏，找到后点击。
