# ADR-0005: Android 端采用 Capacitor + 本地优先架构

- 状态：已接受
- 日期：2026-12-19
- 关联：ADR-0001（fork Karakeep）、ADR-0004（离线优先本地权威）、`docs/需求基线.md`

## 背景

需求基线确定：自用 Android 长文书柜，五阶段旅程（采集 → 解析 → 入库 → 阅读 → 沉淀），
本地权威 + 离线可读写。`apps/mobile` 现有 Expo/React Native 实现是给 Karakeep 多端用的，
与「自用单一设备、重排版、重标注锚定」的定位冲突。Oracle Cloud 机器还未就位，解析服务暂不可用。

## 决策

**Android 端不做 RN 改造，另建 Capacitor 单页应用**（`android-app/`），复用 CardWallet 验证过的
Capacitor 工程 + 本机构建流水线（JDK21 / Gradle 8.11.1 / AGP 8.7.2）。服务端处理解析，客户端只做 UI 与本地库。

三项关键选择：

1. **Capacitor + 原生 WebView**：阅读器排版（宋体/行距/字距/页边距/标注锚定/翻页）以 CSS/JS 精确控制，
   原型（甲案纸书）的 40 交互断言可直接转为生产页面验收。
2. **数据层 SQLite 原生 + localStorage 降级**：`@capacitor-community/sqlite@7.0.3` 走系统 SQLite；
   桌面预览/CI 走 localStorage 同接口降级。FTS5 在部分 Android 系统 SQLite 缺失，P0 用 `LIKE` 参数绑定，
   FTS5 列为 P1。
3. **解析适配层 + mock**：契约 `POST /api/parse {url} → {ok, article}`，客户端 `mock`/`remote` 双模式。
   甲骨文机器就位后只改服务地址，客户端零改动。反爬页识别（安全检测页不得判成功）由服务端负责（36氪事故点）。

## 影响

- 正文内容与标注存 `content_html` + TextQuote（quote/prefix/suffix/para_index），重解析后锚定重新定位。
- 备份 = 拷贝 SQLite 文件与 assets；本地权威下无服务端与多端冲突。
- ADR-0002 商业化（¥68/年、账号、支付）继续冻结，`android-app/` 不在 pnpm workspace（根 `pnpm-workspace.yaml`
  只收 `packages/*` 等），独立 npm 管理。
- 结构化数据（文章/标注/标签/设置）进 SQLite；演示种子数据在正式版去除。

## 不决策 / 待甲骨文

- 真机 SQLite 路径与备份方式：待真机冒烟校准
- 解析远程服务地址/鉴权：待甲骨文部署
- release 签名：待需要分发时完成（当前 debug 构建）