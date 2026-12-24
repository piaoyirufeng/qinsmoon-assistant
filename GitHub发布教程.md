# 用 GitHub Releases 做远程更新

> **重要：只用官方 GitHub（github.com）建仓库。**  
> “GitHub中文社区”（如 GitCN.org、github-cn.com 等）是第三方社区/内容站，不是 GitHub 官方，也不能用来放这个项目的 Releases。  
> `github_repo` 只能填官方 GitHub 的 `用户名/仓库名`。

小助手读取的是 GitHub 的 **Latest Release**：

```text
https://api.github.com/repos/你的用户名/仓库名/releases/latest
```

所以只需要一个 **公开仓库** 和每次发版上传的 `update_vX.zip`，不需要自己买服务器。

---

## 1. 创建仓库

1. 登录 GitHub
2. 右上角 `+` → `New repository`
3. 填写：
   - Repository name：例如 `qinsmoon-assistant`
   - Visibility：**Public**
   - 勾选 `Add a README file`
4. 点 `Create repository`

> 必须是 Public。当前更新器没有配置 GitHub Token，私有仓库会返回 404。

---

## 2. 准备更新包

在项目目录运行：

```powershell
python build_package.py
```

会生成：

```text
dist/update_v0.9.3.zip
```

只需要上传这个 **update 包**，不要上传完整包 `秦时明月小助手_v0.9.3.zip`。

update 包已经排除了：

```text
python/
config.yaml
gui_settings.json
logs/
update_config.json
tools/adb/
```

所以不会覆盖用户的配置和运行环境。

---

## 3. 创建 Release

### 网页操作

1. 打开仓库首页
2. 右侧点 `Releases`
3. 点 `Draft a new release`
4. `Choose a tag` 输入：

   ```text
   v0.9.3
   ```

   点 `Create new tag: v0.9.3`
5. Release title 填：

   ```text
   v0.9.3
   ```

6. 在描述框写更新说明，例如：

   ```text
   - 修复魂道退出游戏弹窗
   - 增加远程更新
   ```

   这段描述会显示在控制台的“检查更新”里。
7. 在 `Attach binaries by dropping them here or selecting them` 上传：

   ```text
   dist/update_v0.9.3.zip
   ```

8. 确认：
   - 不是 `Draft`
   - 不是 `Prerelease`
9. 点 `Publish release`

> Release 的 Tag 建议用 `v0.9.3`，更新器会自动去掉开头的 `v` 再和 `version.txt` 比较。

### gh 命令行（可选）

安装 GitHub CLI 后：

```powershell
gh auth login
gh release create v0.9.3 "dist/update_v0.9.3.zip" `
  --title "v0.9.3" `
  --notes "修复魂道退出游戏弹窗；增加远程更新。"
```

---

## 4. 配置仓库地址

编辑项目根目录的 `update_config.json`：

```json
{
  "manifest_url": "",
  "github_repo": "你的用户名/qinsmoon-assistant"
}
```

例如：

```json
{
  "manifest_url": "",
  "github_repo": "zhangsan/qinsmoon-assistant"
}
```

然后在**发布完整包之前**重新运行：

```powershell
python build_package.py
```

新生成的完整包就会带上这个仓库地址。

> `update_config.json` 是受保护的更新文件，老用户更新时不会被覆盖。  
> 所以**第一次发给别人之前**就要把它配好；如果已经发出去了，只能让用户手动改这个文件，或者重新发完整包。

---

## 5. 测试

浏览器打开：

```text
https://api.github.com/repos/你的用户名/qinsmoon-assistant/releases/latest
```

能看到 JSON，并且里面有：

```json
"tag_name": "v0.9.3",
"assets": [
  {
    "name": "update_v0.9.3.zip",
    "browser_download_url": "https://github.com/..."
  }
]
```

就说明 Release 配置正确。

然后打开控制台：

1. 点左下角 **检查更新**
2. 应该看到：
   - 当前版本
   - 最新版本
   - 更新说明
3. 点 **立即更新**
4. 更新完成后关闭控制台
5. 重新双击 `启动小助手.bat`

---

## 6. 以后每次发版

```text
1. 修改 version.txt
2. 同步修改 bot/__init__.py 和 control_panel.py 的 PANEL_VERSION
3. 运行 python build_package.py
4. 在 GitHub 创建新 Release，例如 v0.9.4
5. 上传 dist/update_v0.9.4.zip
6. 发布 Release
7. 用户点“检查更新”即可
```

完整包只发给新用户；老用户只需要几 MB 的更新包。

---

## 7. 常见问题

### 控制台提示“未配置远程更新地址”

`update_config.json` 里的 `github_repo` 和 `manifest_url` 都为空。

### 提示 404

检查：

- 仓库名是否写成 `用户名/仓库名`
- 仓库是否 Public
- 是否已经发布 Release，而不是 Draft
- Release 是否被标记为 Prerelease
- 仓库里是否真的有 Release

### 提示“更新信息里没有下载地址”

Release 附件里没有 `.zip`。请上传：

```text
update_v0.9.3.zip
```

更新器会优先选择文件名包含 `update` 的 zip。

### GitHub API 次数限制

未登录的 GitHub API 每个 IP 每小时约 60 次。正常手动检查更新远远够用。

如果以后用户量很大，改用自建 `latest.json`，或给更新器加 GitHub Token。

### 不想公开源码

GitHub Releases 的附件本身是公开的，而且当前不读取私有仓库。  
如果不希望公开，使用自己的对象存储/网站，把 `update_vX.zip` 和 `latest.json` 放上去，然后在 `update_config.json` 填：

```json
{
  "manifest_url": "https://你的地址/latest.json"
}
```

### 更新后配置会丢吗

不会。更新器明确保护：

```text
config.yaml
gui_settings.json
logs/
python/
tools/adb/
update_config.json
```

---

## 8. 一句话总结

```text
建 Public 仓库
→ 发 Release，Tag 写 v0.9.3
→ 附件上传 update_v0.9.3.zip
→ update_config.json 填 用户名/仓库名
→ 重新 build_package.py
→ 用户点“检查更新”
```
