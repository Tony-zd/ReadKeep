# 正文解析命中率验证

目标：用 Karakeep 的真实解析函数 `extractReadableContent()` 跑一批科技/生活站点 URL，量化：

- 正文提取成功率
- 正文字符数 / 段落数分布
- 图片保留率（正文中的 `<img>` 数量、有 src 的比例）
- readerViewAssessment（Karakeep 自己的可读性评分）

## 设计

不是另写一套解析器，而是直接调用 ReadKeep 源码里的 `extractReadableContent()`：

```
apps/workers/workers/utils/html/readableContent.ts
```

依赖链：`getSiteAdapters()` import 了 `sites/index.ts`，后者会拉入 `reddit`/`youtube` 的 metascraper，
它们又依赖 `@karakeep/shared/*`。因此脚本用 `tsx` 在项目根跑，让 pnpm workspace 解析生效。

抓取策略：第一版用 Node 原生 fetch 拿静态 HTML（模拟 Karakeep 的 HTTP 快速路径，不走无头浏览器）。
这是「规则解析」路径，正是 fork 方案宣称的低成本主路径。JS Heavy 站点会在这里失败，属于预期结果——
后续可加 `--browser` 走完整 `crawlAdhoc.ts` 的 Patchright 路径做对照。

## 用法

```bash
cd ReadKeep
npx tsx .scratch/parse-eval/run.ts --urls .scratch/parse-eval/urls.txt --out .scratch/parse-eval/result.json
```

可选参数：

- `--concurrency 4`  并发数，默认 3
- `--timeout 25000`  单站超时 ms
- `--ua <string>`    自定义 UA

## 产物

- `result.json`：逐站明细 + 汇总
- `html/*.html`：每站抓取的原始 HTML（供人工核对误判）
- `readable/*.html`：提取出的正文 HTML（供人工核对质量）
