# Changelog

## v1.0.19 — 2026-12-31

### 新增

- 读完自动标记已读：分页模式翻到最后一页、连续模式滚动进度 ≥98% 时自动将文章标记为已读（每篇阅读会话最多触发一次，toast 提示「已读完 · 标记为已读」），不再需要手动到「更多」里点标记。
- 分享原文链接：
  - 阅读器顶栏新增分享按钮，文章「更多」面板新增「分享原文链接」入口。
  - Android 走系统分享面板（`ACTION_SEND` chooser），分享内容为「标题 + 原文链接」；分享面板拉起失败时兜底复制链接到剪贴板。
  - 手动补录的本地文章无原文链接时提示拦截，不弹分享面板。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：20
- 最低 Android 6.0（API 23）
- 解析服务版本：0.5.2（本轮无服务端改动）
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`
- 状态：已发布；App 前端回归 93 项通过。

## v1.0.18 — 2026-12-29

### 开源整理与脱敏

- 重写根 `README.md`：功能特性、架构图、目录结构、快速开始、解析覆盖、文档入口与许可证说明；移除个人发布链接。
- 新增 `docs/使用手册.md`：安装配置、书柜与采集、阅读器、标注/批注/摘要、导出与备份、Agent 自动投稿、安全隐私与 FAQ。
- 关键信息脱敏：App / 解析服务 / Agent 脚本 / Caddyfile / OpenAPI / 文档与测试中的个人服务器 IP 与域名统一替换为占位值 `readkeep.example.com` 或环境变量；Caddyfile 改用 `READKEEP_DOMAIN` 环境变量；服务端 `READKEEP_PUBLIC_BASE` 改为部署时显式配置；移除旧版内置个人地址的启动迁移逻辑（已保存在本机设置中的服务地址不受影响）。
- 解析服务 0.5.2：默认 `READKEEP_PUBLIC_BASE` 占位化；部署环境需设置真实 HTTPS 地址。Agent 脚本同步脱敏并保持默认源可用。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：19
- 最低 Android 6.0（API 23）
- 解析服务版本：0.5.2
- APK MD5：`8b9f5607b23e84d21ccd5d786cd7b3b7`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`
- 状态：已发布；App 前端回归 84 项、服务端接口回归 19 项通过。

## v1.0.17 — 2026-12-29

### 修复与新增

- 每篇文章独立阅读位置：按文章 ID 保存分页页码与连续阅读滚动位置（`rk_read_pos`，保留最近 200 篇），打开其他文章从自己的位置或顶部开始；修复连续阅读时第二篇沿用上一篇末尾位置的问题；标注跳转定位不再被位置恢复覆盖。
- 图片加载重试链路修复：加载失败先自动换 nonce 重试原生 `<img>`（绕过 WebView 失败请求缓存），仍失败再走 fetch 兜底（超时 30s → 60s），最后才显示可点击占位；点击占位优先重新走原生 `<img>` + 新 nonce；解析服务 0.5.1 上游抓取网络失败自动重试一次，降低瞬时 502。
- 标注导出：
  - 标注页与设置新增「导出标注」，生成 Markdown（按文章分组，含来源/原文、高亮颜色与引文、批注、摘要、时间与统计）。
  - 单篇文章导出 Markdown / HTML 时附带「标注」章节。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：18
- 最低 Android 6.0（API 23）
- 解析服务版本：0.5.1（图片代理压缩转码，上游抓取失败重试一次）
- APK MD5：`026615dd5419addaabf64343478348db`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`
- 状态：已发布；App 前端回归 84 项、服务端接口回归 19 项通过。

## v1.0.16 — 2026-12-26

### 体验

- 书柜同步改为下拉刷新：在收件箱/书柜列表顶部下拉显示「下拉同步 → 松开同步 → 同步中…」，松手触发增量拉取 Agent 待收队列；下拉过程阻止页面回弹。
- 移除列表标题行右侧的「同步推送」胶囊按钮（窄屏下文字被挤压换行）；设置 → 解析服务里的「立即同步」保留作为备用入口。
- 其余交互不变：同步成功后提示新增/跳过数量，失败以 toast 提示。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：17
- 最低 Android 6.0（API 23）
- 解析服务版本：0.5.0（无改动）
- APK MD5：`6ce0171f6e439759dd34f57114ab8f2b`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`
- 状态：已发布；App 前端回归 75 项通过。

## v1.0.15 — 2026-12-26

### 修复与体验

