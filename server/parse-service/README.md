# ReadKeep Parse Service（方案一）

轻量静态解析服务：`requests` 抓取 + `trafilatura` 提取正文，**不启动无头浏览器**，面向 512MiB 小内存机器。
同时提供 Agent 开放接口：大模型 agent 可以把发现的最新资讯文章投稿到服务端待收队列，Android App 启动/刷新时拉取入本地书柜。

## 解析策略

1. **站点适配器优先**：`mp.weixin.qq.com`（`#js_content` / `#activity-name` / `#js_name`，图片取 `data-src`，过滤微信 emoji 图标）、`juejin.cn`（`.markdown-body` / `.article-title` / `.author-name`）。
2. **通用静态解析**：`trafilatura` 主提取。
3. **通用兜底**：正文不足时依次尝试 `article/main/[role=main]` 语义容器 → JSON-LD `articleBody`。
4. 正文统一转成有序 `<p>` + `<figure><img></figure>`；短正文/反爬页返回 `blocked`。
5. 微信图片（`*.qpic.cn` / `*.qlogo.cn`）在 `content_html` 中自动改写为 `/api/image?url=...` 代理地址，绕开 Referer 防盗链。

## API 总览

| 方法 | 路径 | 鉴权 | 说明 |
|---|---|---|---|
| GET | `/health` | 否 | 健康检查，返回服务版本 |
| POST | `/api/parse` | 是 | 解析单篇文章（不入队） |
| POST | `/api/inbox` | 是 | 投稿（单条 `{url}` 或批量 `{urls:[...]}`，批量 ≤10） |
| GET | `/api/inbox` | 是 | 拉取待投递记录（`status=parsed`，含全文与元数据） |
| GET | `/api/inbox/{id}` | 是 | 查询单条投稿状态 |
| POST | `/api/inbox/ack` | 是 | `{"ids":[...]}` 确认已投递（幂等，标记 `delivered`） |
| GET | `/api/image?url=` | 否 | 图片代理（公开，WebView `<img>` 直接加载） |

完整契约见 [`openapi.yaml`](openapi.yaml)。

### 鉴权

- 服务端环境变量 `READKEEP_API_TOKEN` 配置后，`/api/parse`、`/api/inbox*` 必须带请求头：
  `Authorization: Bearer <token>`；缺失/错误返回 HTTP 401 `{"ok":false,"error":"unauthorized"}`。
- `READKEEP_API_TOKEN` 支持逗号分隔多个 token（如 `old,new`），用于零中断轮换：先追加新 token 并部署，客户端/Agent 迁移完成后再移除旧 token。
- 未配置 `READKEEP_API_TOKEN` 时不校验（灰度阶段，便于先发 App 再开鉴权）。
- `/api/image` 与 `/health` 始终公开。
- 本地 systemd 中不要把 token 写进仓库文件；在服务器上单独给 `/etc/systemd/system/readkeep-parse.service` 加 `Environment=READKEEP_API_TOKEN=...`。

### `POST /api/parse`

```json
{"url": "https://sspai.com/post/xxxxx"}
```

成功返回 `{"ok": true, "article": {title, author, site, domain, abs, words, mins, imgs, content_html, url}}`；
失败返回 `{"ok": false, "error": "blocked|network|unsupported", "url": "..."}`。

### Agent 接入（投稿 → App 拉取）

**1. 投稿**：`POST /api/inbox`

```bash
curl -sS -X POST https://readkeep.example.com/api/inbox \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <token>' \
  -d '{"url":"https://sspai.com/post/120954","tags":["AI"],"note":"agent 为什么选它","status":"inbox"}'
```

- 字段：`url` 必填；`tags`（字符串数组）、`note`（≤2000 字）、`status`（`inbox|later|read`，默认 `inbox`）可选。
- 服务端**同步解析**（复用解析流水线）后入队：
  - 成功：`{"ok":true,"id":12,"url":"...","status":"parsed","article":{...}}`
  - 解析失败：HTTP 200 `{"ok":false,"id":13,"url":"...","status":"failed","error":"blocked"}`
  - 重复 URL：HTTP 200 `{"ok":true,"id":12,"url":"...","status":"duplicate"}`（返回原记录 id，不重复解析）
