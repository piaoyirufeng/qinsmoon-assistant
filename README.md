# 秦时明月小助手（禁地兑换 + 魂道 + 问鼎）

## v1.6.4 手动定位模式

**本版本已彻底移除自动导航、统一调度和测试版。** 每个操作只校验当前游戏画面，页面不符时会直接报错退出且不会点击；不会自动进入页面、返回主城、滑动主城或活动标签。请先在游戏中手动进入对应页面，再在控制台点击对应操作的开始按钮：

| 操作 | 启动前必须手动停在 |
|---|---|
| 禁地兑换 | 活动中的“禁地寻宝”或当前季节集市页面 |
| 魂魄招募 | “招募弟子”页面 |
| 魂魄兑换 | “魂魄兑换”页面 |
| 魂道挑战 | 魂道页面（5 个对手） |
| 问鼎挑战 | 问鼎挑战页面（主城 → 擂台 → 论剑 → 问鼎） |
| 代行司 | “代行司”页面（主城/室内 → 更多 → 代行司） |
| 材料月卡 | 活动中的“材料月卡”页面 |
| 超值月卡 | 活动中的“超值月卡”页面 |

月卡拆为材料月卡/超值月卡两个独立操作；魂魄拆为魂魄招募/魂魄兑换两个独立操作。多页面流程不再由脚本自动切换。

当前提供以下操作：

- **禁地兑换**：可按上方道具组合兑换，也可按绿/蓝/紫背景色直接换元宝
- **魂魄招募 / 魂魄兑换**：分界面执行，互不自动切换
- **魂道挑战**：5 个目标里选战力最低的挑战
- **问鼎挑战**：开始挑战、跳过战斗、购买次数、领取奖励
- **代行司**：额外补充体力后执行代行
- **材料月卡 / 超值月卡**：分别领取

禁地兑换规则：

> 每个组合都是“上方道具 → 下方目标”，点下方“换”。
>
> 当前支持：银币→下方任意、元宝→6 种机关兽设计图、绿色/蓝色/紫色道具→元宝。
>
> **元宝兑换目标只保留设计图，典籍不参与。** 200 次刷新统计见 [docs/刷新统计.md](docs/刷新统计.md)。
>
> 兑换失败/材料不足时自动关闭该组合并继续，不再直接停止。

脚本是 ALAS 风格的独立视觉循环：`ADB 截图 -> OpenCV 模板匹配 -> 点下方“换” -> 确认弹窗 -> 没有组合就刷新`。不读取游戏内存，不修改游戏文件，也不需要 root。

**推荐用控制台：双击 `启动小助手.bat`**，在浏览器里调参数、开关组合、开始/停止、看日志。所有操作都从左侧菜单进入；启动前请先在游戏中手动停在对应页面。

> 第一次使用时，所有兑换组合默认关闭；至少手动开启一个组合后才能开始兑换。
>
> 魂道达到目标挑战次数后，统一领取一次天灯位置的连胜奖励，直到没有可领取项。

第一次使用请直接看：[使用教程.html](使用教程.html)。

**默认一次启动不限兑换次数**，不会因为兑换满 100 次就退出；连续 3 次兑换异常会自动停止。

> v0.3 更新：`max_exchanges` 默认改为 `0`（不限次数）；仍保留 `max_refreshes: 2000` 和 `max_runtime_minutes: 180` 作为安全上限，防止异常时无限跑。
>
> v0.3.1 更新：已移除**内力丹**组合，只兑换 银币 / 天灯 / 培养丹。
>
> v0.4 更新：新增组合开关 `screen.enabled` / `--enable` / `--disable`；点击改为 `80ms` + 轮询加速。
>
> v0.5 更新：参照 ALAS WebUI 的侧边栏/总览式布局，重做**浏览器控制台**：总览、运行设置、日志、帮助四个页面，可调参数、开关组合、开始/停止、实时看日志。
>
> v0.6 更新：银币改为特殊规则——**上方银币 + 下方任意材料**都可换；天灯/培养丹仍要求下方是元宝。
>
> v0.6.1 更新：所有 `adb.exe` 子进程改为隐藏窗口启动，修复运行过程中疯狂闪代码窗口的问题。
>
> v0.6.2 更新：新增**目标贡献值**，读取画面上的“当前贡献值”，达到目标后自动停止；控制台增加对应设置和当前贡献显示。
>
> v0.7.0 更新：新增**魂道自动挑战**独立模块和控制台页面；自动读取 5 个目标战力，选择最低的挑战，结算后点“返回”继续。魂道与禁地兑换互斥。
>
> v0.8.0 更新：脚本更名为**秦时明月小助手**，控制台分为“禁地兑换 / 魂道挑战”两个模块；魂道新增**最高战力**、**目标挑战次数**、**5 次免费刷新**。最低目标高于最高战力时先刷新，5 次用完后再高也强行挑战最低。
>
> v0.9.0 更新：总览改成 ALAS 风格“**任务列表 + 运行日志**”；新增**设备连接**页，自动识别 MuMu 实例和 ADB 地址，支持复制、全选、直接选用。
>
> v0.9.1 更新：魂道增加容错：战力分帧重读、允许 3/5 成功、结算等待 15 秒、自动按返回键关弹窗、ADB 掉线重连；无法恢复时保存现场截图并干净停止，不再直接异常中断。
>
> v0.9.2 更新：修复挑战超时后反复按返回键、把游戏按出“退出游戏”确认框的问题；现在识别并点击“取消”，且一次恢复流程最多只按一次返回。
>
> v0.9.3 更新：新增 ALAS 风格远程更新：控制台左下角“检查更新”可检查 GitHub Releases 或 latest.json，显示更新说明，一键下载并替换程序，保留配置、日志和 ADB 设置。\n>\n> v0.9.4 更新：新增问鼎挑战模块；禁地兑换支持绿色/蓝色/紫色花纹颜色模式；设计图改用 Windows 中文 OCR 识别；移除失效装备/碎片组合；魂道统一领奖支持多入口并自动确认。

