# ReadKeep Parse Service（方案一）

轻量静态解析服务：`requests` 抓取 + `trafilatura` 提取正文，**不启动无头浏览器**，面向 512MiB 小内存机器。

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
- 单次响应上限 3MiB，请求超时 8s/20s，最多 5 次重定向。
- 简单内存限流：默认每 IP 每分钟 30 次，可用 `READKEEP_RATE_LIMIT` 调整。
- systemd `MemoryMax=320M`，避免拖垮 512MiB 实例。

## 已知限制

- 反爬页（如 36氪安全检测页）返回 `blocked`，不会假成功；需要浏览器兜底时再升级规格并接 Patchright。
- 当前只返回纯文本 `<p>` 段落，图片仅计数不内嵌到 `content_html`。
