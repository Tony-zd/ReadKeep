/**
 * 正文解析命中率验证脚本。
 *
 * 直接调用 ReadKeep 源码中的 extractReadableContent()，不做任何解析逻辑的重写，
 * 以保证验证结果对 fork 方案有真实参考价值。
 *
 * 用法：pnpm exec tsx .scratch/parse-eval/run.ts --urls .scratch/parse-eval/urls.txt
 */
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { parseArgs } from "node:util";

const DEFAULT_UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

interface SiteResult {
  url: string;
  status: number | null;
  fetchMs: number;
  htmlBytes: number;
  htmlSlug: string;
  parseMs: number | null;
  error: string | null;
  hasReadable: boolean;
  textChars: number;
  paragraphCount: number;
  imageCount: number;
  imageWithSrc: number;
  assessment: Record<string, unknown> | null;
  excerpt: string;
}

function slugify(url: string, index: number): string {
  const host = (() => {
    try {
      return new URL(url).hostname.replace(/[^a-z0-9]/gi, "-");
    } catch {
      return "invalid";
    }
  })();
  return `${String(index).padStart(2, "0")}-${host}`.slice(0, 80);
}

function isBlockingPage(html: string): string | null {
  const lower = html.toLowerCase();
  const markers = [
    "just a moment",
    "checking your browser",
    "attention required! | cloudflare",
    "enable javascript and cookies to continue",
    "verify you are human",
    "访问验证",
    "请输入验证码",
  ];
  for (const m of markers) {
    if (lower.includes(m)) return m;
  }
  return null;
}

async function fetchHtml(
  url: string,
  ua: string,
  timeoutMs: number,
): Promise<{ html: string; status: number; ms: number }> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const started = Date.now();
  try {
    const res = await fetch(url, {
      redirect: "follow",
      signal: controller.signal,
      headers: {
        "User-Agent": ua,
        Accept:
          "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
      },
    });
    const html = await res.text();
    return { html, status: res.status, ms: Date.now() - started };
  } finally {
    clearTimeout(timer);
  }
}

async function main() {
  const { values } = parseArgs({
    options: {
      urls: { type: "string", default: ".scratch/parse-eval/urls.txt" },
      out: { type: "string", default: ".scratch/parse-eval/result.json" },
      concurrency: { type: "string", default: "3" },
      timeout: { type: "string", default: "25000" },
      ua: { type: "string", default: DEFAULT_UA },
    },
  });

  const root = path.resolve(process.cwd());
  const urlsPath = path.resolve(root, values.urls);
  const outPath = path.resolve(root, values.out);
  const htmlDir = path.join(path.dirname(outPath), "html");
  const readableDir = path.join(path.dirname(outPath), "readable");
  await mkdir(htmlDir, { recursive: true });
  await mkdir(readableDir, { recursive: true });

  const raw = await readFile(urlsPath, "utf8");
  const urls = raw
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line && !line.startsWith("#"));

  console.log(`[parse-eval] ${urls.length} URLs, concurrency=${values.concurrency}`);
  const concurrency = Math.max(1, Number(values.concurrency) || 3);
  const timeoutMs = Number(values.timeout) || 25000;
  const results: SiteResult[] = new Array(urls.length);

  let cursor = 0;
  async function worker() {
    while (cursor < urls.length) {
      const idx = cursor++;
      const url = urls[idx];
      const slug = slugify(url, idx);
      const result: SiteResult = {
        url,
        status: null,
        fetchMs: 0,
        htmlBytes: 0,
        htmlSlug: slug,
        parseMs: null,
        error: null,
        hasReadable: false,
        textChars: 0,
        paragraphCount: 0,
        imageCount: 0,
        imageWithSrc: 0,
        assessment: null,
        excerpt: "",
      };
      try {
        const { html, status, ms } = await fetchHtml(url, values.ua, timeoutMs);
        result.status = status;
        result.fetchMs = ms;
        result.htmlBytes = html.length;
        await writeFile(path.join(htmlDir, `${slug}.html`), html, "utf8");

        const blocking = isBlockingPage(html);
        if (blocking) {
          result.error = `blocking-page:${blocking}`;
          console.log(`[${idx + 1}/${urls.length}] ${url} -> BLOCKED(${blocking})`);
          results[idx] = result;
          continue;
        }

        const { extractReadableContent } = await import("./parser");
        const parseStart = Date.now();
        const parsed = extractReadableContent(html, url);
        result.parseMs = Date.now() - parseStart;
        result.assessment = { extractor: parsed.extractor, isProbablyReaderable: parsed.isProbablyReaderable };

        if (parsed.content) {
          const content = parsed.content;
          await writeFile(
            path.join(readableDir, `${slug}.html`),
            content,
            "utf8",
          );
          const imgMatches = content.match(/<img\b[^>]*>/gi) ?? [];
          result.imageCount = imgMatches.length;
          result.imageWithSrc = imgMatches.filter((tag) =>
            /\bsrc\s*=/i.test(tag),
          ).length;
          result.paragraphCount =
            content.match(/<p\b[^>]*>/gi)?.length ?? 0;
          const plain = content
            .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, " ")
            .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, " ")
            .replace(/<[^>]+>/g, " ")
            .replace(/&nbsp;/g, " ")
            .replace(/\s+/g, " ")
            .trim();
          result.textChars = plain.length;
          result.excerpt = plain.slice(0, 160);
          result.hasReadable = plain.length >= 200;
        }
        console.log(
          `[${idx + 1}/${urls.length}] ${url} -> status=${status} chars=${result.textChars} imgs=${result.imageCount} parseMs=${result.parseMs}`,
        );
      } catch (e) {
        result.error = e instanceof Error ? e.message : String(e);
        console.log(`[${idx + 1}/${urls.length}] ${url} -> ERROR ${result.error}`);
      }
      results[idx] = result;
    }
  }

  await Promise.all(
    Array.from({ length: Math.min(concurrency, urls.length) }, () => worker()),
  );

  const ok = results.filter((r) => r.hasReadable).length;
  const fetched = results.filter((r) => r.status !== null && r.status < 400).length;
  const summary = {
    generatedAt: new Date().toISOString(),
    total: results.length,
    fetched,
    readable: ok,
    fetchSuccessRate: +(fetched / results.length).toFixed(3),
    readableRateOverall: +(ok / results.length).toFixed(3),
    readableRateOfFetched: fetched ? +(ok / fetched).toFixed(3) : 0,
    medianChars: median(results.map((r) => r.textChars)),
    totalImages: results.reduce((s, r) => s + r.imageCount, 0),
    totalImagesWithSrc: results.reduce((s, r) => s + r.imageWithSrc, 0),
    results,
  };
  await writeFile(outPath, JSON.stringify(summary, null, 2), "utf8");
  console.log(
    `\n[parse-eval] fetched=${fetched}/${results.length} readable=${ok}/${results.length} (${(summary.readableRateOverall * 100).toFixed(1)}%) medianChars=${summary.medianChars}`,
  );
  console.log(`[parse-eval] report -> ${outPath}`);
}

function median(nums: number[]): number {
  if (!nums.length) return 0;
  const sorted = [...nums].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

void main();