- 批量：`{"urls":["...","..."],"tags":[...],"note":"...","status":"inbox"}`（≤10 条，超出 400）

```json
{"ok": true, "results": [
  {"url": "https://...", "ok": true, "id": 14, "status": "parsed", "error": ""},
  {"url": "https://...", "ok": false, "id": 15, "status": "failed", "error": "blocked"}
]}
```

**2. App 拉取**：`GET /api/inbox`（Bearer token）

```json
{"ok": true, "items": [
  {"id": 12, "url": "https://...", "status": "parsed", "title": "...", "tags": ["AI"],
   "note": "...", "article_status": "inbox", "created_at": "2026-12-25T04:00:00Z",
   "error": "", "article": { ...与服务端解析结果一致... }}
]}
```

**3. App 落库后确认**：`POST /api/inbox/ack`

```json
{"ids": [12, 13]}
```
返回 `{"ok": true, "acked": 2}`；未知/已确认 id 被忽略（幂等）。App 写入本地 SQLite 成功（或本地已存在同 URL 而跳过）后才 ACK；
`delivered` 记录保留 30 天，在每次写队列/ACK 时顺带清理。

**4. 状态查询**：`GET /api/inbox/{id}` → `{"ok":true,"item":{...}}`，不存在返回 404 `{"ok":false,"error":"not_found"}`。

**5. 错误体与错误码**

```json
{"ok": false, "error": "invalid_request|unauthorized|rate_limited|parse_failed|duplicate|unsupported|not_found", "message": "..."}
```

HTTP 状态：参数错 400、token 错 401、限流 429、记录不存在 404；解析失败为 200 + `status:"failed"`。

**6. 示例脚本**（标准库，读 RSS 最新条目批量投稿；仅演示，不含定时任务）：

```bash
READKEEP_TOKEN=<token> python examples/agent_push_example.py \
  --feed https://example.com/feed.xml --limit 3 --tag AI --note "今日 AI 要闻"
```

**7. 定时投稿脚本**（`examples/agent_news_digest.py`，可重复执行，配合 WorkBuddy 定时任务）：

```bash
# 同目录 .agent.env 放 READKEEP_URL / READKEEP_TOKEN（已 gitignore），脚本自动读取
python examples/agent_news_digest.py --limit 5 --per-feed 6 --since-hours 72 --tag 资讯
python examples/agent_news_digest.py --limit 2 --dry-run      # 只看筛选结果不投稿
python examples/agent_news_digest.py --group overseas --limit 2 --dry-run  # 只看海外中文版
python examples/agent_news_digest.py --list-feeds             # 查看内置源（分组/名称/地址）
```

- 内置源（2026-12-29 实测全部可达且文章页可解析出中文正文，单源失败自动跳过）：
  - 国内原创中文：少数派、InfoQ 中文、Solidot、虎嗅、量子位、爱范儿、阮一峰的网络日志、美团技术团队；
  - 海外媒体中文版：BBC 中文、纽约时报中文网、联合早报（经 anyfeeder 镜像，国内网络可直连）。
  - 不含 GitHub 翻译聚合仓库：HN-zh-tw / ai-daily-xmon / hacker-news-summarizer 只给中文标题摘要、链接仍指向英文原文；get-anthropic / frontend-weekly-digest 无独立中文文章页；MIT 科技评论中文是 SPA，静态解析判 blocked。
