# 参与贡献

感谢你对 ReadKeep 的关注。提交 Issue 或 Pull Request 前请先阅读本说明。

## 提交 Issue

- **Bug 反馈**：请附带 Android 版本（设置页可见）、复现步骤、预期与实际行为；涉及解析失败时附上目标链接（可脱敏域名）。
- **功能建议**：先在已有 Issue 中搜索，避免重复；说明使用场景而非仅描述功能点。
- **安全漏洞**：请勿公开发布，走 [安全策略](SECURITY.md) 中的私密渠道。

## 提交 Pull Request

1. Fork 后从 `main` 拉出功能分支，一个 PR 聚焦一件事。
2. 提交前确保：
   - `android-app` 改动通过 `build-apk.sh debug` 构建；
   - `server/parse-service` 改动通过 `python -m pytest tests/`；
   - 不引入新的敏感信息（真实服务器地址、Token、keystore、书签数据）。
3. Commit message 用中文一行式：`fix: 修复跨段落标注（v1.0.x）` 或 `feat: 新增××功能`。

## 代码约定

- 前端为无框架 vanilla JS（`android-app/www/js/`），保持零依赖、函数式拆分与中文注释。
- 解析服务遵循现有 Flask 蓝图结构与 `openapi.yaml` 契约，接口变更需同步契约文档。
