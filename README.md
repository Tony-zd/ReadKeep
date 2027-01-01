# ReadKeep

> 本地优先的 Android 稍后读与深度阅读应用：把文章从信息流里抽出来，离线保存、安静读完、划重点、写批注。

ReadKeep 的正文、图片、高亮、批注、标签与搜索数据都存放在本机 SQLite，不依赖账号，也不依赖云端知识库。一个轻量解析服务只负责把网页正文提取成干净的 HTML；可选开启 Agent 自动投稿，把每天发现的高质量中文文章送进你的收件箱。

> 本项目始于对 [Karakeep](https://github.com/karakeep-app/karakeep) 的 fork，Android 客户端与解析服务均为独立重构实现，与上游无代码共享；上游原始代码已从主线移除（早期历史提交中仍可追溯）。许可证说明见文末。

## 功能特性

### 阅读体验

- **微信读书式满屏分页**：多栏分页布局、左右分块点击 / 水平滑动 / 底部页码按钮翻页，带防误触处理。
- **连续阅读模式**：纵向滚动，适合长文与图文混排。
- **排版面板**：字号、行距、页边距、宋体 / 黑体、日间 / 夜间 / 墨屏主题。
- **图文混排与图片懒加载**：只加载当前页 / 视口附近的图片；失败自动重试，仍失败显示可点击重试占位。
- **独立阅读位置**：每篇文章单独记忆当前页码与滚动位置，互相不串位。
- **系统适配**：Android 返回键逐级回退、状态栏安全区适配、WebView 选区菜单由应用内接管。

### 标注与知识沉淀

- **四色高亮与批注**：选中文字弹出应用内菜单，支持黄 / 绿 / 蓝 / 粉高亮、写批注、复制。
- **跨段落标注**：选区可跨多个段落，按段落分别渲染高亮，点击任意一段可改色或取消整条标注。
- **标注管理**：标注页按高亮 / 批注 / 摘要聚合，点击可跳回原文对应段落。
- **标注导出**：一键导出全部标注 Markdown（按文章分组，含引文、批注、摘要、颜色与时间）；单篇文章导出 Markdown / HTML 时附带标注章节。

### 采集与解析服务

- **粘贴链接解析**：服务端静态提取正文、标题、作者、站点与图片顺序；反爬 / 安全检测页明确失败，不产生空壳条目。
- **站点适配**：微信公众号（含图片防盗链代理）、掘金；其余公开博客、CMS、媒体文章走通用提取（trafilatura + 启发式）。
- **图片优化**：微信图片经服务端代理抓取并缓存；静态图压缩为 WebP（≤720px）、动图抽帧压缩为动画 WebP（≤400px），流式下发并支持 Range。
- **失败兜底**：解析被拦截时可保存原始快照或手动补录正文。

### Agent 自动投稿

- 定时脚本从「国内原创中文 + 海外媒体中文版」RSS 源挑选文章，经时间窗口、中文标题、关键词过滤与 URL 归一化去重后，批量写入服务端待收队列。
- App 下拉刷新 / 启动自动拉取，无需账号即可同步到本地书柜。
- 开放 HTTP 接口（`/api/parse`、`/api/inbox*`），任何大模型 Agent 或自动化脚本都可以投稿。

### 本地优先与隐私

- 内容与标注保存在本机（Capacitor SQLite，失败时降级 localStorage 并显式提示），无账号、无遥测。
- 解析服务无状态、不保存用户书柜；仅待收队列保留已投递记录 30 天。
- 生产部署推荐 HTTPS + Bearer Token；解析服务带 SSRF 校验、限流与图片类型 / 大小限制。

## 架构

```text
┌────────────────────────────┐        HTTPS         ┌─────────────────────────────┐
│  Android App (Capacitor 7) │  ───────────────▶    │  parse-service (Flask)      │
│  www SPA + 原生桥接          │  /api/parse          │  trafilatura + 站点适配器    │
│  ┌──────────────────────┐  │  /api/inbox          │  ┌───────────────────────┐  │
│  │ SQLite 本地书柜        │  │  /api/image          │  │ 待收队列 SQLite        │  │
│  │ 文章/标注/标签/设置     │  │ ◀───────────────     │  │ 图片缓存（WebP 压缩）   │  │
│  └──────────────────────┘  │                      │  └───────────────────────┘  │
└────────────────────────────┘                      └──────────────▲──────────────┘
            ▲                                                      │ POST /api/inbox
            │ 拉取入队文章（下拉刷新 / 启动自动）                       │
            └──────────────────────────────  Agent 定时脚本（RSS → 筛选 → 投稿）
```

- **App**：`android-app/`，Capacitor 7 + 原生 WebView 定制（选区接管、文件导出落盘、状态栏安全区）。
- **解析服务**：`server/parse-service/`，Python + Flask + gunicorn + trafilatura，兼容任何 Linux 主机 / 容器。
- **Agent**：`server/parse-service/examples/agent_news_digest.py`（标准库单文件脚本，可配定时任务）。

## 目录结构

```text
android-app/                  Android 客户端源码（www 前端 + android 原生工程）
server/parse-service/         正文解析 / 图片代理 / Agent 待收队列服务
  examples/                   Agent 投稿示例与定时资讯脚本
docs/                         使用手册、需求基线、优化方案、交互原型
.github/                      Issue / PR 模板
```

文档入口：

- [使用手册](docs/使用手册.md)：安装、配置、书柜、阅读器、标注、导出、Agent 投稿、FAQ。
- [解析服务文档](server/parse-service/README.md)：接口、部署、HTTPS、鉴权、图片代理、环境变量。
- [OpenAPI 契约](server/parse-service/openapi.yaml)：`/api/parse`、`/api/inbox*`、`/api/image`。
- [需求基线](docs/需求基线.md) / [下一阶段优化技术方案](docs/优化技术方案.md) / [交互原型](docs/design/)。

## 下载安装

免构建直接使用（推荐普通用户）：

- **Gitee Release**：[zhongda-st/readkeep/releases](https://gitee.com/zhongda-st/readkeep/releases) —— 每个版本的 APK 附件与变更说明。
- **在线下载页**：[tony-zd.github.io/cardwallet-release/download.html](https://tony-zd.github.io/cardwallet-release/download.html) —— 最新版直链（Gitee 官方发布 + GitHub Pages 备用双通道）。

安装后参考 [使用手册](docs/使用手册.md) 完成解析服务配置；自建服务端请继续阅读下文「快速开始」。

## 快速开始

### 1. 构建 Android 客户端

前置：Node.js 18+、JDK 21、Android SDK（compileSdk 35）。

```bash
cd android-app
npm install
npx cap sync android
bash build-apk.sh debug        # 调试包
bash build-apk.sh release      # 正式包，需要本机 android/keystore.properties 与 keystore（均不入库）
```

产物位于 `android-app/android/app/build/outputs/apk/{debug,release}/`。

### 2. 部署解析服务

前置：Python 3.11+（Linux 推荐），服务器可访问外网。

```bash
cd server/parse-service
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
# 本地试跑
READKEEP_API_TOKEN=<你的随机令牌> python app.py
```

生产部署（Linux + systemd + gunicorn + Caddy HTTPS）与全部环境变量见 [`server/parse-service/README.md`](server/parse-service/README.md)。关键变量：

| 变量 | 说明 |
|---|---|
| `READKEEP_API_TOKEN` | `/api/parse`、`/api/inbox*` 的 Bearer Token；支持逗号分隔多个值做平滑轮换 |
| `READKEEP_PUBLIC_BASE` | 对外 HTTPS 地址（图片代理链接基址，如 `https://readkeep.example.com`） |
| `READKEEP_IMAGE_CACHE` | 图片缓存目录（默认 `/opt/readkeep-parse/cache/images`） |
| `READKEEP_RATE_LIMIT` | 解析接口每 IP 每分钟次数（默认 30） |

> 仓库内所有示例地址均为占位值 `https://readkeep.example.com`。请替换为你自己的域名或内网地址；不要把真实服务器 IP、Token、keystore 提交进仓库。

### 3. 首次配置 App

1. 安装 APK 后打开应用，默认进入「书柜 → 收件箱」。
2. 进入底部「设置 → 解析服务」：
   - 模式选择 **远端服务（remote）**；
   - 填写你的解析服务地址（如 `https://readkeep.example.com`）与 Token；
   - 保存后点「立即同步」验证连通性。
3. 若只想体验界面，可切到 **内置样例（mock）**，不联网即可浏览演示文章。

## Agent 自动投稿（可选）

```bash
cd server/parse-service/examples
# 同目录创建 .agent.env 写入 READKEEP_URL / READKEEP_TOKEN（不要提交）
python3 agent_news_digest.py --limit 5 --per-feed 6 --since-hours 72 --tag 资讯 --dry-run
python3 agent_news_digest.py --limit 5 --per-feed 6 --since-hours 72 --tag 资讯
```

- 内置 11 个实测可用的中文源：国内原创 8 个（少数派、InfoQ 中文、Solidot、虎嗅、量子位、爱范儿、阮一峰的网络日志、美团技术团队）+ 海外媒体中文版 3 个（BBC 中文、纽约时报中文网、联合早报）。
- 支持 `--group domestic|overseas`、`--max-per-source`、`--keyword`/`--exclude-keyword`、`--feed "名称|URL|分组"` 等参数，说明见 [使用手册 · Agent 自动投稿](docs/使用手册.md#7-agent-自动投稿与同步)。

## 解析覆盖

| 站点 | 方式 | 状态 |
|---|---|---|
| 少数派 / 爱范儿 / InfoQ / 美团技术团队等公开页面 | 通用静态解析 | 已实测 |
| 微信公众号 `mp.weixin.qq.com` | 站点适配器 + 图片代理 | 已实测（正文 + 图片） |
| 掘金 `juejin.cn` | 站点适配器 | 已实测 |
| BBC 中文 / 纽约时报中文网 / 联合早报 | 通用静态解析 | 已实测 |
| 36氪 / 知乎专栏等强反爬站点 | 静态解析识别为拦截页 | 返回 `blocked`，可手动补录正文 |

## 许可证与致谢

- 当前仓库的 Android 客户端、解析服务与全部文档均为独立重构的自研实现，采用 **MIT License**，见 [`LICENSE-MIT`](LICENSE-MIT)。
- 早期历史提交中保留的 [Karakeep](https://github.com/karakeep-app/karakeep) 上游代码遵循 **AGPL-3.0**，见 [`LICENSE`](LICENSE)；追溯历史时请同时遵守。
- 解析能力依赖 [trafilatura](https://github.com/adbar/trafilatura)、[Flask](https://flask.palletsprojects.com/)、[gunicorn](https://gunicorn.org/)、[Pillow](https://python-pillow.org/)；客户端基于 [Capacitor](https://capacitorjs.com/) 构建。

## 参与贡献

- 欢迎提交 Issue 反馈问题或提出功能建议；提交代码前请先阅读 [使用手册](docs/使用手册.md) 与 [需求基线](docs/需求基线.md)。
- 请勿在 Issue、PR、截图或示例配置中暴露你的服务器地址、Token、书签数据或 keystore。
