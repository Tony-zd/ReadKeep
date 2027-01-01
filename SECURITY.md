# 安全策略

## 报告漏洞

请**不要**通过公开 Issue 报告安全漏洞。请使用 GitHub 的 Private vulnerability reporting（仓库 Security 标签页 → Report a vulnerability），或通过 Issue 私下联系维护者。

报告时请附：影响版本（APK versionName / 服务端版本）、复现方式、影响评估。会在 7 天内确认、修复后发布补丁版本并致谢。

## 范围

- Android 客户端（`android-app/`）：本地数据存储、WebView 桥接、权限使用。
- 解析服务（`server/parse-service/`）：鉴权、SSRF 校验、限流、文件与图片处理。

## 已知设计基线

- 客户端与服务的通信强制 HTTPS + Bearer Token；Token 支持多值平滑轮换。
- 解析服务对目标 URL 做 SSRF 校验（拒绝内网 / 回环地址），对图片做类型与大小限制。
- 仓库内示例地址均为占位值（`https://readkeep.example.com`），请勿在 Issue / PR / 截图中暴露你的真实部署信息。
