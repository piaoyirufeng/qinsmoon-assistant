# 秦时明月小助手

秦时明月手游的本地 ADB 自动化小助手，目前包含两个模块：

- **禁地兑换**：识别顶部材料与底部元宝，自动兑换并刷新
- **魂道挑战**：5 个目标中自动选择战力最低的，支持最高战力、目标次数、免费刷新

控制台是本地网页，只监听 `127.0.0.1`，不读取游戏内存、不修改游戏文件。

## 下载

- [完整整合包 v0.9.3](https://github.com/piaoyirufeng/qinsmoon-assistant/releases/download/v0.9.3/QinsmoonAssistant_v0.9.3_full.zip)
  - 含 Python 运行时、ADB、图标、模板、图文教程
  - 解压后双击 `启动小助手.bat`
- [更新包 v0.9.3](https://github.com/piaoyirufeng/qinsmoon-assistant/releases/download/v0.9.3/update_v0.9.3.zip)
  - 老用户只替换程序，保留配置和日志

## 第一次使用

1. 解压完整包到普通文件夹，例如 `D:\秦时明月小助手`
2. 启动 MuMu 模拟器 12，进入游戏，分辨率设为 `1440x2560`
3. 双击 `启动小助手.bat`
4. 浏览器打开 `http://127.0.0.1:8767`
5. 左侧“设备连接”→“重新识别”→选择游戏实例→“使用”
6. 按游戏页面选择“禁地兑换”或“魂道挑战”

详细图文教程在完整包的 `使用教程.html`。

## 远程更新

控制台左下角点 **检查更新**，会读取本仓库的 Latest Release，显示更新说明并下载安装。

更新会保留：

```text
config.yaml
gui_settings.json
logs/
python/
tools/adb/
```

## 发版

```powershell
python build_package.py
```

- 新 Release 上传 `dist/update_vX.zip`
- 完整包可以同时作为 Release 附件
- Tag 使用 `vX.Y.Z`

## 说明

本项目只通过 ADB 截图和点击实现自动化。游戏自动化可能违反游戏用户协议，请自行评估风险；建议先用小额度和“试运行”验证。
