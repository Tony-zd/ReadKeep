# ReadKeep Parse Service（方案一）

轻量静态解析服务：`requests` 抓取 + `trafilatura` 提取正文，**不启动无头浏览器**，面向 512MiB 小内存机器。

## 解析策略

1. **站点适配器优先**：`mp.weixin.qq.com`（`#js_content` / `#activity-name` / `#js_name`，图片取 `data-src`，过滤微信 emoji 图标）、`juejin.cn`（`.markdown-body` / `.article-title` / `.author-name`）。
2. **通用静态解析**：`trafilatura` 主提取。
3. **通用兜底**：正文不足时依次尝试 `article/main/[role=main]` 语义容器 → JSON-LD `articleBody`。
4. 正文统一转成有序 `<p>` + `<figure><img></figure>`；短正文/反爬页返回 `blocked`。
5. 微信图片（`*.qpic.cn` / `*.qlogo.cn`）在 `content_html` 中自动改写为 `/api/image?url=...` 代理地址，绕开 Referer 防盗链。

## API

`POST /api/parse`

```json
{"url": "https://sspai.com/post/xxxxx"}
```

成功：

```json
{
  "ok": true,
  "article": {
    "title": "...",
    "author": "...",
    "site": "...",
    "domain": "sspai.com",
    "abs": "...",
    "words": 3240,
    "mins": 8,
    "imgs": 12,
    "content_html": "<p>...</p>",
    "url": "https://..."
  }
}
```

失败：`{"ok": false, "error": "blocked|network|unsupported", "url": "..."}`

健康检查：`GET /health`

### 图片代理

`GET /api/image?url=<urlencoded>`

- 服务端带来源站点 Referer（微信图片为 `https://mp.weixin.qq.com/`）抓取图片并返回字节。
- 仅接受 `image/png|jpeg|webp|gif|avif|bmp`，单张上限 8MiB，响应 `Cache-Control: public, max-age=604800, immutable`。
- 磁盘缓存目录 `READKEEP_IMAGE_CACHE`（默认 `/opt/readkeep-parse/cache/images`），上限 `READKEEP_IMAGE_CACHE_MAX`（默认 300MiB），超限按最旧文件清理到 80%。
- 图片请求独立限流：默认每 IP 每分钟 300 次（`READKEEP_IMAGE_RATE_LIMIT`）。
- 代理基地址由 `READKEEP_PUBLIC_BASE` 决定（默认 `http://your-server-ip:3000`）。

## 本地运行

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

## 服务器部署（Oracle Linux 9）

```bash
useradd -r -s /sbin/nologin readkeep || true
mkdir -p /opt/readkeep-parse
cp app.py requirements.txt /opt/readkeep-parse/
cd /opt/readkeep-parse
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
chown -R readkeep:readkeep /opt/readkeep-parse
cp readkeep-parse.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now readkeep-parse
firewall-cmd --permanent --add-port=3000/tcp
firewall-cmd --reload
```

## 安全约束

- 仅允许 http/https 公网地址，逐跳校验重定向，阻止内网/回环/链路本地地址（SSRF）。
- 单次响应上限 5MiB（微信长文 HTML 约 4MiB），请求超时 8s/20s，最多 5 次重定向。
- 简单内存限流：解析默认每 IP 每分钟 30 次（`READKEEP_RATE_LIMIT`），图片代理 300 次（`READKEEP_IMAGE_RATE_LIMIT`）。
- 图片代理复用同一套 SSRF 校验，并限制为图片类型与 8MiB 上限，不可作为通用代理滥用。
- systemd `MemoryHigh=120M` / `MemoryMax=180M`，1 worker + 1 thread，避免拖垮 512MiB 实例。

## 已知限制

- 反爬页（如 36氪安全检测页）返回 `blocked`，不会假成功；需要浏览器兜底时再升级规格并接 Patchright。
- 知乎专栏当前返回 `blocked`（反爬）。
- `content_html` 支持 `<p>` 文本与 `<figure class="rd-fig"><img ...></figure>` 图片块；微信图片走服务端代理并落盘缓存，其他站点图片仍为远程 URL，不保证离线可见。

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