### 设计参考

- 参考 `C:\Users\24222\Desktop\AzurLaneAutoScript` 的 WebUI 信息层级：左侧导航、顶部状态栏、总览卡片、配置页、日志页。
- 没有直接复用 ALAS 的 `Device / OCR / 任务` 代码：ALAS 的模块与《碧蓝航线》的界面、资源、任务强绑定，禁地寻宝需要独立的视觉模板和状态机。
- 因此采用“独立进程 + 本地 Web 控制台”的方式，保留现有识别和点击逻辑，只重做控制层。

---

## 1. 实机验证（已按你的截图改好）

你的示例：第 3 列上方 `培养丹 x1`，下方 `元宝 x5`。

实机结果：

| 项目 | 兑换前 | 兑换后 |
| --- | --- | --- |
| 元宝 | `599031` | `599036`（+5） |
| 贡献 | `5682` | `5687`（+5） |
| 第 3 列按钮 | 橙色“换” | 灰色“已换” |

也就是说：点**下方元宝的“换”**，会消耗上方的培养丹，获得 `元宝 x5`，同时贡献 `+5`。

识别效果（绿框=上方材料，青框=下方元宝，黄框=要点的“换”）：

![检测示例](docs/detection_example.png)

兑换后的“已换”状态：

![兑换示例](docs/exchange_example.png)

其他实机数据：

- 刷新按钮是**付费刷新**：`-50 元宝 / +100 贡献`。
- 刷新后如果出现“天灯/培养丹 + 元宝”，或“银币 + 任意下方材料”，脚本会停下来兑换，不会直接刷走。
- 实测 `银币(上) -> 元宝(下)` 也能正常兑换并变成“已换”。
- 离线回归测试 **10/10 通过**，覆盖天灯、培养丹、银币、贡献值数字识别、魂道 5 目标战力识别，以及“银币下方任意”“组合开关”“内力丹已排除”“下方是材料时不能误换”的规则。

---

## 2. 目录