- 抓取：并发（`--workers` 默认 6）+ 单源超时 `--timeout` 15s；兼容 RSS 2.0 / Atom / RDF。
- 筛选：最近 `--since-hours` 小时（默认 72）+ 默认要求标题含中文（`--allow-non-chinese` 关闭）+ `--keyword` / `--exclude-keyword` + URL 归一化去重（去 utm/f/from 等跟踪参数）+ 本地状态去重（`~/.readkeep_agent_state.json`，保留最近 500 条）。
- 选取：国内外分组交替轮转、组内按源轮转，`--max-per-source` 限制单源单次入选数（默认 2），避免排前源长期挤占；`--group domestic|overseas` 可只看单组。
- 批量 ≤10 条/批调用 `POST /api/inbox`，`parsed`/`duplicate` 写入状态文件避免重复投稿，`failed` 不写入以便下次重试。

### 图片代理

`GET /api/image?url=<urlencoded>`

- 服务端带来源站点 Referer（微信图片为 `https://mp.weixin.qq.com/`）抓取图片并返回字节；**公开接口**；上游网络类失败自动重试一次后仍失败才返回 502。
- 仅接受 `image/png|jpeg|webp|gif|avif|bmp`，单张上限 12MiB（超限返回 413，不截断损坏图片），响应 `Cache-Control: public, max-age=604800, immutable`。
- 自动压缩转码（Pillow，缺失时回退原图）：静态图最大宽 720px 转 WebP(q78)；动图最大宽 400px、抽帧 ≤240 转动画 WebP(q55)，转码失败回退原图。
- 响应使用流式发送并支持 Range（206）/ETag；缓存键含转码版本 `IMAGE_TRANSCODE_VERSION`，升级压缩参数后旧缓存自动失效。
- 磁盘缓存目录 `READKEEP_IMAGE_CACHE`（默认 `/opt/readkeep-parse/cache/images`），上限 `READKEEP_IMAGE_CACHE_MAX`（默认 300MiB），超限按最旧文件清理到 80%。
- 图片请求独立限流：默认每 IP 每分钟 300 次（`READKEEP_IMAGE_RATE_LIMIT`）。
- 代理基地址由 `READKEEP_PUBLIC_BASE` 决定（默认 `https://readkeep.example.com`）。

### 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `READKEEP_API_TOKEN` | 空（不校验） | `/api/parse`、`/api/inbox*` 的 Bearer token，逗号分隔可配多个（轮换过渡） |
| `READKEEP_INBOX_DB` | `/opt/readkeep-parse/data/inbox.db` | 待收队列 SQLite 路径 |
| `READKEEP_RATE_LIMIT` | `30` | `/api/parse` 每 IP 每分钟次数 |
| `READKEEP_INBOX_RATE_LIMIT` | `30` | `/api/inbox*` 每 IP 每分钟次数 |
| `READKEEP_IMAGE_RATE_LIMIT` | `300` | `/api/image` 每 IP 每分钟次数 |
| `READKEEP_IMAGE_CACHE` | `/opt/readkeep-parse/cache/images` | 图片缓存目录 |
| `READKEEP_IMAGE_CACHE_MAX` | 300MiB | 图片缓存上限 |
| `READKEEP_PUBLIC_BASE` | `https://readkeep.example.com` | 图片代理地址基址 |

## 本地运行

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

## 测试

```bash
# 待收队列接口自测（标准库 unittest + Flask test_client，不访问外网）
python -m unittest discover -s tests -v
```

覆盖：401 鉴权、OPTIONS 预检与 CORS、投稿成功/重复/解析失败、批量部分失败与超限、非法参数、拉取、ACK 幂等、30 天清理、限流。

## 服务器部署（Oracle Linux 9 + Caddy HTTPS）

后端只监听 `127.0.0.1:3001`；公网入口由 Caddy 提供 HTTPS（`https://readkeep.example.com`）。旧地址 `http://your-server-ip:3000` 由 Caddy 301 跳转到 HTTPS，仅作为升级过渡，不直连应用；旧客户端全部迁移到 v1.0.13 后应关闭 3000 端口。

