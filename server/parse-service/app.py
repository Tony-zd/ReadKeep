#!/usr/bin/env python3
"""ReadKeep 轻量正文解析服务（方案一：纯静态抓取 + trafilatura）。

接口契约（与 android-app/www/js/parse.js 对齐）：
  POST /api/parse  {"url": "https://..."}
  -> {"ok": true, "article": {title, author, site, domain, abs, words, mins,
                              imgs, content_html, url}}
  -> {"ok": false, "error": "blocked" | "network" | "unsupported", "url": "..."}

设计约束：
- 512MiB 小内存机器，不启动浏览器；单 worker + 线程。
- 防 SSRF：仅允许公网 http/https，并逐跳校验重定向目标。
- 响应上限 3MiB、超时、限流，避免被当成公开代理滥用。
"""
from __future__ import annotations

import hashlib
import html as html_lib
import ipaddress
import json
import logging
import os
import re
import socket
import threading
import time
from collections import defaultdict, deque
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote, urljoin, urlparse

import requests
import trafilatura
from flask import Flask, Response, jsonify, request
from lxml import html as lxml_html

logging.basicConfig(
    level=os.environ.get("READKEEP_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("readkeep.parse")

APP_VERSION = "0.3.1"
MAX_BODY_BYTES = 8 * 1024
MAX_HTML_BYTES = 5 * 1024 * 1024
FETCH_TIMEOUT = (8, 20)
MAX_REDIRECTS = 5
MIN_TEXT_CHARS = 200
RATE_LIMIT_PER_MINUTE = int(os.environ.get("READKEEP_RATE_LIMIT", "30"))

# 图片代理：微信图片按 Referer 防盗链，服务端带微信 Referer 抓取后转给客户端。
IMAGE_CACHE_DIR = os.environ.get(
    "READKEEP_IMAGE_CACHE", "/opt/readkeep-parse/cache/images"
)
IMAGE_CACHE_MAX_BYTES = int(
    os.environ.get("READKEEP_IMAGE_CACHE_MAX", str(300 * 1024 * 1024))
)
MAX_IMAGE_BYTES = 12 * 1024 * 1024
IMAGE_TIMEOUT = (8, 20)
MAX_IMAGE_REDIRECTS = 3
IMAGE_RATE_LIMIT_PER_MINUTE = int(os.environ.get("READKEEP_IMAGE_RATE_LIMIT", "300"))
PUBLIC_BASE = (
    os.environ.get("READKEEP_PUBLIC_BASE") or "http://your-server-ip:3000"
).rstrip("/")

IMAGE_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/avif": "avif",
    "image/bmp": "bmp",
}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

BLOCK_MARKERS = (
    "安全检测",
    "访问验证",
    "人机验证",
    "verify you are human",
    "just a moment",
    "checking your browser",
    "enable javascript and cookies",
    "cf-chl",
    "request unsuccessful",
    "access denied",
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES

_rate_lock = threading.Lock()
_rate_hits: Dict[str, deque] = defaultdict(deque)


def _allow_request(ip: str, limit: int = RATE_LIMIT_PER_MINUTE, bucket: str = "parse") -> bool:
    now = time.time()
    key = bucket + ":" + ip
    with _rate_lock:
        hits = _rate_hits[key]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= limit:
            return False
        hits.append(now)
        # 防止大量不同 IP 撑爆字典
        if len(_rate_hits) > 5000:
            for old_key in list(_rate_hits.keys())[:1000]:
                if old_key != key:
                    _rate_hits.pop(old_key, None)
        return True


def _clean_text(value: object) -> str:
    if value is None:
        return ""
    text = html_lib.unescape(str(value))
    text = text.replace("\x00", " ")
    return re.sub(r"\s+", " ", text).strip()


def _is_public_ip(ip_text: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_text)
    except ValueError:
        return False
    return not (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    )


def _validate_url(url: str) -> Tuple[bool, str]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "unsupported"
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        infos = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, ValueError):
        return False, "network"
    if not infos:
        return False, "network"
    for info in infos:
        ip_text = info[4][0]
        if not _is_public_ip(ip_text):
            return False, "blocked"
    return True, ""


def _decode_html(data: bytes, response: requests.Response) -> str:
    enc = response.encoding
    if not enc or enc.lower() in ("iso-8859-1", "latin-1"):
        match = re.search(
            rb"charset\s*=\s*[\"']?\s*([A-Za-z0-9._-]+)", data[:8192], re.I
        )
        if match:
            enc = match.group(1).decode("ascii", "ignore")
        else:
            enc = response.apparent_encoding or "utf-8"
    try:
        return data.decode(enc, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def _fetch_html(url: str) -> Tuple[Optional[str], str, str]:
    """返回 (html, error, final_url)。"""
    session = requests.Session()
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    current = url
    try:
        for _ in range(MAX_REDIRECTS + 1):
            ok, error = _validate_url(current)
            if not ok:
                return None, error, current
            try:
                resp = session.get(
                    current,
                    headers=headers,
                    timeout=FETCH_TIMEOUT,
                    stream=True,
                    allow_redirects=False,
                )
            except requests.Timeout:
                return None, "network", current
            except requests.RequestException as exc:
                log.info("fetch failed url=%s err=%s", current, exc)
                return None, "network", current

            with resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("Location")
                    if not location:
                        return None, "network", current
                    current = urljoin(current, location)
                    continue
                if resp.status_code >= 400:
                    error = "blocked" if resp.status_code in (401, 403, 429, 503) else "network"
                    return None, error, current
                ctype = (resp.headers.get("Content-Type") or "").lower()
                if ctype and not any(
                    token in ctype for token in ("html", "xml", "text/plain")
                ):
                    return None, "unsupported", current

                chunks: List[bytes] = []
                size = 0
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    remaining = MAX_HTML_BYTES - size
                    if remaining <= 0:
                        break
                    chunks.append(chunk[:remaining])
                    size += min(len(chunk), remaining)
                    if size >= MAX_HTML_BYTES:
                        break
                data = b"".join(chunks)
                return _decode_html(data, resp), "", current
        return None, "network", current
    finally:
        session.close()


def _is_wechat_image(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host.endswith(".qpic.cn") or host.endswith(".qlogo.cn")


def _proxy_image_url(url: str) -> str:
    """微信图片改走服务端代理；其他站点保持原地址（客户端直连）。"""
    if not url or not _is_wechat_image(url):
        return url
    return PUBLIC_BASE + "/api/image?url=" + quote(url, safe="")


def _image_referer(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if host.endswith(".qpic.cn") or host.endswith(".qlogo.cn"):
        return "https://mp.weixin.qq.com/"
    return "https://%s/" % host if host else ""


def _sniff_image_type(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:2] == b"BM":
        return "image/bmp"
    return ""


def _fetch_image(url: str) -> Tuple[Optional[bytes], str, str]:
    """抓取图片字节，返回 (bytes, content_type, error)。"""
    session = requests.Session()
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    current = url
    try:
        for _ in range(MAX_IMAGE_REDIRECTS + 1):
            ok, error = _validate_url(current)
            if not ok:
                return None, "", error
            req_headers = dict(headers)
            referer = _image_referer(current)
            if referer:
                req_headers["Referer"] = referer
            try:
                resp = session.get(
                    current,
                    headers=req_headers,
                    timeout=IMAGE_TIMEOUT,
                    stream=True,
                    allow_redirects=False,
                )
            except requests.Timeout:
                return None, "", "network"
            except requests.RequestException as exc:
                log.info("image fetch failed url=%s err=%s", current, exc)
                return None, "", "network"

            with resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("Location")
                    if not location:
                        return None, "", "network"
                    current = urljoin(current, location)
                    continue
                if resp.status_code >= 400:
                    return None, "", "blocked"

                chunks: List[bytes] = []
                size = 0
                too_large = False
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    if size + len(chunk) > MAX_IMAGE_BYTES:
                        too_large = True
                        break
                    chunks.append(chunk)
                    size += len(chunk)
                if too_large:
                    return None, "", "too_large"
                data = b"".join(chunks)
                if not data:
                    return None, "", "network"

                ctype = (
                    (resp.headers.get("Content-Type") or "")
                    .split(";")[0]
                    .strip()
                    .lower()
                )
                if ctype not in IMAGE_TYPES:
                    ctype = _sniff_image_type(data)
                    if not ctype:
                        return None, "", "unsupported"
                return data, ctype, ""
        return None, "", "network"
    finally:
        session.close()


_image_cache_lock = threading.Lock()
_last_prune_ts = 0.0


def _image_cache_file(url: str, ext: str) -> str:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return os.path.join(IMAGE_CACHE_DIR, digest[:2], digest + "." + ext)


def _cache_get_image(url: str) -> Optional[Tuple[bytes, str]]:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    sub = os.path.join(IMAGE_CACHE_DIR, digest[:2])
    for ctype, ext in IMAGE_TYPES.items():
        path = os.path.join(sub, digest + "." + ext)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as fh:
                data = fh.read()
            if data:
                os.utime(path, None)
                return data, ctype
        except OSError:
            return None
    return None


def _prune_image_cache() -> None:
    global _last_prune_ts
    now = time.time()
    if now - _last_prune_ts < 120:
        return
    _last_prune_ts = now
    entries = []
    total = 0
    try:
        for root, _dirs, files in os.walk(IMAGE_CACHE_DIR):
            for name in files:
                path = os.path.join(root, name)
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                entries.append((st.st_mtime, st.st_size, path))
                total += st.st_size
    except OSError:
        return
    if total <= IMAGE_CACHE_MAX_BYTES:
        return
    target = int(IMAGE_CACHE_MAX_BYTES * 0.8)
    entries.sort(key=lambda item: item[0])
    for _mtime, size, path in entries:
        if total <= target:
            break
        try:
            os.remove(path)
            total -= size
        except OSError:
            pass


def _cache_put_image(url: str, data: bytes, ctype: str) -> None:
    ext = IMAGE_TYPES.get(ctype)
    if not ext:
        return
    with _image_cache_lock:
        try:
            path = _image_cache_file(url, ext)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + ".tmp%d" % threading.get_ident()
            with open(tmp, "wb") as fh:
                fh.write(data)
            os.replace(tmp, path)
            _prune_image_cache()
        except OSError as exc:
            log.info("image cache write failed url=%s err=%s", url, exc)


def _looks_blocked(raw_html: str) -> bool:
    head = raw_html[:30000].lower()
    return any(marker in head for marker in BLOCK_MARKERS)


def _fallback_title(raw_html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.I | re.S)
    if not match:
        return ""
    return _clean_text(match.group(1))[:160]


BLOCK_TAGS = {
    "p", "div", "section", "article", "main", "h1", "h2", "h3", "h4", "h5", "h6",
    "li", "blockquote", "pre", "figure", "figcaption",
}
SKIP_TAGS = {"script", "style", "noscript", "nav", "footer", "aside", "form", "svg"}


def _strip_noise(raw_html: str) -> str:
    cleaned = re.sub(r"<script\b[^>]*>.*?</script>", "", raw_html, flags=re.I | re.S)
    cleaned = re.sub(r"<style\b[^>]*>.*?</style>", "", cleaned, flags=re.I | re.S)
    return cleaned


def _image_src(el, final_url: str) -> str:
    for attr in ("data-src", "data-original", "data-actualsrc", "data-lazy", "src"):
        value = (el.get(attr) or "").strip()
        if not value or value.startswith("data:"):
            continue
        absolute = urljoin(final_url, value)
        if absolute.startswith(("http://", "https://")):
            return absolute
    return ""


def _walk_content(root, final_url: str):
    """按 DOM 顺序把正文节点转成 ['p' 文本, 'img' URL] 块。"""
    items = []
    imgs = 0
    buf = []

    def add_text(raw: str) -> None:
        text = _clean_text(raw)
        if len(text) < 2:
            return
        if items and items[-1][0] == "p" and items[-1][1] == text:
            return
        items.append(("p", text))

    def flush() -> None:
        if buf:
            add_text("".join(buf))
            buf.clear()

    def add_image(el) -> None:
        nonlocal imgs
        src = _image_src(el, final_url)
        if not src:
            return
        if "res.wx.qq.com/t/wx_fed/we-emoji" in src:
            return
        if items and items[-1] == ("img", src):
            return
        imgs += 1
        items.append(("img", src))

    def walk(node) -> None:
        if node.text:
            buf.append(node.text)
        for child in node:
            tag = child.tag.lower() if isinstance(child.tag, str) else ""
            if tag in SKIP_TAGS:
                pass
            elif tag in ("img", "graphic"):
                flush()
                add_image(child)
            elif tag == "br":
                buf.append("\n")
            elif tag in BLOCK_TAGS:
                flush()
                walk(child)
                flush()
            else:
                walk(child)
            if child.tail:
                buf.append(child.tail)

    walk(root)
    flush()
    return items, imgs


def _first_text(doc, xpath: str) -> str:
    try:
        nodes = doc.xpath(xpath)
    except Exception:
        return ""
    for node in nodes:
        text = _clean_text(node.text_content() if hasattr(node, "text_content") else node)
        if text:
            return text
    return ""


def _meta_content(doc, *names: str) -> str:
    for name in names:
        try:
            values = doc.xpath(
                '//meta[@property="%s"]/@content | //meta[@name="%s"]/@content' % (name, name)
            )
        except Exception:
            values = []
        for value in values:
            text = _clean_text(value)
            if text:
                return text
    return ""


def _jsonld_body(doc) -> str:
    try:
        scripts = doc.xpath('//script[contains(@type,"ld+json")]')
    except Exception:
        return ""
    for script in scripts:
        raw = script.text_content().strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        stack = [data]
        while stack:
            obj = stack.pop()
            if isinstance(obj, list):
                stack.extend(obj)
                continue
            if not isinstance(obj, dict):
                continue
            body = obj.get("articleBody")
            if isinstance(body, str) and len(_clean_text(body)) >= MIN_TEXT_CHARS:
                return body
            for value in obj.values():
                if isinstance(value, (dict, list)):
                    stack.append(value)
    return ""


def _build_article(items, title: str, author: str, site: str, description: str, final_url: str):
    text_blocks = [value for kind, value in items if kind == "p"]
    if not text_blocks:
        return None
    body_text = "\n\n".join(text_blocks)
    compact = re.sub(r"\s+", "", body_text)
    if len(compact) < MIN_TEXT_CHARS:
        return None

    domain = urlparse(final_url).netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    title = _clean_text(title) or domain
    author = _clean_text(author)
    site = _clean_text(site) or domain
    abs_text = _clean_text(description) or text_blocks[0][:80]

    parts = []
    for kind, value in items:
        if kind == "p":
            parts.append("<p>" + html_lib.escape(value, quote=False) + "</p>")
        else:
            src = _proxy_image_url(value)
            parts.append(
                '<figure class="rd-fig"><img src="'
                + html_lib.escape(src, quote=True)
                + '" alt="" loading="lazy"></figure>'
            )
    words = len(compact)
    mins = max(1, int(round(words / 400.0)))
    return {
        "title": title[:200],
        "author": author[:120],
        "site": site[:120],
        "domain": domain,
        "abs": abs_text[:240],
        "words": words,
        "mins": mins,
        "imgs": sum(1 for kind, _ in items if kind == "img"),
        "content_html": "".join(parts),
        "url": final_url,
    }


def _extract_with_adapter(raw_html: str, final_url: str, domain: str):
    """站点适配器：固定结构站点优先专用选择器，绕过通用启发式漏抓。"""
    if domain not in ("mp.weixin.qq.com", "juejin.cn"):
        return None
    try:
        doc = lxml_html.fromstring(_strip_noise(raw_html))
    except Exception:
        return None

    if domain == "mp.weixin.qq.com":
        nodes = doc.xpath('//*[@id="js_content"]')
        if not nodes:
            return None
        items, _ = _walk_content(nodes[0], final_url)
        title = _first_text(doc, '//*[@id="activity-name"]') or _meta_content(doc, "og:title")
        author = _first_text(doc, '//*[@id="js_name"]')
        desc = _meta_content(doc, "og:description", "description")
        return _build_article(items, title, author, "微信公众号", desc, final_url)

    if domain == "juejin.cn":
        nodes = doc.xpath('//*[contains(@class,"markdown-body")]')
        if not nodes:
            return None
        root = max(nodes, key=lambda n: len(n.text_content()))
        items, _ = _walk_content(root, final_url)
        title = _first_text(doc, '//h1[contains(@class,"article-title")]') or _meta_content(doc, "og:title")
        author = _first_text(doc, '//*[contains(@class,"author-name")]//*[contains(@class,"name")]')
        desc = _meta_content(doc, "og:description", "description")
        return _build_article(items, title, author, "掘金", desc, final_url)

    return None


def _items_chars(items) -> int:
    return len(re.sub(r"\s+", "", "\n".join(value for kind, value in items if kind == "p")))


def _extract_article(raw_html: str, source_url: str, final_url: str) -> Optional[dict]:
    domain = urlparse(final_url).netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]

    adapted = _extract_with_adapter(raw_html, final_url, domain)
    if adapted:
        return adapted

    meta = None
    try:
        meta = trafilatura.extract_metadata(raw_html)
    except Exception as exc:  # metadata 失败不影响正文提取
        log.info("metadata failed url=%s err=%s", source_url, exc)

    items = []
    try:
        content_raw = trafilatura.extract(
            raw_html,
            url=source_url,
            output_format="html",
            include_images=True,
            include_links=False,
            include_tables=False,
            favor_recall=True,
        )
        if content_raw and isinstance(content_raw, str):
            frag = lxml_html.fragment_fromstring(content_raw, create_parent="div")
            items, _ = _walk_content(frag, final_url)
    except Exception as exc:
        log.warning("extract failed url=%s err=%s", source_url, exc)

    if _items_chars(items) < MIN_TEXT_CHARS:
        # 通用兜底：article/main 语义容器 → JSON-LD articleBody
        try:
            doc = lxml_html.fromstring(_strip_noise(raw_html))
            candidates = doc.xpath('//article | //main | //*[@role="main"]')
            best_items = []
            for node in candidates:
                its, _ = _walk_content(node, final_url)
                if _items_chars(its) > _items_chars(best_items):
                    best_items = its
            if _items_chars(best_items) > _items_chars(items):
                items = best_items
            if _items_chars(items) < MIN_TEXT_CHARS:
                body = _jsonld_body(doc)
                if body:
                    parts = re.split(r"\n{2,}|\r\n\r\n", body)
                    if len(parts) <= 1:
                        parts = re.split(r"\n+", body)
                    jitems = [("p", _clean_text(part)) for part in parts if _clean_text(part)]
                    if _items_chars(jitems) > _items_chars(items):
                        items = jitems
        except Exception as exc:
            log.info("generic fallback failed url=%s err=%s", source_url, exc)

    return _build_article(
        items,
        _clean_text(getattr(meta, "title", "")) or _fallback_title(raw_html),
        _clean_text(getattr(meta, "author", "")),
        _clean_text(getattr(meta, "sitename", "")),
        _clean_text(getattr(meta, "description", "")),
        final_url,
    )

def _parse_url(url: str) -> dict:
    raw_html, error, final_url = _fetch_html(url)
    if error or raw_html is None:
        return {"ok": False, "error": error or "network", "url": url}
    if _looks_blocked(raw_html):
        return {"ok": False, "error": "blocked", "url": url}
    article = _extract_article(raw_html, url, final_url)
    if not article:
        return {"ok": False, "error": "blocked", "url": url}
    return {"ok": True, "article": article}


@app.after_request
def _add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Max-Age"] = "86400"
    return response


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True, "service": "readkeep-parse", "version": APP_VERSION})


@app.route("/api/parse", methods=["POST", "OPTIONS"])
def parse_endpoint():
    if request.method == "OPTIONS":
        return ("", 204)

    client_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown")
    client_ip = client_ip.split(",")[0].strip()
    if not _allow_request(client_ip):
        return jsonify(
            {"ok": False, "error": "blocked", "url": "", "message": "rate limited"}
        )

    payload = request.get_json(silent=True) or {}
    url = str(payload.get("url") or "").strip()
    if not url:
        return jsonify({"ok": False, "error": "unsupported", "url": ""})
    if len(url) > 2048:
        return jsonify({"ok": False, "error": "unsupported", "url": url})

    try:
        result = _parse_url(url)
    except Exception as exc:
        log.exception("parse crashed url=%s", url)
        return jsonify(
            {"ok": False, "error": "network", "url": url, "message": str(exc)[:160]}
        )
    log.info(
        "parse url=%s ok=%s error=%s",
        url,
        result.get("ok"),
        result.get("error", ""),
    )
    return jsonify(result)


@app.route("/api/image", methods=["GET", "OPTIONS"])
def image_endpoint():
    if request.method == "OPTIONS":
        return ("", 204)

    client_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown")
    client_ip = client_ip.split(",")[0].strip()
    if not _allow_request(client_ip, limit=IMAGE_RATE_LIMIT_PER_MINUTE, bucket="image"):
        return Response("", status=429)

    url = (request.args.get("url") or "").strip()
    if not url or len(url) > 2048:
        return Response("", status=400)
    if urlparse(url).scheme not in ("http", "https"):
        return Response("", status=400)

    cached = _cache_get_image(url)
    if cached:
        data, ctype = cached
    else:
        data, ctype, error = _fetch_image(url)
        if not data:
            if error == "blocked":
                return Response("", status=404)
            if error == "too_large":
                return Response("", status=413)
            return Response("", status=502)
        _cache_put_image(url, data, ctype)

    resp = Response(data, mimetype=ctype)
    resp.headers["Cache-Control"] = "public, max-age=604800, immutable"
    return resp


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "3000")))