```text
qinsmoon_treasure_bot/
├─ control_panel.py           # 浏览器控制台服务（推荐）
├─ panel_html.py              # 控制台页面（总览/设置/日志/帮助）
├─ 启动小助手.bat              # 双击打开控制台（推荐）
├─ 秦时明月小助手.bat          # 旧名字，兼容保留
├─ 启动控制台.bat              # 旧名字，兼容保留
├─ 检查更新.bat                # 更新控制台
├─ 使用教程.html               # 图文教程
├─ 首次使用.txt                # 三步上手
├─ 查找ADB地址.bat             # 列出 MuMu 实例和游戏所在端口
├─ gui.bat                    # 控制台启动器
├─ updater.py                 # 更新器（保留用户数据）
├─ build_package.py           # 生成整合包/更新包
├─ soul_road.py               # 魂道挑战入口（需手动停在魂道页）
├─ wending.py                 # 问鼎挑战入口（需手动停在问鼎页）
├─ daixing.py                 # 代行司入口（需手动停在代行司页）
├─ month_card.py              # 材料月卡/超值月卡（--mode material|super）
├─ hunpo.py                   # 魂魄招募/魂魄兑换（--mode recruit|exchange）
├─ run.py                     # 命令行入口
├─ run.bat                    # 双击运行（默认 dry-run）
├─ run_live.bat               # 双击运行（真实点击）
├─ config.yaml                # 坐标、模板、刷新上限
├─ requirements.txt
├─ bot/
│  ├─ config.py
│  ├─ adb_detect.py           # MuMu 实例 / ADB 地址识别
│  ├─ device.py               # ADB 截图 / 长按点击
│  ├─ digits.py               # 贡献值 / 魂道战力数字识别
│  ├─ vision.py               # 上方材料 + 下方元宝/任意 + 同列配对
│  ├─ page_locator.py         # 只读当前画面识别与锚点定位（无导航）
│  ├─ manual.py               # 手动定位页面校验（不符直接拒绝）
│  └─ treasure.py             # 状态机：兑换 -> 确认 -> 刷新
├─ assets/console_icon.png    # 控制台/浏览器图标
├─ assets/favicon.ico         # favicon
├─ assets/templates/
│  ├─ target_银币.png         # 上方材料（顶行模板）
│  ├─ target_天灯.png         # 上方材料
│  ├─ target_培养丹.png       # 上方材料
│  ├─ bottom_yuanbao.png      # 下方元宝（底行模板）
│  ├─ page_guard.png          # 右上角“贡献领奖”，页面校验
│  ├─ confirm_button.png      # 弹窗“确认”
│  ├─ soul_guard.png          # 魂道页面校验
│  └─ soul_return.png         # 魂道结算“返回”
├─ assets/power_digits/       # 魂道战力数字补充样本
├─ tools/crop_template.py     # UI 改版后重新裁模板
├─ tools/find_adb.py          # 自动查找 MuMu ADB 地址
├─ tests/test_detection.py    # 离线回归测试
└─ docs/                      # 示例截图
```

> 注意：上方材料图标和下方元宝图标的背景不同，模板必须分别从**顶行**和**底行**裁。不要拿底行的材料图标去识别顶行。银币规则不依赖下方图标，所以下方是任意材料都能换。

---

## 3. 安装

### 3.1 依赖

- Python 3.8+（本机也用 ALAS 自带的 Python 3.7.6 验证过）
- `opencv-python`、`numpy`、`Pillow`、`PyYAML`

```powershell
cd qinsmoon_treasure_bot
python -m pip install -r requirements.txt
```

如果本机已经装了 ALAS，`run.bat` 会优先使用：

```text
%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe
```

这个环境已经带 `cv2 / numpy / PIL / yaml`，可以直接跑。本机 `python` 可能指向 Microsoft Store 占位程序，直接双击 `run.bat` 最稳。

### 3.2 MuMu 设置

1. 分辨率设为 `1440 x 2560`（脚本按这个分辨率标定，运行时会检查）。
2. 开启 ADB；本机实例端口是 `16416`。
3. 确认连接：

```powershell
adb connect 127.0.0.1:16416
adb devices
```

看到 `127.0.0.1:16416  device` 即可。

### 3.3 ADB 地址怎么获取

ADB 地址的格式是：

```text
IP:端口
```

MuMu 一般就是：

```text
127.0.0.1:16384   # 第一个实例
127.0.0.1:16416   # 第二个实例
```

最省事的方法：双击项目里的：

```text
查找ADB地址.bat
```

它会列出 MuMu 所有实例和端口，并且标出哪个实例正在运行秦时明月：

```text
127.0.0.1:16416    mCurrentFocus=... cc.thedream.qinsmoon.zf.x7sy ...  <-- 游戏在这里
```

也可以手动运行：

```powershell
& "E:\MuMu Player 12\nx_main\MuMuManager.exe" info -v all
```

在输出里找 `adb_host_ip` 和 `adb_port`，拼成：

```text
127.0.0.1:16416
```

把这串填到控制台的“ADB 地址”，或者改 `config.yaml`：

```yaml
device:
  serial: "127.0.0.1:16416"
```

`device.adb: auto` 会自动查找 ALAS 自带 adb、MuMu 的 adb 或 PATH 里的 adb；找不到时改成完整路径：

```yaml
device:
  adb: "E:\\MuMu Player 12\\nx_main\\adb.exe"
```

---

## 4. 启动前：把游戏停在“禁地寻宝”页面

本版本所有模块都**不自动导航**，禁地兑换需要你先把画面手动停在这里：

1. 主城点“活动”。
2. 在顶部活动图标栏**慢慢向左滑**，每次约 300~400px，不要快速大滑，否则会跳过“禁地寻宝”。
3. 看到“禁地寻宝”图标后点进去。
4. 确认画面显示“当前元宝 / 当前贡献值 / 刷新时间”。

