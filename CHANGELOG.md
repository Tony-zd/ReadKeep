# Changelog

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
