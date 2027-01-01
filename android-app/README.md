# ReadKeep Android 端（Capacitor SPA）

自用长文离线书柜的 Android 端。甲案「纸书」视觉语言，Capacitor 7 单页应用，数据本地权威（ADR-0004）。

## 目录

- `www/` —— 前端源码（index.html + css/ + js/）
  - `js/app.js` 应用主逻辑（路由/渲染/事件/数据编排）
  - `js/db.js` 数据层适配：SQLite（真机）↔ localStorage（桌面调试）
  - `js/parse.js` 解析适配层：mock ↔ remote
  - `js/icons.js` 内联 SVG 图标库
- `android/` —— Capacitor 生成的原生工程（`npx cap add android`）
- `build-apk.sh` —— 本机 APK 构建脚本（复用 CardWallet 工具链）

## 开发命令

```bash
npm install
npx cap sync android        # 同步 www → android/assets/public
bash build-apk.sh debug     # 构建 debug APK
bash build-apk.sh release   # 构建 release APK
```

## 构建环境（本机）

| 项 | 值 |
|---|---|
| JAVA_HOME | `D:/Environment/Mobile/jdk-21` |
| Gradle | `D:/Environment/Mobile/gradle-8.11.1` |
| Android SDK | `D:/Environment/Mobile/android-sdk`（AGP 8.7.2） |

均为 `build-apk.sh` 进程内导出，不修改系统环境变量。

## SQLite 插件校准（重要）

`www/js/db.js` 的 `makeNativeBackend` 已按 `@capacitor-community/sqlite@7.0.3` 的
`dist/esm/definitions.d.ts` 校准真实 API：

- `CapacitorSQLite.createConnection(database,encrypted,mode,version,readonly)` → `SQLiteDBConnection`
- `conn.open()` / `conn.execute(sql)` / `conn.query(sql,values)` → `{values:[row,...]}`
- `conn.run(sql,values)` → `{changes:{changes,lastId}}`

FTS5 在部分 Andriod 系统 SQLite 缺失，P0 搜索用 `LIKE` 参数绑定（本地数百篇足够快），
FTS5 全文索引列为 P1 优化。升级插件后请用 `grep definitions.d.ts` 复核签名，勿凭记忆假设。

## 解析服务契约

`POST {service}/api/parse` body `{url}` → 成功 `{ok:true, article:{title,author,site,domain,abs,words,mins,imgs,content_html}}`
失败 `{ok:false, error:'blocked'|'network'|'unsupported', url}`

`SERVICE_MODE`（设置 → 解析服务）：
- `mock`：内嵌样例数据（开发调试，无需服务端）
- `remote`：对接自部署的解析服务（`server/parse-service/`，HTTPS + Bearer Token）

## 已知限制

- release 签名：需本机准备 keystore 与 `android/keystore.properties`（均不入库），见根 README「快速开始」
- 真机 SQLite 路径：`CapacitorSQLite.createConnection` 使用默认数据库目录，备份即拷贝该 SQLite 文件
- `rdnotes2`/`newnote` 等覆盖层：阅读器「标注」面板与批注编辑已实现，细节按原型校准