然后保持这个页面，运行脚本。

---

## 5. 运行

### 5.1 控制台（推荐）

双击：

```text
C:\Users\24222\Documents\deepseek-harness\default-workspace\qinsmoon_treasure_bot\秦时明月小助手.bat
```

会自动打开浏览器控制台（默认 `http://127.0.0.1:8767`）：

![控制台](docs/control_panel.png)

总览左侧是**手动任务**与运行信息（禁地兑换快捷开始、完成后通知、状态/时长等），右侧是**运行日志**（自动滚动、日志目录、清空）。总览不再有自动调度；所有任务都必须先在游戏中手动进入对应页面。

禁地兑换页：

![禁地兑换](docs/control_panel_settings.png)

可以在里面调：

- 兑换次数（0=不限）
- 刷新次数（0=不限）
- 最长运行分钟
- 连续异常停止次数
- 点击按压毫秒数
- ADB 地址
- 正式运行 / 试运行
- 兑换组合开关（银币/天灯/培养丹）

按钮：

- **开始运行**：正式运行会弹确认，确认后才真实点击。
- **停止**：停止当前脚本。
- **保存设置**：保存到 `gui_settings.json`，不改 `config.yaml` 的注释。
- **打开日志目录 / 清空日志**
- **关闭控制台**：停止脚本并关闭本地控制台服务。

如果浏览器没有自动弹出，手动打开：

```text
http://127.0.0.1:8767
```

如果端口被占用，会自动换到下一个端口；控制台已经开着一个时，再双击只会打开已有页面。旧版控制台不会复用，新版会换一个端口启动。

如果双击后浏览器没有反应，用调试方式启动看错误：

```text
gui.bat --debug
```

### 5.2 先 Dry-run（只看不点，推荐）

双击 `run.bat`，或：

```powershell
python run.py
```

输出示例：

```text
发现组合: 培养丹(上)->元宝(下) col2 top=1.000 bottom=0.996
DRY-RUN: 不点击。确认无误后加 --live 运行。
```

调试开关开启时才会在 `logs/shots_*/` 保存带框截图；默认关闭，并自动只保留最近 3 次运行。

### 5.3 只兑换当前版面一次

```powershell
python run.py --live --once
```

适合第一次真机验证：只处理当前版面的组合，不刷新。

### 5.4 正式循环：默认不限兑换次数

双击 `run_live.bat`，或：

```powershell
python run.py --live
```

现在**不再限制兑换 100 次**：

- 一次启动会一直跑，不会因为兑换满 100 次就退出。
- 中间没有目标就自动刷新，不会因为刷新到 100 次就退出。
- 每兑换一次会打印进度：`兑换进度: 已完成 37 次`。
- 连续 **3 次**兑换异常（点了“换”但没变成“已换”、没弹确认等）会自动停止并报错。
- 可设置**目标贡献值**：读取画面“当前贡献值”，达到后自动停止。
- 仍保留两个安全上限：`180 分钟` 和 `2000 次刷新`，防止异常时无限跑；把这两个设为 `0` 才是完全不限。

逻辑：

```text
截图
  ├─ 银币在上方（下方任意） / 天灯培养丹在上方且同列下方是元宝
  │    -> 点下方“换” -> 点“确认”
  │    -> 兑换次数 +1，打印进度，继续处理同版面的其他组合
  └─ 没有这种组合 -> 点“刷新” -> 等待 -> 重新截图

达到目标贡献值 -> 停止
达到 180 分钟 / 2000 次刷新 -> 停止
连续兑换异常 3 次 -> 自动停止并报错
```

常用参数：

```powershell
python run.py --live                                      # 默认：不限兑换次数
python run.py --live --target-contribution 5000           # 贡献到 5000 自动停
python run.py --live --max-exchanges 100                  # 只想跑 100 次
python run.py --live --max-exchanges 0 --max-refreshes 0 --max-runtime-minutes 0  # 全部不限
python run.py --live --max-exchange-failures 1            # 第一次异常就停
python run.py --live --once
python run.py --dry-run
python run.py --serial 127.0.0.1:16416
```

### 5.5 组合开关（只识别其中几个）

在 [config.yaml](qinsmoon_treasure_bot/config.yaml) 里：

```yaml
screen:
  enabled:
    银币: true
    天灯: true
    培养丹: true
```

改成 `false` 就完全不识别、不兑换该材料。

也可以临时用命令行：

```powershell
python run.py --live --enable 银币,培养丹    # 只跑这两个
python run.py --live --disable 天灯          # 关掉天灯
```

### 5.6 点击速度

默认已经调快：

