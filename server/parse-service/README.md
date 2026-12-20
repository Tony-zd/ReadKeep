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
- 知乎专栏当前返回 `blocked`（反爬）。
- `content_html` 支持 `<p>` 文本与 `<figure class="rd-fig"><img ...></figure>` 图片块，图片为远程 URL，不保证离线可见。

## 实测覆盖（2026-12-20）

| 站点 | 结果 |
|---|---|
| 少数派 sspai.com | 成功（图文） |
| 爱范儿 ifanr.com | 成功（图文） |
| 极客公园 geekpark.net | 本机基线静态提取通过，服务端待复测 |
| 微信公众号 mp.weixin.qq.com | 成功（正文） |
| 掘金 juejin.cn | 成功（正文） |
| 36氪 36kr.com | blocked（安全检测页） |
| 知乎专栏 zhuanlan.zhihu.com | blocked（反爬） |
