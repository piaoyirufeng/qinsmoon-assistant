# 自动化托管骨架

当前实现的是最小可运行内核：

```text
截图
  → 页面识别（PageRecognizer）
  → 锚点定位（AnchorLocator）
  → 点击/等待（GameNavigator）
  → 任务调度（TaskScheduler）
```

## 1. 页面识别

在 `config.yaml` 中加入：

```yaml
automation:
  enabled: false
  page_threshold: 0.82
  anchor_threshold: 0.85
  page_scales: [1.0, 0.95, 1.05]
  anchor_scales: [1.0, 0.95, 1.05]
  pages:
    soul_road:
      templates:
        - assets/pages/soul_road.png
      threshold: 0.82
    main_city:
      templates:
        - assets/pages/main_city.png
```

`templates` 可以放多张，任意一张匹配成功即可。

## 2. 锚点定位

```yaml
automation:
  anchors:
    soul_challenge:
      template: assets/anchors/soul_challenge.png
      offset: [0, 0]

    soul_target_1:
      base: soul_challenge
      offset: [-330, -420]

    soul_target_2:
      base: soul_challenge
      offset: [0, -420]
```

规则：

- `template`：全屏或指定 `region` 内寻找模板
- `base`：从另一个锚点推导
- `offset`：相对基准点的像素偏移
- `point`：固定坐标，仅用于临时兜底
- `region`：限制搜索区域，减少误匹配
- `scales`：多尺度匹配，适配不同分辨率

推荐让所有按钮都基于同一个页面锚点推导，不要到处写绝对坐标。

## 3. 代码调用

```python
from bot.config import Config
from bot.navigation import GameNavigator

cfg = Config("config.yaml")
nav = GameNavigator.from_config(cfg)

probe = nav.probe()
print(probe["page"])
print(probe["anchors"]["soul_challenge"])

hit = nav.tap_anchor("soul_challenge")
```

## 4. 任务调度

```python
from bot.scheduler import TaskScheduler

scheduler = TaskScheduler("logs/scheduler_state.json")

def soul_road(ctx):
    # 这里接入现有的 soul_road.py
    return "soul_road done"

scheduler.add(
    "soul_road",
    soul_road,
    priority=20,
    cooldown_seconds=600,
    max_runs=5,
)
scheduler.run_forever()
```

调度器特性：

- 优先级
- 冷却时间
- 最大执行次数
- 失败记录，不阻塞其他任务
- 状态持久化到 JSON，重启后继续

## 5. CLI

```bat
python automation.py list
python automation.py probe
python automation.py probe --anchor soul_challenge
python automation.py schedule
python automation.py schedule --once
```

`probe` 需要能连接到模拟器；`list` 不需要截图。

## 6. 主城到魂道路线

已加入页面图：

```text
主城 --擂台--> 擂台菜单 --论剑--> 论剑页面 --狩魂--> 狩魂页面 --魂道--> 魂道页面
```

配置：

```yaml
automation:
  routes:
    - {from: main_city, anchor: arena_entry, to: arena_menu}
    - {from: arena_menu, anchor: arena_tab, to: arena_page}
    - {from: arena_page, anchor: hunt_entry, to: hunt}
    - {from: hunt, anchor: soul_tab, to: soul_road}
```

只规划、不点击：

```bat
python automation.py route --to soul_road
```

实际执行：

```bat
python automation.py route --to soul_road --execute
```

魂道调度任务默认会先自动走到魂道页面，再启动挑战。

## 7. 横向滚动页面

主城可以左右滑动，锚点支持先滑屏再定位：

```yaml
automation:
  scrolls:
    main_city:
      direction: both
      region: [0, 400, 1440, 2300]
      max_swipes: 3
      swipe_ms: 500
      settle: 0.7
```

```yaml
automation:
  routes:
    - {from: main_city, anchor: arena_entry, to: arena_menu, scroll: main_city}
```

含义：

- `direction: right`：查看右侧，手指向左滑
- `direction: left`：查看左侧，手指向右滑
- `direction: both`：两侧都尝试
- `region`：滑动的有效区域，避开顶部 HUD 和底部按钮
- 只有当前画面找不到锚点时才滑动，找到后立即点击

主城页面模板使用固定的“商城”HUD，不依赖中间场景位置；擂台入口仍由“擂台”锚点定位。

最左侧的室内界面不是主城轮播的一部分，而是独立页面 `main_interior`。进出需要先滑到边界，再执行长距离滑动：

```yaml
pages:
  main_interior:
    templates: [assets/pages/main_interior.png]
    priority: 15

routes:
  - from: main_city
    to: main_interior
    swipe: left
    distance: 1200
    edge: true
    count: 3
  - from: main_interior
    to: main_city
    swipe: right
    distance: 1200
    count: 3
```

- `edge: true`：先小步滑到主城边界
- `distance`：越过边界的长滑动距离
- `count`：边界可能需要多次长滑
- 到达目标页面立即停止，不会无限滑动

## 8. 魂道已接入示例

当前配置已把魂道页面和 5 个挑战位接入骨架：

```yaml
automation:
  pages:
    soul_road:
      templates:
        - assets/templates/soul_guard.png
  anchors:
    soul_guard:
      template: assets/templates/soul_guard.png
    soul_challenge_1:
      point: [540, 920]
```

查看：

```bat
python automation.py list
python automation.py schedule --register-soul --once
```

`schedule --register-soul --once` 只做调度试运行，不会真正启动魂道。

## 9. 当前边界

- 页面模板和锚点模板需要先从实机截图裁剪
- 还没有把魂道/禁地/日常全部注册成任务
- 还没有自动生成页面跳转图
- 调度器只负责“何时执行”，具体任务逻辑仍在原脚本中

下一步应逐个任务迁移：

```text
页面识别
→ 锚点定位
→ 任务封装
→ 注册到调度器
```
