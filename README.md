# ResearchGood · 科研好

研究工作用的本地桌面软件：日程、计划、笔记、论文与文献阅读。

本仓库只提供软件更新和主题资源，源代码仓库保持私有。

## 下载与更新

从 [最新软件版本](https://github.com/jiahaomax/ResearcherGood_releases/releases/latest) 下载 `ResearchGood-版本号-Setup.exe`。

已有 0.10.4 或更早版本：先从托盘退出软件，再运行新版 Setup，沿用原安装目录。该次安装接入公开更新通道；之后在「设置 → 资料与版本 → 软件更新」点击「更新并重启」，无需再次走安装向导。

安装根目录的 `library/` 保存个人文件，`data/` 保存系统资料，`config/` 保存配置及 WebView 数据，`versions/` 保存程序版本。升级不删除论文和计划。卸载程序也会保留个人资料。

## 主题

在「设置 → 外观与主题 → 主题市场」下载主题，预览后应用。已下载主题断网可用，支持回退及卸载；卸载下载版恢复内置样式。

主题安装到 `themes/<id>/<version>/`，与个人资料分开。主题发行使用 `themes-v*` 标签，目录使用 `theme-catalog` 标签，均不替换软件的 Latest。

## 文件说明

- `ResearchGood-*-Setup.exe`：首次安装和旧通道的过渡安装。
- `ResearchGood-*-windows-x64.zip`：供更新器使用的完整程序包；不是 GitHub 自动生成的 Source code ZIP。
- `researchgood-update.json`：签名的软件更新清单。
- `researchgood-theme-*.zip`：独立主题资源包。
- `researchgood-themes.json`：签名的主题目录。
- `SHA256SUMS.txt`：人工核对下载文件的 SHA-256。

下载不需要 GitHub 账号。当前资料保存在本地，软件及主题更新不会上传论文和计划。GitHub 在部分网络下可能不可达，已安装程序与主题仍可离线使用。

目前提供 Windows x64 版本。更新清单的 Ed25519 签名用于程序内校验，不等同于 Windows 发行者证书；安装包尚未进行 Authenticode 签名。

问题反馈请使用本仓库 Issues，并避免上传个人论文、数据库、令牌或账号信息。第三方组件的许可说明随程序提供。
