#!/usr/bin/env python3
"""ReadKeep Agent 资讯投稿脚本（可定时重复执行）。

流程：抓取多个 RSS/Atom 源 → 按时间窗口/关键词筛选 → 本地状态去重
→ 批量 POST /api/inbox（≤10 条/批）→ 打印摘要。

只依赖标准库。

用法：
  python agent_news_digest.py --limit 3 --tag 资讯 --since-hours 48
  python agent_news_digest.py --feed https://sspai.com/feed --limit 2 --dry-run
  python agent_news_digest.py --list-feeds

配置（优先级：命令行 > 环境变量 > 同目录 .agent.env）：
  READKEEP_URL    服务地址，默认 http://161.33.136.63:3000
  READKEEP_TOKEN  Bearer token
  READKEEP_PROXY  可选 HTTP 代理，如 http://127.0.0.1:5706；不填用系统/环境默认
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

DEFAULT_BASE = "http://161.33.136.63:3000"
BATCH_MAX = 10
STATE_FILE = Path.home() / ".readkeep_agent_state.json"
STATE_KEEP = 500
UA = "ReadKeep-Agent/1.0"

# 默认订阅源：科技 / 生活 / 技术社区。任一源失败不影响其他源。
DEFAULT_FEEDS = [
    ("少数派", "https://sspai.com/feed"),
    ("InfoQ 中文", "https://www.infoq.cn/feed"),
    ("Solidot", "https://www.solidot.org/index.rss"),
    ("36氪", "https://36kr.com/feed"),
    ("虎嗅", "https://www.huxiu.com/rss/0.xml"),
]

ATOM = "{http://www.w3.org/2005/Atom}"
DC_DATE = "{http://purl.org/dc/elements/1.1/}date"


def _reconfigure_stdio() -> None:
    """Windows 控制台默认 GBK，统一 UTF-8 避免中文输出异常。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _load_env_file() -> None:
    """读取脚本同目录 .agent.env（KEY=VALUE），不覆盖已有环境变量。"""
    env_path = Path(__file__).with_name(".agent.env")
    if not env_path.is_file():
        return
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except Exception as exc:  # 配置文件损坏不应阻断运行
        print("[warn] 读取 .agent.env 失败: %s" % exc, file=sys.stderr)


def _opener(proxy: str) -> urllib.request.OpenerDirector:
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
    return urllib.request.build_opener()


def _parse_date(raw: str):
    """RSS pubDate / Atom ISO 时间 → aware datetime；解析失败返回 None。"""
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _fetch_feed(opener, feed_url: str, timeout: int = 20) -> list:
    """抓取并解析 RSS 2.0 / Atom，返回 [{title,url,published}]。"""
    req = urllib.request.Request(feed_url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"})
    with opener.open(req, timeout=timeout) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        if not link:
            continue
        items.append({
            "title": (item.findtext("title") or "").strip(),
            "url": link,
            "published": _parse_date(item.findtext("pubDate") or item.findtext(DC_DATE) or ""),
        })
    for entry in root.iter(ATOM + "entry"):
        link = ""
        for node in entry.findall(ATOM + "link"):
            rel = node.get("rel") or "alternate"
            if rel == "alternate" and node.get("href"):
                link = node.get("href", "").strip()
                break
        if not link:
            continue
        items.append({
            "title": (entry.findtext(ATOM + "title") or "").strip(),
            "url": link,
            "published": _parse_date(entry.findtext(ATOM + "published") or entry.findtext(ATOM + "updated") or ""),
        })
    return items


def _load_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as exc:
        print("[warn] 状态文件损坏，忽略: %s" % exc, file=sys.stderr)
        return {}


def _save_state(path: Path, state: dict) -> None:
    pushed = state.get("pushed")
    if not isinstance(pushed, dict):
        pushed = {}
    # 只保留最近 STATE_KEEP 条，避免文件无限增长
    if len(pushed) > STATE_KEEP:
        ordered = sorted(pushed.items(), key=lambda kv: kv[1], reverse=True)[:STATE_KEEP]
        pushed = dict(ordered)
    state["pushed"] = pushed
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _post_json(opener, url: str, token: str, payload: dict, timeout: int = 120):
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"ok": False, "error": "http_%d" % exc.code, "message": body[:200]}
        return exc.code, parsed


def _submit(opener, base: str, token: str, urls: list, tags: list, note: str, status: str):
    """按 <=10 条/批投稿，返回 [(url, status, id, error)]。"""
    endpoint = base.rstrip("/") + "/api/inbox"
    results = []
    for i in range(0, len(urls), BATCH_MAX):
        chunk = urls[i:i + BATCH_MAX]
        payload = {"urls": chunk, "tags": tags, "note": note, "status": status}
        code, data = _post_json(opener, endpoint, token, payload)
        if code != 200 or not data.get("ok"):
            err = data.get("error") or ("http_%d" % code)
            for url in chunk:
                results.append((url, "failed", None, err))
            continue
        by_url = {r.get("url"): r for r in data.get("results", [])}
        for url in chunk:
            row = by_url.get(url)
            if not row:
                results.append((url, "failed", None, "no_result"))
            else:
                results.append((url, row.get("status") or "failed", row.get("id"), row.get("error") or ""))
    return results