- 按压 `80ms`，不再用 120ms。
- 点“换”后不再固定等 1 秒，而是每 `0.12s` 截图轮询，确认弹窗一出现就点。
- 点“确认”后也轮询“已换”状态，出现就继续下一个。
- 刷新后轮询版面变化，变了就继续。

实机测试一次兑换约 2 秒完成。如果偶尔点不动：

```yaml
behavior:
  click_ms: 100      # 或 120
  confirm_timeout: 1.5
  exchange_timeout: 1.5
```

### 5.7 跑离线测试

```powershell
python tests/test_detection.py
```

---

### 5.8 魂道自动挑战

控制台左侧进入“魂道挑战”页面：

![魂道控制台](docs/control_panel_soul.png)

启动前手动进入：

```text
主城 → 擂台 → 狩魂 → 魂道（看到 5 个对手的页面）
```

然后点“开始魂道”。模块会：

> 页面不符时会直接报错退出，不进行任何挑战或导航；本版本不会自动进入魂道或返回主城。

1. 读取 5 个对手的战力（支持 `亿` / `万`；小于 1 亿、只显示数字的按“万”处理）。
2. 如果最低战力 **高于“最高战力”**，先点“刷新对手”。
3. 免费刷新最多用 **5 次**；5 次用完后，即使还高于最高战力，也强行挑战当前最低。
4. 点最低目标的“挑战”，等结算弹窗，点“返回”。
5. 返回后会自动换 5 个新对手，继续按上面的规则选。
6. 达到“目标挑战次数”自动停止。
7. 容错：战力会分几帧重读，5 个目标里至少 3 个读到就继续；结算最多等 15 秒；页面卡住会自动等、按返回键关弹窗、重连 ADB。确实恢复不了时保存 `logs/soul_fail_*.png` 并干净停止，不再直接异常退出。

控制台里的三个参数：

- **最高战力（亿）**：例如 `3.5` 表示 3.5 亿；`0` = 不限制。
- **目标挑战次数**：例如 `10`；`0` = 不限。
- **免费刷新次数**：默认 `5`。

命令行也可以单独跑：

```powershell
python soul_road.py --dry-run                          # 只识别战力，不挑战
python soul_road.py --max-power 3.5 --dry-run          # 看会不会刷新
python soul_road.py --max-challenges 10                # 打 10 次停
python soul_road.py --max-power 3.5 --free-refreshes 5 # 高于 3.5 亿先刷新
```

**魂道和禁地兑换不能同时运行**。控制台启动其中一个时，如果另一个还在运行，会提示先停止。

### 5.9 设备连接 / ADB 地址识别

控制台左侧进入 **设备连接**：

![设备连接](docs/adb_page.png)

- **重新识别**：读取 MuMuManager 的实例端口和 `adb devices`。
- 列表显示实例名、`127.0.0.1:端口`、在线/未启动、当前游戏是否在前台。
- **复制**：复制该行 ADB 地址。
- **使用**：把地址写入当前 ADB 设置，并保存。
- 顶部地址框支持 **复制** 和 **全选**，也可以手动选中复制。
- 如果当前地址显示“未启动”，先启动对应 MuMu 实例，或者选择另一个在线地址。

命令行工具 `查找ADB地址.bat` 仍然保留，作用相同。

---

## 6. 配置说明（config.yaml）

