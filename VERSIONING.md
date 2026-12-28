# 版本管理

## 唯一版本源

版本号以根目录的 `version.txt` 为准。

`manage_version.py` 会自动同步到：

```text
bot/__init__.py        __version__
control_panel.py       PANEL_VERSION
panel_html.py          侧边栏 vX.Y.Z
version.txt
```

不要手动只改其中一个，否则控制台显示的版本和更新包版本会不一致。

## 日常命令

查看当前版本、检查是否一致：

```powershell
python manage_version.py show
python manage_version.py check
```

升级补丁版本：

```powershell
python manage_version.py bump patch --note "修复启动器"
```

升级次版本（新功能）：

```powershell
python manage_version.py bump minor --note "新增 xxx"
```

升级主版本（不兼容变更）：

```powershell
python manage_version.py bump major --note "xxx"
```

指定版本：

```powershell
python manage_version.py set 0.9.4 --note "xxx"
```

只预览、不写入：

```powershell
python manage_version.py bump patch --dry-run
```

每次升级会同时写入 `CHANGELOG.md` 的对应版本段落。之后可以再手动润色。

## 版本号规则

```text
patch: 只修 bug、不改配置和界面
minor: 新增功能，旧配置仍然可用
major: 配置格式/目录结构不兼容，需要用户迁移
```

当前是 `0.x`，一般新功能用 `minor`，修 bug 用 `patch`。

## 一次完整发布

```powershell
# 1. 升级版本并写 changelog
python manage_version.py bump patch --note "修复启动器无法打开浏览器"

# 2. 跑测试
python tests\test_detection.py

# 3. 构建完整包 + 更新包
python build_package.py

# 3.5 用 Inno Setup 编译 installer\qinsmoon_<版本>.iss
# 并把 dist\秦时明月小助手_安装_v<版本>.exe 复制为
# dist\QinsmoonAssistant_Setup_v<版本>.exe（GitHub 发布使用英文名）

# 4. 发布到 GitHub Releases
python publish_release.py --build
```

`publish_release.py` 会：

- 读取 `update_config.json` 的 `github_repo`
- 读取 `version.txt`
- 用 `CHANGELOG.md` 当前版本段落作为 Release 说明
- 创建 `vX.Y.Z` Release
- 上传 `update_vX.Y.Z.zip`
- 上传 `patch_v<旧版本>_to_vX.Y.Z.zip`（如果存在）
- 上传 `QinsmoonAssistant_vX.Y.Z_full.zip`
- 上传 `QinsmoonAssistant_Setup_vX.Y.Z.exe`

如果想在已有 Release 上替换同名附件：

```powershell
python publish_release.py --replace
```

## Token

`publish_release.py` 按顺序读取：

1. 环境变量 `GITHUB_TOKEN`
2. 项目根目录 `github_token.txt`

`github_token.txt` 已在 `.gitignore` 中，不要提交，也不要发到聊天里。

Classic Token 需要 `repo` 权限，建议有效期 7 天。

## 发布后检查

1. 打开 GitHub Release 页面，确认更新包、增量补丁、完整包和安装器都在
2. 打开控制台“检查更新”，确认最新版本号
3. 下载更新包，确认能正常替换并保留配置
4. 确认完整包大小合理（约 64 MB）

## 注意

- `README.md` 里的历史版本说明不会被自动替换，避免破坏版本历史。
- 发布教程、开发脚本不会进入整合包；`build_package.py` 只收集使用端文件。
- 如果改了 `build_package.py` 的文件清单，请重新发布完整包。
- 发布前建议先跑 `python manage_version.py check`。
