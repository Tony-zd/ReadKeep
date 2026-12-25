# ReadKeep

> 一个给自己用的离线长文书柜：把文章从信息流里抽出来，安静地读完、划重点、写批注。

ReadKeep 是面向 Android 的本地优先稍后读应用。正文、图片、高亮、批注、标签与搜索数据都保存在本机 SQLite，不依赖账号，也不依赖云端知识库；服务端只负责把网页正文解析成干净的 HTML。

本仓库 fork 自 [Karakeep](https://github.com/karakeep-app/karakeep)，在其代码基础上重构出独立的 Android 客户端与轻量解析服务。上游代码与相关文档仍保留在仓库中；ReadKeep 自研部分见下方许可证说明。

## 下载

- **Gitee Release v1.0.14**：<https://gitee.com/zhongda-st/readkeep/releases/tag/v1.0.14>
- **APK 直链**：<https://gitee.com/zhongda-st/readkeep/releases/download/v1.0.14/readkeep-v1.0.14.apk>
- **备用直链（GitHub Pages）**：<https://tony-zd.github.io/cardwallet-release/apk/readkeep-latest.apk>
- **多应用下载页**：<https://tony-zd.github.io/cardwallet-release/download.html>

## 功能

- **采集**：粘贴文章链接，服务端静态解析正文与图片；反爬页明确失败，不产生“假成功”的空条目。
- **解析服务**：`server/parse-service`，Python + trafilatura + 站点适配器，适配微信公众号、掘金，通用覆盖公开 CMS / 博客 / 媒体文章页。
- **阅读器**：
  - 微信读书式满屏多栏分页，支持字号、行距、页边距、字体、日间 / 夜间 / 墨屏主题。
  - 分页 / 连续两种阅读方式。
  - 分页模式支持左右分块点击、水平滑动、底部页码按钮翻页，并做防误触处理。
  - 图文混排，保留图片顺序。
- **标注**：四色高亮、批注、复制；已标记内容再次点击可改色或取消标记。
- **本地数据**：SQLite 本地权威，支持全文搜索、标签筛选、摘要、JSON 导出。
- **系统适配**：Android 系统返回键逐级回退；状态栏安全区适配；WebView 选区菜单由应用内接管。

## 目录

```text
android-app/                 Capacitor 7 Android SPA（www + android 工程）
server/parse-service/        轻量正文解析服务（Flask + gunicorn + trafilatura）
docs/                        需求基线、ADR、交互设计稿
.github/  packages/  apps/   Karakeep 上游代码与文档（ReadKeep 的 fork 基础）
```

项目规划：

- [需求基线](docs/需求基线.md)
- [架构决策记录](docs/adr/)
- [下一阶段优化技术方案](docs/优化技术方案.md)：公网安全、完整备份、自托管部署、异步解析、图片离线、MCP 与多端同步的分阶段实施路线。

## 构建 Android

```bash
cd android-app
npm install
bash build-apk.sh debug
# release 构建需要本机 android/keystore.properties 与 keystore（均不入库）
bash build-apk.sh release
```

产物：

- `android-app/android/app/build/outputs/apk/debug/app-debug.apk`
- `android-app/android/app/build/outputs/apk/release/app-release.apk`

## 部署解析服务

```bash
cd server/parse-service
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

接口：

```http
POST /api/parse
Content-Type: application/json

{"url":"https://sspai.com/post/120954"}
```

返回 `{ ok: true, article: { title, author, site, domain, abs, words, mins, imgs, content_html, url } }`；失败返回 `{ ok: false, error: "blocked|network|unsupported" }`。完整部署与安全约束见 [`server/parse-service/README.md`](server/parse-service/README.md)。

## 解析覆盖

| 站点 | 方式 | 状态 |
|---|---|---|
| 少数派 / 爱范儿 / 极客公园等公开 CMS | 通用静态解析 | 已实测 |
| 微信公众号 `mp.weixin.qq.com` | 站点适配器 | 已实测（正文 + 图片） |
| 掘金 `juejin.cn` | 站点适配器 | 已实测 |
| 36氪 / 知乎专栏 | 反爬 | 返回 `blocked`，需要浏览器兜底时再升级规格 |

## 许可证

ReadKeep 自研部分（`android-app/`、`server/parse-service/`、`docs/design/`、`docs/adr/`）采用 **MIT License**，见 [`LICENSE-MIT`](LICENSE-MIT)。

本仓库 fork 自 [Karakeep](https://github.com/karakeep-app/karakeep)，上游代码及其衍生部分继续遵循 **AGPL-3.0**，见 [`LICENSE`](LICENSE)。对外分发或修改上游部分时请同时遵守 AGPL-3.0。