def main() -> int:
    _reconfigure_stdio()
    _load_env_file()

    parser = argparse.ArgumentParser(description="ReadKeep Agent 资讯投稿")
    parser.add_argument("urls", nargs="*", help="直接指定文章 URL（不再抓 feed）")
    parser.add_argument("--feed", action="append", default=[], help="RSS/Atom 源，可重复；不传用内置默认源")
    parser.add_argument("--list-feeds", action="store_true", help="只打印内置源")
    parser.add_argument("--limit", type=int, default=3, help="本次最多投稿篇数（默认 3）")
    parser.add_argument("--per-feed", type=int, default=5, help="每个源最多取几条候选（默认 5）")
    parser.add_argument("--since-hours", type=int, default=48, help="只取最近 N 小时内的条目（默认 48，0 表示不限制）")
    parser.add_argument("--keyword", action="append", default=[], help="标题关键词过滤，可重复（任一命中）")
    parser.add_argument("--tag", action="append", default=[], help="投稿标签，可重复")
    parser.add_argument("--note", default="", help="投稿备注")
    parser.add_argument("--status", default="inbox", choices=["inbox", "later", "read"])
    parser.add_argument("--token", default=os.environ.get("READKEEP_TOKEN", ""), help="Bearer token")
    parser.add_argument("--base", default=os.environ.get("READKEEP_URL", DEFAULT_BASE), help="服务地址")
    parser.add_argument("--proxy", default=os.environ.get("READKEEP_PROXY", ""), help="HTTP 代理")
    parser.add_argument("--state-file", default=str(STATE_FILE), help="本地去重状态文件")
    parser.add_argument("--dry-run", action="store_true", help="只筛选打印，不投稿")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    args = parser.parse_args()

    if args.list_feeds:
        for name, url in DEFAULT_FEEDS:
            print("%s\t%s" % (name, url))
        return 0

    state_file = Path(args.state_file).expanduser()
    opener = _opener(args.proxy.strip())

    # 1) 收集候选
    candidates = []
    feeds = [(u, u) for u in args.feed] if args.feed else DEFAULT_FEEDS
    if args.urls:
        for url in args.urls:
            candidates.append({"url": url, "title": "", "source": "cli", "published": None})
    else:
        for name, feed_url in feeds:
            try:
                items = _fetch_feed(opener, feed_url)
            except Exception as exc:
                print("[warn] 抓取失败 %s: %s" % (name, exc), file=sys.stderr)
                continue
            items = [it for it in items if it.get("url")]
            items.sort(key=lambda it: it["published"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
            for it in items[:max(1, args.per_feed)]:
                it["source"] = name
                candidates.append(it)

    # 2) 时间窗口 + 关键词过滤
    cutoff = None
    if args.since_hours > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=args.since_hours)
    keywords = [k.strip().lower() for k in args.keyword if k.strip()]
    filtered = []
    seen = set()
    for it in candidates:
        url = it["url"].strip()
        if not url or url in seen:
            continue
        seen.add(url)
        pub = it.get("published")
        if cutoff and pub and pub < cutoff:
            continue
        if keywords:
            title = (it.get("title") or "").lower()
            if not any(k in title for k in keywords):
                continue
        filtered.append(it)

    # 3) 本地状态去重（已投稿过的 URL 跳过）
    state = _load_state(state_file)
    pushed = state.get("pushed") if isinstance(state.get("pushed"), dict) else {}
    fresh = [it for it in filtered if it["url"] not in pushed]
    fresh = fresh[:max(1, args.limit)]

    if args.json:
        print(json.dumps({"candidates": len(candidates), "filtered": len(filtered), "selected": fresh}, ensure_ascii=False, indent=2, default=str))
    else:
        print("候选 %d 条，过滤后 %d 条，去重后选取 %d 条（上限 %d）" % (len(candidates), len(filtered), len(fresh), args.limit))
        for it in fresh:
            pub = it["published"].astimezone().strftime("%m-%d %H:%M") if it.get("published") else "未知时间"
            print("  - [%s] %s | %s" % (it.get("source", "?"), it.get("title") or it["url"], pub))

    if args.dry_run or not fresh:
        if not args.dry_run and not fresh:
            print("没有新文章需要投稿。")
        return 0

    # 4) 投稿
    tags = list(args.tag)
    if "agent" not in tags:
        tags.append("agent")
    note = args.note or ("agent 定时投稿：%s" % datetime.now().strftime("%Y-%m-%d %H:%M"))
    results = _submit(opener, args.base, args.token, [it["url"] for it in fresh], tags, note, args.status)

    added = dup = failed = 0
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for url, status, item_id, error in results:
        if status == "parsed":
            added += 1
            pushed[url] = now_iso
        elif status == "duplicate":
            dup += 1
            pushed[url] = pushed.get(url) or now_iso
        else:
            failed += 1
        if not args.json:
            print("  %-9s id=%-6s %s%s" % (status, item_id, url, (" error=" + error) if error else ""))
    state["pushed"] = pushed
    state["last_run"] = now_iso
    _save_state(state_file, state)

    summary = {"selected": len(fresh), "parsed": added, "duplicate": dup, "failed": failed, "last_run": now_iso}
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print("完成：入队 %d，重复 %d，失败 %d（%s）" % (added, dup, failed, args.base))
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
