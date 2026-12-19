/**
 * 与 apps/workers/workers/utils/html/readableContent.ts 同构的解析核心。
 *
 * 唯一差异：去掉了需要 @karakeep/shared workspace 注入的站点适配器
 * （getSiteAdapters）和 readerViewAssessment 的完整评分，因为本验证只关心
 * 「Defuddle → Readability → DOMPurify + 懒加载图片归一化」这条主路径的命中率。
 * 源码路径与算法顺序保持一致，便于把结论直接映射回 fork 方案。
 */
import { Readability } from "@mozilla/readability";
import { DefuddleClass } from "defuddle/node";
import DOMPurify from "dompurify";
import { JSDOM } from "jsdom";
import { parseHTML } from "linkedom";

const LAZY_SRC_ATTRS = [
  "data-src",
  "data-actualsrc",
  "data-srv",
  "data-original",
  "data-lazy",
  "data-lazyload",
  "data-img-src",
  "data-url",
];

function isPlaceholderDataImage(src: string): boolean {
  const s = src.replace(/\s/g, "").toLowerCase();
  return (
    s.length <= 200 &&
    (s.startsWith("data:image/gif") || s.startsWith("data:image/png"))
  );
}

function attachDocumentUrls(document: Document, url: string, baseUri: string) {
  const shim = document as unknown as Record<string, unknown>;
  shim.URL = url;
  Object.defineProperty(document, "documentURI", { value: url, configurable: true });
  Object.defineProperty(document, "baseURI", { value: baseUri, configurable: true });
}

function parseSourceDocument(html: string, url: string): Document {
  let { document } = parseHTML(html);
  if (document.documentElement?.tagName !== "HTML") {
    const wrapped = /<body[\s>/]/i.test(html)
      ? `<!doctype html><html>${html}</html>`
      : `<!doctype html><html><head></head><body>${html}</body></html>`;
    ({ document } = parseHTML(wrapped));
  }
  const root = document.documentElement;
  if (root) {
    const existing = Array.from(root.children).find(
      (el) => el.tagName === "BODY" || el.tagName === "FRAMESET",
    );
    if (!existing || existing.tagName === "BODY") {
      let body = existing ?? null;
      const firstBodyChild = body?.firstChild ?? null;
      let seenBody = false;
      for (const child of Array.from(root.childNodes)) {
        if (child === body) {
          seenBody = true;
          continue;
        }
        if (child.nodeType === 1 && (child as Element).tagName === "HEAD") continue;
        if (body && child.nodeType === 3 && !(child.textContent ?? "").trim()) continue;
        if (!body) {
          body = document.createElement("body");
          root.appendChild(body);
        }
        if (!seenBody && firstBodyChild) body.insertBefore(child, firstBodyChild);
        else body.appendChild(child);
      }
      if (!body) root.appendChild(document.createElement("body"));
    }
  }
  const doc = document as unknown as Document;
  const shim = document as unknown as Record<string, unknown>;
  if (!shim.styleSheets) shim.styleSheets = [];
  const defView = shim.defaultView as { getComputedStyle?: () => { display: string } } | null;
  if (defView && !defView.getComputedStyle) {
    defView.getComputedStyle = () => ({ display: "" });
  }
  let baseUri = url;
  const baseHref = doc.querySelector("base[href]")?.getAttribute("href");
  if (baseHref) {
    try {
      baseUri = new URL(baseHref, url).href;
    } catch {
      // ignore invalid base
    }
  }
  attachDocumentUrls(doc, url, baseUri);
  return doc;
}

function normalizeLazyLoadImages(document: Document) {
  for (const img of Array.from(document.querySelectorAll("img"))) {
    const src = img.getAttribute("src") ?? "";
    if (src && src !== "#" && !isPlaceholderDataImage(src)) continue;
    for (const attr of LAZY_SRC_ATTRS) {
      const value = img.getAttribute(attr);
      if (value && value.trim() && !value.startsWith("data:")) {
        img.setAttribute("src", value.trim());
        break;
      }
    }
  }
}

function runDefuddle(document: Document, url: string): string | null {
  const result = new DefuddleClass(document, {
    url,
    useAsync: false,
    fetch: () => {
      throw new Error("Defuddle attempted a network request");
    },
  }).parse();
  return result.content || null;
}

function runReadability(document: Document, url: string): string | null {
  const clone = document.cloneNode(true) as Document;
  attachDocumentUrls(clone, url, document.baseURI || url);
  const result = new Readability(clone).parse();
  return typeof result?.content === "string" ? result.content : null;
}

function hasVisibleContent(root: HTMLElement): boolean {
  return (
    !!root.textContent?.trim() ||
    !!root.querySelector("img, picture, video, audio, iframe, svg")
  );
}

export interface ParseResult {
  content: string | null;
  extractor: "defuddle" | "readability" | null;
  isProbablyReaderable: boolean;
}

export function extractReadableContent(html: string, url: string): ParseResult {
  const source = parseSourceDocument(html, url);
  const purifyWindow = new JSDOM("").window;
  try {
    normalizeLazyLoadImages(source);
    const purify = DOMPurify(purifyWindow);
    const extractors: Array<{ name: "defuddle" | "readability"; fn: () => string | null }> = [
      { name: "defuddle", fn: () => runDefuddle(source, url) },
      { name: "readability", fn: () => runReadability(source, url) },
    ];
    let purifiedHTML: string | null = null;
    let used: "defuddle" | "readability" | null = null;
    for (const { name, fn } of extractors) {
      const content = fn();
      if (!content) continue;
      const sanitized = purify.sanitize(content);
      purifyWindow.document.body.innerHTML = sanitized;
      if (hasVisibleContent(purifyWindow.document.body)) {
        purifiedHTML = sanitized;
        used = name;
        break;
      }
    }
    const isProbablyReaderable = new Readability(source.cloneNode(true) as Document).parse() !== null;
    return { content: purifiedHTML, extractor: used, isProbablyReaderable };
  } finally {
    purifyWindow.close();
  }
}