```bash
# 1) 应用
useradd -r -s /sbin/nologin readkeep || true
mkdir -p /opt/readkeep-parse/data /opt/readkeep-parse/cache/images
cp app.py requirements.txt openapi.yaml /opt/readkeep-parse/
cp -r tests examples /opt/readkeep-parse/
cd /opt/readkeep-parse
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
chown -R readkeep:readkeep /opt/readkeep-parse

# 2) Caddy（小内存机器用官方静态二进制，避免 dnf 在 512MiB 机器上被 OOM）
mkdir -p /etc/caddy /var/lib/caddy/.local/share
id caddy >/dev/null 2>&1 || useradd --system --home-dir /var/lib/caddy --create-home --shell /usr/sbin/nologin caddy
cp Caddyfile /etc/caddy/Caddyfile
cp caddy.service /etc/systemd/system/caddy.service
chown -R caddy:caddy /var/lib/caddy

# 3) systemd 与防火墙
cp readkeep-parse.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now readkeep-parse caddy
firewall-cmd --permanent --add-service=http
firewall-cmd --permanent --add-service=https
firewall-cmd --permanent --add-port=3000/tcp   # 仅 Caddy 301 跳转
firewall-cmd --reload
```

- `readkeep-parse.service` 绑定 `127.0.0.1:3001`。
- `Caddyfile` 对外提供 `https://readkeep.example.com`（无自有域名时的 sslip.io 免费入口），并让 3000 只做 HTTPS 跳转。
- 若无自有域名，可将 `Caddyfile` 中的域名替换为你自己的 sslip.io 地址；正式推广时建议换成独立域名。

gunicorn 配置：`--worker-class gthread --threads 4 --worker-connections 100 --timeout 300 --graceful-timeout 30 --max-requests 200`（慢速传输大图不会被 timeout 误杀）。

## 安全约束

- 仅允许 http/https 公网地址，逐跳校验重定向，阻止内网/回环/链路本地地址（SSRF）。
- 单次响应上限 5MiB（微信长文 HTML 约 4MiB），请求超时 8s/20s，最多 5 次重定向。
- 简单内存限流：解析默认每 IP 每分钟 30 次（`READKEEP_RATE_LIMIT`），待收队列 30 次（`READKEEP_INBOX_RATE_LIMIT`），图片代理 300 次（`READKEEP_IMAGE_RATE_LIMIT`）。
- 图片代理复用同一套 SSRF 校验，限制为图片类型与 12MiB 上限，不可作为通用代理滥用。
- 公网只经 Caddy HTTPS；应用绑定 `127.0.0.1:3001`。3000 仅允许 Caddy 做 HTTP→HTTPS 301，不接触应用。
- systemd `MemoryHigh=160M` / `MemoryMax=220M`，1 worker + gthread 4 threads，避免拖垮 512MiB 实例。

## 已知限制

- 反爬页（如 36氪安全检测页）返回 `blocked`，不会假成功；需要浏览器兜底时再升级规格并接 Patchright。
- 知乎专栏当前返回 `blocked`（反爬）。
- `content_html` 支持 `<p>` 文本与 `<figure class="rd-fig"><img ...></figure>` 图片块；微信图片走服务端代理并落盘缓存，其他站点图片仍为远程 URL，不保证离线可见。
- 待收队列为单机 SQLite，不提供多设备并发消费的租约/锁（个人单设备使用）。

## 实测覆盖（2026-12-20）

| 站点 | 结果 |
|---|---|
| 少数派 sspai.com | 成功（图文） |
| 爱范儿 ifanr.com | 成功（图文） |
| 极客公园 geekpark.net | 本机基线静态提取通过，服务端待复测 |
| 微信公众号 mp.weixin.qq.com | 适配器成功（正文 + 10 图，过滤 emoji 图标） |
| 掘金 juejin.cn | 适配器成功（正文 6470 字符，较通用提取提升约 2.6 倍） |
| 36氪 36kr.com | blocked（安全检测页） |
| 知乎专栏 zhuanlan.zhihu.com | blocked（反爬） |