- 首页书柜默认筛选改为「收件箱」；筛选/返回重置也回到收件箱。
- 支持跨段落标注：选区按段落拆分为多段锚点（quote 以 `\n` 分段、`para_index` 记起始段），每段分别渲染高亮，点击任一段可改色/取消整条标注；修复跨段选区用 `surroundContents` 破坏段落结构的问题。
- 书柜顶部同步按钮移出标题栏：改为文章列表标题行右侧的「同步推送」胶囊按钮，同步中显示旋转与「同步中…」，不再出现在顶部中间。
- Agent 定时投稿同步仅写正文、标签与状态，不再生成批注（不污染阅读器标注体系）。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：16
- 最低 Android 6.0（API 23）
- 解析服务版本：0.5.0（无改动）
- APK MD5：`a66e904aac69b6c20399220d41c4ab50`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`
- 状态：已发布；App 前端回归 74 项通过。

## v1.0.14 — 2026-12-26

### 性能与体验

- 图片代理压缩转码（解析服务 0.5.0）：
  - 静态图限制最大宽 720px 转 WebP（质量 78）；动图缩到 400px、抽帧 ≤240、转动画 WebP（质量 55）。
  - 实测文章内 9.2MB GIF → 451KB（约 20 倍）、3.3MB GIF → 409KB、728KB PNG → 9.6KB（约 75 倍），整篇 18MB → 约 1.1MB。
  - 缓存键加入转码版本号，旧缓存自动失效；转码失败自动回退原图。
  - 图片响应改用 `send_file` 流式发送，支持 Range（206）/ETag，不再整图读入内存。
  - gunicorn 线程 4 → 8，`MemoryHigh=200M` / `MemoryMax=280M`；动图转码串行执行控制内存峰值。
  - 服务端稳定性：禁用 dnf 自动元数据缓存（曾占用 272MB 引发 OOM 卡死），新增 512MB swap。
- App 阅读器图片懒加载：仅加载当前页/视口附近图片（前后一页或一屏），首屏图片按几何位置立即加载；未加载前按 4:3 占位避免跳动。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：15
- 最低 Android 6.0（API 23）
- 解析服务版本：0.5.0（接口契约不变，新增压缩转码与 Range）
- APK MD5：`8019ebb42af812b001622e68f6afa8be`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`
- 状态：已发布；服务端 17 项接口回归、App 66 项前端回归通过。

## v1.0.13 — 2026-12-25

### 安全

- 服务公网入口切换到 Caddy HTTPS（部署域名，自行配置），自动签发/续期 Let's Encrypt 证书。
- 解析服务后端仅监听 `127.0.0.1:3001`；3000 只由 Caddy 做 HTTP → HTTPS 301 兼容跳转，不再接触应用。
- Android 关闭明文流量（`usesCleartextTraffic=false`），并显式覆盖 Capacitor 插件 manifest 中的 `true`。
- 旧版内置的 HTTP 服务地址在启动时自动迁移为 HTTPS 地址。
- 图片代理基地址默认改为 HTTPS；新增 `server/parse-service/Caddyfile` 与 `caddy.service`，服务单元绑定回环地址。
- 解析服务 0.4.2：`READKEEP_API_TOKEN` 支持逗号分隔多个 token，用于零中断轮换（先新旧并存，客户端迁移后再移除旧 token）。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：14
- 最低 Android 6.0（API 23）
- 解析服务版本：0.4.2（接口契约不变）
- APK MD5：`4c3d3061241221e22756a5544ade3c9f`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`
- 状态：已发布到 Gitee Release 与 GitHub Pages 下载页；服务端 12 项接口回归、App 66 项前端回归通过。

## v1.0.12 — 2026-12-25

### 新增

- Agent 开放接口（解析服务 0.4.0）：待收队列 `POST /api/inbox`（单条/批量 ≤10）、`GET /api/inbox`、`GET /api/inbox/{id}`、`POST /api/inbox/ack`；SQLite 队列（`/opt/readkeep-parse/data/inbox.db`）、URL 去重、30 天清理、独立限流 30 次/分。
- 鉴权：`READKEEP_API_TOKEN` 静态 Bearer token 保护 `/api/parse` 与 `/api/inbox*`；`/api/image`、`/health` 保持公开；未配置 token 时不校验（灰度兼容旧版 App）。
- App 端同步：设置 →「解析服务」新增 Token 输入、「立即同步」与上次同步时间；书柜顶部同步按钮；启动/回前台自动拉取；按 URL 去重落库（状态/标签/`agent` 标签/agent 备注为 note 标注），落库后 ACK；图片代理地址跟随当前配置的服务地址重写。
- 文档与测试：`openapi.yaml`、README「Agent 接入」、`examples/agent_push_example.py`、`tests/test_inbox.py`（11 项）。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：13
- 最低 Android 6.0（API 23）
- 解析服务版本：0.4.0
- APK MD5：`935c0712d6338fc61870542b0096c421`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`

