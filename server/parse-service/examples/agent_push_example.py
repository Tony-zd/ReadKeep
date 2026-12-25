#!/usr/bin/env python3
"""示例：大模型 agent 发现资讯后，把文章批量投稿到 ReadKeep。

只依赖标准库；演示「RSS 最新条目 → POST /api/inbox」，不包含定时任务。

用法：
  READKEEP_TOKEN=xxx python agent_push_example.py --feed https://example.com/feed.xml --limit 3 --tag AI
  READKEEP_TOKEN=xxx python agent_push_example.py https://example.com/a https://example.com/b

环境变量：
  READKEEP_URL    服务地址，默认 https://161.33.136.63.sslip.io
  READKEEP_TOKEN  Bearer token（服务端未配置 READKEEP_API_TOKEN 时可留空）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DEFAULT_BASE = "https://161.33.136.63.sslip.io"
BATCH_MAX = 10


def _request(method: str, url: str, token: str, payload=None, timeout: int = 90):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"ok": False, "error": "http_%d" % exc.code, "message": body[:200]}
        return exc.code, parsed


def fetch_feed_links(feed_url: str, limit: int) -> list:
    """从 RSS 2.0 / Atom feed 中取最新 limit 条文章链接。"""
    req = urllib.request.Request(feed_url, headers={"User-Agent": "ReadKeep-Agent-Example/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    links = []
    # RSS 2.0: channel/item/link
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        if link:
            links.append(link)
        if len(links) >= limit:
            return links
    # Atom: entry/link[@href]（优先 rel=alternate 或没有 rel）
    ns = "{http://www.w3.org/2005/Atom}"
    for entry in root.iter(ns + "entry"):
        href = ""
        for link in entry.findall(ns + "link"):
            rel = link.get("rel") or "alternate"
            if rel == "alternate" and link.get("href"):
                href = link.get("href", "").strip()
                break
        if href:
            links.append(href)
        if len(links) >= limit:
            break
    return links


def push(urls: list, token: str, base: str, tags: list, note: str, status: str):
    """按 <=10 条/批调用 POST /api/inbox，打印每条结果。"""
    added = duplicates = failed = 0
    endpoint = base.rstrip("/") + "/api/inbox"
    for i in range(0, len(urls), BATCH_MAX):
        chunk = urls[i:i + BATCH_MAX]
        payload = {"urls": chunk, "tags": tags, "note": note, "status": status}
        code, data = _request("POST", endpoint, token, payload)
        if code != 200 or not data.get("ok"):
            print("[batch error] HTTP %s: %s" % (code, data), file=sys.stderr)
            failed += len(chunk)
            continue
        for res in data.get("results", []):
            state = res.get("status")
            if state == "parsed":
                added += 1
            elif state == "duplicate":
                duplicates += 1
            else:
                failed += 1
            print("%-9s id=%-5s %s %s" % (
                state, res.get("id"), res.get("url"),
                ("error=" + res["error"]) if res.get("error") else "",
            ))
    return added, duplicates, failed


def main() -> int:
    parser = argparse.ArgumentParser(description="ReadKeep agent 投稿示例")
    parser.add_argument("urls", nargs="*", help="直接指定要投稿的文章 URL")
    parser.add_argument("--feed", default=os.environ.get("FEED_URL", ""), help="RSS/Atom 订阅源")
    parser.add_argument("--limit", type=int, default=5, help="从 feed 取最新几条（默认 5）")
    parser.add_argument("--tag", action="append", default=[], help="附加标签，可重复传")
    parser.add_argument("--note", default="", help="附加备注（agent 选它的原因）")
    parser.add_argument("--status", default="inbox", choices=["inbox", "later", "read"])
    args = parser.parse_args()

    base = os.environ.get("READKEEP_URL", DEFAULT_BASE)
    token = os.environ.get("READKEEP_TOKEN", "").strip()

    urls = list(args.urls)
    if args.feed:
        try:
            urls += fetch_feed_links(args.feed, max(1, args.limit))
        except Exception as exc:
            print("feed fetch failed: %s" % exc, file=sys.stderr)
            return 1
    if not urls:
        parser.error("请提供文章 URL 或 --feed")
    urls = [u for u in dict.fromkeys(urls) if u]  # 去重保持顺序
    print("准备投稿 %d 篇 → %s" % (len(urls), base))
    added, duplicates, failed = push(urls, token, base, args.tag, args.note, args.status)
    print("完成：解析入队 %d，重复 %d，失败 %d" % (added, duplicates, failed))
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