| 配置 | 默认 | 说明 |
| --- | --- | --- |
| `device.adb` | `auto` | adb 路径，自动查找 |
| `device.serial` | `127.0.0.1:16416` | MuMu 实例 ADB 地址 |
| `screen.threshold` | `0.95` | 图标匹配阈值；实机命中 0.99+ |
| `screen.targets` | 三个材料 | **上方材料**的顶行模板（银币/天灯/培养丹） |
| `screen.enabled` | 全 `true` | 组合开关；`false` = 不识别该材料 |
| `screen.any_bottom` | `银币: true` | 下方不看图标、任意材料都换；目前只有银币 |
| `screen.bottom_yuanbao` | `bottom_yuanbao.png` | **下方元宝**的底行模板（天灯/培养丹用） |
| `screen.columns` | `[277,573,870,1166]` | 四列图标中心 x |
| `screen.top_icon_y` | `850` | 上方材料中心 y |
| `screen.bottom_icon_y` | `1450` | 下方元宝中心 y |
| `screen.bottom_button_y` | `1800` | 下方“换”按钮中心 y |
| `screen.combinations` | 80 个组合 | 装备+对应碎片合并；按材料/绿/蓝/紫分组 |
| `screen.targets` | 39 个 | 上方完整装备/材料图标模板 |
| `screen.bottom_templates` | 7 个 | 下方目标：元宝 + 6 张机关兽设计图 |
| `screen.fragment_templates` | 62 个 | 绿/蓝/紫碎片图标，橙色已排除 |
| `screen.refresh_x/y` | `980,2130` | 刷新按钮 |
| `screen.contribution_region` | `[950,590,1330,665]` | “当前贡献值”数字所在区域 |
| `behavior.dry_run` | `true` | true 时只看不点；也可用 `--live` 覆盖 |
| `behavior.target_contribution` | `0` | 目标贡献值；达到后自动停止；0=不启用 |
| `behavior.max_contribution_read_failures` | `3` | 连续读不到贡献值几次后停止 |
| `behavior.max_exchanges` | `0` | **本次目标兑换次数**；0=不限（默认） |
| `behavior.max_refreshes` | `2000` | 刷新安全上限，不是兑换上限；0=不限 |
| `behavior.max_runtime_minutes` | `180` | 最长运行时间；0=不限 |
| `behavior.max_exchange_failures` | `0` | 0=失败组合自动关闭并继续；>0 才按连续异常停止 |
| `behavior.click_ms` | `80` | 按压时长；点不动可改 100~120 |
| `behavior.poll_interval` | `0.12` | 快速轮询间隔（秒） |
| `behavior.confirm_timeout` | `1.2` | 等确认弹窗的最长时间 |
| `behavior.exchange_timeout` | `1.2` | 点确认后等“已换”的最长时间 |
| `behavior.refresh_timeout` | `2.5` | 刷新后等版面变化的最长时间 |
| `behavior.max_slot_attempts` | `2` | 单列点失败后的重试次数 |
| `behavior.max_refresh_failures` | `2` | 连续几次刷新版面不变就停止 |

### 新增兑换组合

1. 从实机截图裁 140×140 图标，放到 `assets/templates/`
2. 在 `screen.targets` 或 `screen.bottom_templates` 里登记名字和路径
3. 在 `screen.combinations` 增加一项：
   ```yaml
   新组合:
     top: "上方道具"
     bottom: "下方目标"   # 或 "*"
     label: "上方道具 → 下方目标"
     enabled: true
   ```
4. 重启控制台，组合开关会自动出现

新增机关兽设计图时，把设计图放在 `bottom_templates`，组合写成 `top: "元宝"`；新增绿/蓝/紫道具换元宝时，把道具放在 `targets`，组合写成 `bottom: "元宝"`。

### 魂道配置

| 配置 | 默认 | 说明 |
| --- | --- | --- |
| `soul_road.power_regions` | 5 个区域 | 5 个目标的战力文字区域，顺序固定 |
| `soul_road.challenge_buttons` | 5 个坐标 | 5 个“挑战”按钮中心 |
| `soul_road.max_power` | `0` | 最高战力（亿）；最低目标高于它时先刷新；0=不限 |
| `soul_road.free_refreshes` | `5` | 免费刷新次数；用完后再高也强行挑战最低 |
| `soul_road.refresh_button` | `[1100,2000]` | “刷新对手”按钮坐标 |
| `soul_road.max_challenges` | `0` | 目标挑战次数；0=不限 |
| `soul_road.max_runtime_minutes` | `60` | 魂道最长运行时间 |
| `soul_road.result_timeout` | `15` | 等结算“返回”按钮的最长秒数 |
| `soul_road.claim_rewards` | `true` | 达到目标次数后统一领取连胜奖励 |
| `soul_road.claim_button` | `[885,2150]` | 天灯奖励图标位置（连胜奖励） |
| `soul_road.claim_region` | `[780,2050,1010,2250]` | 天灯奖励区域，用于判断点击是否变化 |
| `soul_road.claim_max` | `30` | 单次最多点击领取次数 |
| `soul_road.claim_wait` | `0.7` | 每次领取点击后的等待 |
| `soul_road.claim_settle` | `3.0` | 领奖动画结束后再读版面 |
| `soul_road.claim_template` | 空 | 可选“领取”按钮模板，有模板时优先模板匹配 |
| `soul_road.exit_cancel` | `assets/templates/exit_cancel.png` | “退出游戏”确认框的“取消”按钮模板 |
| `soul_road.read_retries` | `3` | 战力最多读几帧；单帧失败会重读 |
| `soul_road.min_valid_targets` | `3` | 至少几个目标战力读取成功才继续 |
| `soul_road.recovery_attempts` | `5` | 页面卡住/弹窗时最多恢复几次 |
| `soul_road.recovery_wait` | `1.5` | 每次恢复等待秒数 |
| `soul_road.challenge_retries` | `2` | 挑战点击未出现结算时重试次数 |
| `soul_road.click_ms` | `80` | 点击按压时长 |

