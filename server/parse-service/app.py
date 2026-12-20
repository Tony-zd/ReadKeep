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

import html as html_lib
import ipaddress
import logging
import os
import re
import socket
import threading
import time
from collections import defaultdict, deque
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests
import trafilatura
from flask import Flask, jsonify, request
from lxml import html as lxml_html

logging.basicConfig(
    level=os.environ.get("READKEEP_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("readkeep.parse")

APP_VERSION = "0.1.0"
MAX_BODY_BYTES = 8 * 1024
MAX_HTML_BYTES = 3 * 1024 * 1024
FETCH_TIMEOUT = (8, 20)
MAX_REDIRECTS = 5
MIN_TEXT_CHARS = 200
RATE_LIMIT_PER_MINUTE = int(os.environ.get("READKEEP_RATE_LIMIT", "30"))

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


def _allow_request(ip: str) -> bool:
    now = time.time()
    with _rate_lock:
        hits = _rate_hits[ip]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= RATE_LIMIT_PER_MINUTE:
            return False
        hits.append(now)
        # 防止大量不同 IP 撑爆字典
        if len(_rate_hits) > 5000:
            for key in list(_rate_hits.keys())[:1000]:
                if key != ip:
                    _rate_hits.pop(key, None)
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


def _looks_blocked(raw_html: str) -> bool:
    head = raw_html[:30000].lower()
    return any(marker in head for marker in BLOCK_MARKERS)


def _fallback_title(raw_html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.I | re.S)
    if not match:
        return ""
    return _clean_text(match.group(1))[:160]


def _extract_article(raw_html: str, source_url: str, final_url: str) -> Optional[dict]:
    meta = None
    try:
        meta = trafilatura.extract_metadata(raw_html)
    except Exception as exc:  # metadata 失败不影响正文提取
        log.info("metadata failed url=%s err=%s", source_url, exc)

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
    except Exception as exc:
        log.warning("extract failed url=%s err=%s", source_url, exc)
        return None

    if not content_raw or not isinstance(content_raw, str):
        return None

    blocks: List[str] = []
    imgs = 0
    try:
        frag = lxml_html.fragment_fromstring(content_raw, create_parent="div")
        imgs = len(frag.xpath(".//img | .//graphic"))
        for el in frag.xpath(".//p | .//h2 | .//h3 | .//h4 | .//li | .//blockquote"):
            text = _clean_text(el.text_content())
            if text and (not blocks or blocks[-1] != text):
                blocks.append(text)
    except Exception as exc:
        log.info("html parse failed url=%s err=%s", source_url, exc)

    if not blocks:
        plain = _clean_text(content_raw)
        blocks = [part.strip() for part in re.split(r"\n{2,}", plain) if part.strip()]

    # 去掉过短且重复的装饰性碎片
    blocks = [b for b in blocks if len(b) >= 2]
    if not blocks:
        return None

    body_text = "\n\n".join(blocks)
    compact = re.sub(r"\s+", "", body_text)
    if len(compact) < MIN_TEXT_CHARS:
        return None

    title = _clean_text(getattr(meta, "title", "")) or _fallback_title(raw_html)
    domain = urlparse(final_url).netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    title = title or domain
    author = _clean_text(getattr(meta, "author", ""))
    site = _clean_text(getattr(meta, "sitename", "")) or domain
    abs_text = _clean_text(getattr(meta, "description", "")) or blocks[0][:80]

    content_html = "".join(
        "<p>" + html_lib.escape(block, quote=False) + "</p>" for block in blocks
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
        "imgs": imgs,
        "content_html": content_html,
        "url": final_url,
    }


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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "3000")))