## v1.0.11 — 2026-12-24

### 修复

- 图片加载改为并发队列（最多 3 路）+ 30 秒超时 + 失败自动重试 2 次；仍失败显示可点击重试占位，避免弱网/大图下部分图片永久失败。
- 修复服务端 gunicorn 在慢速传输大图时触发 `WORKER TIMEOUT` 被 SIGKILL 重启、导致部分图片中断的问题：改为 `gthread` 4 线程、`--timeout 300`、`--worker-connections 100`、`--max-requests 200`。
- 实测 9.2MB 大图以 100KB/s 慢速下载约 92 秒期间，并发 `/health` 与小图请求仍在毫秒级返回，worker 未被重启。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：12
- 最低 Android 6.0（API 23）
- APK MD5：`f797701a4f5ee1c34340b3a0d56c8602`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`

## v1.0.10 — 2026-12-22

### 修复

- 修复微信公众号等文章正文图片“一张都看不到”的问题：移除图片懒加载（分栏分页 + 变形布局下部分 WebView 不触发加载）；图片直连失败时改用 `fetch` 拉取转 Blob 显示；仍失败则显示「图片加载失败 · 点击重试」占位，不再静默隐藏。
- `AndroidManifest.xml` 显式允许明文流量（`usesCleartextTraffic="true"`），避免 Android 9+ 拦截解析服务与图片代理的 HTTP 请求。
- 解析服务 0.3.1：单张图片上限提升到 12MiB 且超限直接拒绝（不再截断产生损坏图片）；gunicorn 线程数从 1 提升到 3，多图并发加载更快。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：11
- 最低 Android 6.0（API 23）
- 解析服务版本：0.3.1
- APK MD5：`853abd6562a52147231221832eec1ac9`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`

## v1.0.9 — 2026-12-20

### 修复

- 修复所有导出功能“提示已生成但找不到文件”的问题：Android WebView 中 blob 链接不会落盘。
- 新增原生 `saveFile` 桥接：导出文件写入公共下载目录 `Download/ReadKeep/`（Android 10+ 走 MediaStore，无需存储权限；Android 8/9 回退应用专属下载目录）。
- 导出成功/失败改为弹窗明确显示保存路径与失败原因；文章导出文件名清洗非法字符，全量备份文件名带时间戳，避免静默覆盖。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：10
- 最低 Android 6.0（API 23）
- APK MD5：`c6a4832f17aaab8554979fb3ed055ad3`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`

## v1.0.8 — 2026-12-20

### 修复

- 修复微信公众号文章图片显示“未经允许，不可使用”防盗链占位图的问题。
- 解析服务新增 `GET /api/image?url=` 图片代理：服务端带 `https://mp.weixin.qq.com/` Referer 抓取，落盘缓存（默认 300MiB 上限、LRU 清理），仅允许图片类型、单张上限 8MiB、复用 SSRF 校验。
- 解析结果中微信图片（`*.qpic.cn` / `*.qlogo.cn`）自动改写为代理地址；Android 端对已收藏旧文章在渲染时兜底重写，无需重新解析。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：9
- 最低 Android 6.0（API 23）
- 解析服务版本：0.3.0
- APK MD5：`d246d54c621b442cfd7c7cb35909c2bd`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`

## v1.0.7 — 2026-12-20

首个正式版本。

### 新增

- Android 离线长文书柜：采集、解析、阅读、标注、搜索、标签、摘要、导出。
- 微信读书式满屏多栏分页与连续阅读两种模式。
- 分页模式支持左右分块点击、水平滑动、底部页码按钮翻页。
- 图文混排，保留图片顺序。
- 四色高亮、批注、复制；已标记内容再次点击可改色或取消标记。
- 系统返回键逐级回退；状态栏安全区适配；WebView 选区菜单应用内接管。
- 轻量解析服务：trafilatura 通用静态解析，微信公众号 / 掘金站点适配器，article/main 与 JSON-LD 兜底。

### 修复

- 修复目录遮罩无法收回、正文无法选中、标注菜单不弹出、菜单图标空白、排版面板无法收起等问题。
- 修复“返回 null 导致 WebView 取消选区”的问题，改用哨兵 ActionMode。

### 发布信息

- 包名：`com.readkeep.app`
- versionCode：8
- 最低 Android 6.0（API 23）
- APK MD5：`7c2b8e6097c2ecd4f5ca624b5a329409`
- 签名证书 SHA-256：`10bf2ef4cf1a978ad8660b530f570dd31d4ab6ccec56dcdd24a933bc176536b6`