### 安全边界

- 所有组合都是“上方道具 → 下方目标”，只点下方“换”。
- 银币：下方任意；其余组合要求下方图标匹配配置目标。
- 上方“兑换”一律不点；目标列已是“已换”时跳过。
- 兑换失败/材料不足：自动关闭该组合、关闭提示、继续处理其他组合。
- 页面校验失败、分辨率不对、连续刷新无效时立即停止。
- 目标贡献值启用时，会读取画面上的“当前贡献值”；连续读不到会停止。
- 兑换次数默认不限；刷新次数（2000）和运行时间（180 分钟）仍有安全上限。
- `max_exchange_failures: 0` 表示不因单次兑换失败停止；失败组合会自动关闭。

---

## 6.1 问鼎挑战

控制台进入 **问鼎挑战**，每个任务独立运行，与禁地兑换、魂道挑战互斥。

**启动前必须手动停在问鼎挑战页面**（主城 → 擂台 → 论剑 → 问鼎）。模块只校验当前画面，不会自动导航进入；页面不符直接报错退出且不点击。

默认行为：

1. 点击“开始挑战”
2. 点击“跳过”战斗
3. 达到目标挑战次数后统一打开“奖励”页，领取所有可领取奖励
4. 剩余次数不足时自动点击右下角绿色“+”，按配置购买次数
5. 达到目标挑战次数或最长运行时间后停止

问鼎相关坐标和次数上限在 `config.yaml` 的 `wending` 段；如果游戏 UI 位移，可调整 `start_button`、`reward_tab`、`buy_button`、`skip_button`。

## 6.1.1 月卡与魂魄的分步操作

- **材料月卡**：手动进入 活动 → 材料月卡 页面，再点“领取材料月卡”。
- **超值月卡**：手动进入 活动 → 超值月卡 页面，再点“领取超值月卡”。
- **魂魄招募**：手动进入“招募弟子”页面，设置十连次数（至少 1），再点“开始魂魄招募”；只执行十连，不会进入兑换页。
- **魂魄兑换**：手动进入“魂魄兑换”页面，勾选颜色，再点“开始魂魄兑换”；只执行兑换和刷新，不会再去招募。

## 6.2 按颜色兑换元宝

控制台“禁地兑换”里勾选绿色/蓝色/紫色后，不再识别装备名字：

- 底部必须是元宝（获得物）
- 顶部消耗物背后的花纹是绿/蓝/紫
- 天灯、内力丹、培养丹以及银币、星宿印、设计图等材料会自动排除
- 匹配后直接点该列“换”并确认

只处理“顶部材料/装备/碎片 → 底部元宝”，不会反过来花元宝买东西。

## 7. 常见问题

### 7.1 报“找不到 adb.exe”

把 `config.yaml` 的 `device.adb` 改成完整路径：

```yaml
device:
  adb: "E:\\MuMu Player 12\\nx_main\\adb.exe"
```

### 7.2 报“无法连接模拟器”

```powershell
adb connect 127.0.0.1:16416
adb devices
```

端口不对就用 MuMu 多开器查看，或：

```powershell
& "E:\MuMu Player 12\nx_main\MuMuManager.exe" info -v all
```

找到对应实例的 `adb_port`，改 `device.serial`。

### 7.3 报“当前不在禁地寻宝页面”

按第 4 节重新进入页面。脚本用右上角“贡献领奖”按钮做页面校验，误点到其他活动会直接停止，不会乱点。

### 7.4 上方材料没识别

模板必须从**顶行**裁，不能拿底行材料图标代替。重新截一张 `1440x2560` 的图，裁顶行图标：

```powershell
python tools/crop_template.py `
  --image shot.png `
  --box 800,780,940,920 `
  --out assets/templates/target_培养丹.png `
  --preview shot_preview.png
```

### 7.5 下方元宝没识别

如果只跑银币，下方图标不参与识别，不需要元宝模板；天灯/培养丹才需要。模板必须从**底行**裁：

```powershell
python tools/crop_template.py `
  --image shot.png `
  --box 503,1380,643,1520 `
  --out assets/templates/bottom_yuanbao.png
```

### 7.6 点“换”后没有确认弹窗

先打开 `behavior.save_debug_screenshots` 再跑 `--live --once`，看 `logs/shots_*/` 里的截图；如果游戏改版换了弹窗位置，用 `tools/crop_template.py` 重新裁 `confirm_button.png`，并调整 `screen.confirm_region`。

### 7.7 刷新后版面没变

脚本连续 `max_refresh_failures` 次检测到版面不变会停止，避免刷新被限制或点击没生效时死循环。

### 7.8 运行中疯狂闪代码窗口

v0.6.1 已把所有 `adb.exe` 调用改成隐藏窗口启动，正常情况下不会再闪。

如果仍然出现：

1. 确认已经关闭旧进程，重新从 `秦时明月小助手.bat` 启动。
2. 确认 `config.yaml` 的 `device.adb` 指向的是 adb 本体，不是某个会自己弹窗的批处理/包装脚本。
3. 仍有闪窗时，把任务管理器里对应的进程名发我，我继续查。

---

## 8. 整合包与更新

### 8.1 生成整合包

在项目根目录运行：

```powershell
python build_package.py
```

会生成：

```text
dist/
├─ 秦时明月小助手_v0.9.3/          # 解压即用的完整目录
├─ 秦时明月小助手_v0.9.4.zip       # 发给第一次使用的人
├─ update_v0.9.3.zip               # 发给老用户更新
└─ latest.json                     # 远程更新清单模板
```

整合包内已经包含：

- Python 3.7 运行时和 `cv2 / numpy / Pillow / PyYAML`
- 自带 `tools/adb/adb.exe`
- 控制台、两个任务模块、图标、模板、教程
- `使用教程.html` 和 `首次使用.txt`

对方只需要解压，双击 `启动小助手.bat`，不需要安装 Python、ALAS 或 ADB。

### 8.2 更新老用户

老用户有三种方式：

1. 控制台左下角点 **检查更新**，显示版本说明后点“立即更新”
2. 把小更新包改名为 `update.zip` 放在小助手目录，双击 `检查更新.bat`
3. 或者配置远程更新地址后，直接双击 `检查更新.bat`

控制台检查更新会显示当前版本、最新版本、更新说明；确认后自动下载并替换程序。更新完成需要关闭控制台，再双击 `启动小助手.bat`。

更新会替换程序文件，但**保留**：

```text
config.yaml
gui_settings.json
logs/
python/
tools/adb/
update_config.json
```

所以用户的参数、日志、ADB 设置不会被覆盖。

### 8.3 发布远程更新

完整的 GitHub 网页操作、`gh` 命令和常见错误见：[GitHub发布教程.md](GitHub发布教程.md)。

把 `update_vX.zip` 上传到 GitHub Releases、对象存储或自己的网站。

**方式 A：GitHub Releases（推荐，最接近 ALAS）**

在 `update_config.json` 填仓库：

```json
{
  "github_repo": "你的用户名/仓库名"
}
```

发布一个 Release，tag 写 `v0.9.3`，附件上传 `update_v0.9.3.zip`。控制台会自动读取 GitHub 最新 Release、更新说明和附件地址。

**方式 B：自建 latest.json**

```json
{
  "manifest_url": "https://你的地址/latest.json"
}
```

`latest.json` 格式：

```json
{
  "version": "0.9.3",
  "url": "https://你的地址/update_v0.9.3.zip",
  "notes": "更新说明",
  "sha256": "可选：更新包 SHA256"
}
```

以后每次发版：

1. 修改 `version.txt`
2. 同步修改 `bot/__init__.py`、`control_panel.py` 的 `PANEL_VERSION`
3. 运行 `python build_package.py`
4. 上传新的 `update_vX.zip`，更新 `latest.json`
5. 把新的完整包发给新用户

### 8.4 给别人发的文件

第一次使用只发：

```text
秦时明月小助手_v0.9.4.zip
```

不要只发源码目录，否则对方还要自己装 Python。

---

## 9. 免责声明

- 本工具只通过 ADB 截图和模拟点击辅助操作，不读取/修改游戏内存、不修改游戏文件、不提供账号、外挂、破解或代充服务。
- 游戏自动化可能违反游戏用户协议，存在账号被警告、限制或封禁的风险；请自行评估。
- 自动兑换、刷新、挑战会真实消耗元宝、贡献值、挑战次数等资源；请先用试运行和少量资源验证。
- 因使用或无法使用本工具造成的账号、道具/元宝、数据、设备、封禁等损失，作者不承担任何责任。
- 首次打开控制台必须勾选同意免责声明；同意后声明会显示在“使用帮助”页面。

## 10. 版本管理

完整说明见 [VERSIONING.md](VERSIONING.md)。

```powershell
python manage_version.py show
python manage_version.py bump patch --note "修复启动器"
python build_package.py
python publish_release.py --build
```

`version.txt` 是唯一版本源，`manage_version.py` 会同步代码和界面版本号，并写入 `CHANGELOG.md`。




