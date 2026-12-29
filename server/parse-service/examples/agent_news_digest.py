#!/usr/bin/env python3
"""ReadKeep Agent 资讯投稿脚本 v2（可定时重复执行）。

定位：只投「中文正文」的高质量文章 —— 国内原创 + 海外媒体的中文版/中文翻译源。
流程：并发抓取多个 RSS/Atom/RDF 源 → 时间窗口/中文标题/关键词过滤 → URL 归一化去重
→ 国内外分组均衡选取（单源限流 + 源轮转）→ 批量 POST /api/inbox（≤10 条/批）→ 打印摘要。

只依赖 Python 标准库（Python 3.9+）。

用法：
  python agent_news_digest.py --limit 5 --per-feed 6 --since-hours 72 --tag 资讯
  python agent_news_digest.py --group overseas --limit 2 --dry-run
  python agent_news_digest.py --feed https://sspai.com/feed --limit 2 --dry-run
  python agent_news_digest.py --list-feeds

配置（优先级：命令行 > 环境变量 > 同目录 .agent.env）：
  READKEEP_URL    服务地址（必填，例如 https://readkeep.example.com）
  READKEEP_TOKEN  Bearer token
  READKEEP_PROXY  可选 HTTP 代理，如 http://127.0.0.1:5706；不填用系统/环境默认
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

DEFAULT_BASE = "https://readkeep.example.com"
BATCH_MAX = 10
STATE_FILE = Path.home() / ".readkeep_agent_state.json"
STATE_KEEP = 500
UA = "ReadKeep-Agent/2.0"
MAX_FEED_BYTES = 5 * 1024 * 1024

# 分组：domestic = 国内原创中文；overseas = 海外媒体的中文版/中文翻译（正文为中文）
GROUP_LABEL = {"domestic": "国内", "overseas": "海外中文", "custom": "自定义"}

# 默认订阅源：(名称, RSS/Atom/RDF 地址, 分组)。
# 全部于 2026-12-29 实测：RSS 可达、近期有更新，且文章页可被解析服务提取出中文正文。
# 任一源失败只警告跳过，不影响其他源。
DEFAULT_FEEDS = [
    # ---- 国内原创中文 ----
    ("少数派", "https://sspai.com/feed", "domestic"),
    ("InfoQ 中文", "https://www.infoq.cn/feed", "domestic"),
    ("Solidot", "https://www.solidot.org/index.rss", "domestic"),
    ("虎嗅", "https://www.huxiu.com/rss/0.xml", "domestic"),
    ("量子位", "https://www.qbitai.com/feed", "domestic"),
    ("爱范儿", "https://plink.anyfeeder.com/ifanr", "domestic"),
    ("阮一峰的网络日志", "https://www.ruanyifeng.com/blog/atom.xml", "domestic"),
    ("美团技术团队", "https://tech.meituan.com/feed/", "domestic"),
    # ---- 海外媒体的中文版（正文为中文；经 anyfeeder 镜像，国内网络可直连）----
    # 说明：MIT 科技评论中文为 SPA 页面，解析服务静态抓取会判 blocked，故未纳入默认源；
    # BBC / 法广 / DW 直连 RSS 在国内网络不可达，统一走 anyfeeder 可得的中文版路由。
    ("BBC 中文", "https://plink.anyfeeder.com/bbc/cn", "overseas"),
    ("纽约时报中文网", "https://plink.anyfeeder.com/nytimes/cn", "overseas"),
    ("联合早报", "https://plink.anyfeeder.com/zaobao/realtime/china", "overseas"),
]

CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
# 仅移除常见跟踪参数，保留其余查询串（如微信 __biz）
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "spm", "f", "from", "isappinstalled", "share_token", "share_source",
}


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
    """RSS pubDate / Atom ISO / RFC3339 时间 → aware datetime；解析失败返回 None。"""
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


def normalize_url(raw: str) -> str:
    """URL 归一化：去首尾空白、去 fragment、移除常见跟踪参数（用于去重与投稿）。"""
    url = (raw or "").strip()
    if not url:
        return ""
    try:
        parts = urllib.parse.urlsplit(url)
        query = urllib.parse.parse_qsl(parts.query, keep_blank_values=False)
        kept = [(k, v) for k, v in query if k.lower() not in TRACKING_PARAMS]
        new_query = urllib.parse.urlencode(kept)
        return urllib.parse.urlunsplit(
            (parts.scheme.lower(), parts.netloc.lower(), parts.path, new_query, "")
        )
    except Exception:
        return url


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(elem, names) -> str:
    for child in list(elem):
        if _local_name(child.tag) in names:
            value = (child.text or "").strip()
            if value:
                return value
    return ""


def _entry_link(elem) -> str:
    """兼容 RSS/RDF 的 <link>文本</link> 与 Atom 的 <link rel="alternate" href="..."/>。"""
    fallback = ""
    for child in list(elem):
        if _local_name(child.tag) != "link":
            continue
        href = (child.get("href") or "").strip()
        if href:
            rel = (child.get("rel") or "alternate").lower()
            if rel == "alternate":
                return href
            fallback = fallback or href
        text = (child.text or "").strip()
        if text:
            return text
    return fallback


def _parse_feed(xml_bytes: bytes) -> list:
    """解析 RSS 2.0 / Atom / RDF(RSS 1.0)，按本地标签名兼容命名空间差异。"""
    root = ET.fromstring(xml_bytes)
    items = []
    for elem in root.iter():
        if _local_name(elem.tag) not in ("item", "entry"):
            continue
        link = _entry_link(elem)
        if not link:
            continue
        title = _child_text(elem, ("title",))
        date_raw = _child_text(elem, ("pubDate", "published", "updated", "date"))
        items.append({"title": title, "url": link, "published": _parse_date(date_raw)})
    return items


def _fetch_feed(opener, feed_url: str, timeout: int = 15) -> list:
    """抓取并解析单个源，返回 [{title,url,published}]。"""
    req = urllib.request.Request(
        feed_url,
        headers={
            "User-Agent": UA,
            "Accept": "application/rss+xml, application/atom+xml, application/rdf+xml, application/xml, text/xml, */*",
        },
    )
    with opener.open(req, timeout=timeout) as resp:
        xml_bytes = resp.read(MAX_FEED_BYTES)
    return _parse_feed(xml_bytes)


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


def _post_json(opener, url: str, token: str, payload: dict, timeout: int = 180):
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


def select_balanced(items: list, limit: int, max_per_source: int) -> list:
    """均衡选取：国内外分组交替、组内按源轮转、单源最多 max_per_source 条。

    避免「按订阅顺序 slice」导致的高产源/排前源长期挤占名额。
    """
    buckets = {}
    for it in items:
        key = (it.get("group") or "custom", it.get("source") or "?")
        buckets.setdefault(key, []).append(it)
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    for queue in buckets.values():
        queue.sort(key=lambda it: it.get("published") or epoch, reverse=True)

    groups = {}
    for (group, source), queue in buckets.items():
        if queue:
            groups.setdefault(group, []).append((source, queue))
    if not groups:
        return []
    for group in groups:
        groups[group].sort(
            key=lambda sq: sq[1][0].get("published") or epoch, reverse=True
        )

    # 组间交替：以最新条目所在组为先，但国内/海外必定交替，保证两类都能入选
    group_order = sorted(
        groups.keys(),
        key=lambda g: groups[g][0][1][0].get("published") or epoch,
        reverse=True,
    )
    if "domestic" in group_order and "overseas" in group_order:
        rest = [g for g in group_order if g not in ("domestic", "overseas")]
        newest_dom = groups["domestic"][0][1][0].get("published") or epoch
        newest_ovs = groups["overseas"][0][1][0].get("published") or epoch
        first = ["domestic", "overseas"] if newest_dom >= newest_ovs else ["overseas", "domestic"]
        group_order = first + rest

    cursors = {g: 0 for g in groups}
    used = {}
    picked = []
    while len(picked) < limit:
        progressed = False
        for group in group_order:
            if len(picked) >= limit:
                break
            sources = groups[group]
            if not sources:
                continue
            tried = 0
            while tried < len(sources):
                idx = cursors[group] % len(sources)
                source, queue = sources[idx]
                key = (group, source)
                if not queue or used.get(key, 0) >= max_per_source:
                    cursors[group] += 1
                    tried += 1
                    continue
                picked.append(queue.pop(0))
                used[key] = used.get(key, 0) + 1
                cursors[group] = idx + 1
                progressed = True
                break
        if not progressed:
            break
    return picked


def _parse_feed_args(raw_feeds: list) -> list:
    """命令行 --feed：支持纯 URL，或 `名称|URL|分组`（分组 domestic/overseas/custom）。"""
    feeds = []
    for raw in raw_feeds:
        value = (raw or "").strip()
        if not value:
            continue
        if "|" in value:
            parts = [p.strip() for p in value.split("|")]
            name = parts[0] or parts[1]
            url = parts[1] if len(parts) > 1 else parts[0]
            group = parts[2] if len(parts) > 2 and parts[2] in GROUP_LABEL else "custom"
            feeds.append((name, url, group))
        else:
            feeds.append((value, value, "custom"))
    return feeds


def _fetch_feeds_concurrently(feeds: list, opener, timeout: int, workers: int):
    """并发抓取多个源；返回 [(feed, items, error)]，顺序与 feeds 一致。"""
    def one(feed):
        name, url, _group = feed
        try:
            return feed, _fetch_feed(opener, url, timeout), ""
        except Exception as exc:  # 单源失败不影响其他源
            return feed, None, "%s: %s" % (type(exc).__name__, str(exc)[:120])

    if not feeds:
        return []
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(feeds)))) as pool:
        return list(pool.map(one, feeds))


def main() -> int:
    _reconfigure_stdio()
    _load_env_file()

    parser = argparse.ArgumentParser(description="ReadKeep Agent 中文高质量文章定时投稿")
    parser.add_argument("urls", nargs="*", help="直接指定文章 URL（不再抓 feed）")
    parser.add_argument("--feed", action="append", default=[], help="自定义源，可重复：URL 或 名称|URL|分组")
    parser.add_argument("--list-feeds", action="store_true", help="打印内置源（分组/名称/地址）")
    parser.add_argument("--group", default="all", choices=["all", "domestic", "overseas"],
                        help="只选指定分组的源/候选（默认 all，均衡混合国内外）")
    parser.add_argument("--limit", type=int, default=5, help="本次最多投稿篇数（默认 5）")
    parser.add_argument("--per-feed", type=int, default=6, help="每个源最多取几条候选（默认 6）")
    parser.add_argument("--max-per-source", type=int, default=2, help="单次每个源最多入选几篇（默认 2）")
    parser.add_argument("--since-hours", type=int, default=72,
                        help="只取最近 N 小时内的条目（默认 72，0 表示不限制）")
    parser.add_argument("--keyword", action="append", default=[], help="标题关键词过滤，可重复（任一命中）")
    parser.add_argument("--exclude-keyword", action="append", default=[], help="标题排除词，可重复（任一命中即跳过）")
    parser.add_argument("--allow-non-chinese", action="store_true", help="允许标题不含中文的条目（默认只投中文标题）")
    parser.add_argument("--tag", action="append", default=[], help="投稿标签，可重复")
    parser.add_argument("--note", default="", help="投稿备注")
    parser.add_argument("--status", default="inbox", choices=["inbox", "later", "read"])
    parser.add_argument("--token", default=os.environ.get("READKEEP_TOKEN", ""), help="Bearer token")
    parser.add_argument("--base", default=os.environ.get("READKEEP_URL", DEFAULT_BASE), help="服务地址")
    parser.add_argument("--proxy", default=os.environ.get("READKEEP_PROXY", ""), help="HTTP 代理")
    parser.add_argument("--timeout", type=int, default=15, help="单源抓取超时秒数（默认 15）")
    parser.add_argument("--workers", type=int, default=6, help="并发抓取源数量（默认 6）")
    parser.add_argument("--state-file", default=str(STATE_FILE), help="本地去重状态文件")
    parser.add_argument("--dry-run", action="store_true", help="只筛选打印，不投稿")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    args = parser.parse_args()

    if args.list_feeds:
        for name, url, group in DEFAULT_FEEDS:
            print("%s\t%s\t%s" % (group, name, url))
        return 0

    state_file = Path(args.state_file).expanduser()
    opener = _opener(args.proxy.strip())

    # 1) 确定订阅源：自定义 --feed 优先，否则用内置源；--group 过滤候选组
    feeds = _parse_feed_args(args.feed) if args.feed else list(DEFAULT_FEEDS)
    if args.group != "all":
        feeds = [f for f in feeds if f[2] == args.group]

    # 2) 收集候选
    candidates = []
    feed_stats = []
    if args.urls:
        for url in args.urls:
            candidates.append({
                "url": normalize_url(url), "title": "", "source": "cli",
                "group": "custom", "published": None,
            })
    else:
        for feed, items, err in _fetch_feeds_concurrently(feeds, opener, args.timeout, args.workers):
            name, _url, group = feed
            if err:
                feed_stats.append((group, name, 0, err))
                print("[warn] 抓取失败 %s（%s）: %s" % (name, GROUP_LABEL.get(group, group), err), file=sys.stderr)
                continue
            items = [it for it in items if normalize_url(it.get("url", ""))]
            items.sort(key=lambda it: it["published"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
            take = items[:max(1, args.per_feed)]
            feed_stats.append((group, name, len(take), ""))
            for it in take:
                it["url"] = normalize_url(it["url"])
                it["source"] = name
                it["group"] = group
                candidates.append(it)

    # 3) 时间窗口 / 中文标题 / 关键词过滤
    cutoff = None
    if args.since_hours > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=args.since_hours)
    keywords = [k.strip().lower() for k in args.keyword if k.strip()]
    excludes = [k.strip().lower() for k in args.exclude_keyword if k.strip()]
    filtered = []
    seen = set()
    skipped_old = skipped_lang = skipped_kw = 0
    for it in candidates:
        url = it["url"]
        if not url or url in seen:
            continue
        seen.add(url)
        title = it.get("title") or ""
        pub = it.get("published")
        if cutoff and pub and pub < cutoff:
            skipped_old += 1
            continue
        if title and not args.allow_non_chinese and not CJK_RE.search(title):
            skipped_lang += 1
            continue
        if keywords and not any(k in title.lower() for k in keywords):
            skipped_kw += 1
            continue
        if excludes and any(k in title.lower() for k in excludes):
            skipped_kw += 1
            continue
        filtered.append(it)

    # 4) 本地状态去重（按归一化 URL 比较，兼容旧状态里的原始 URL）
    state = _load_state(state_file)
    pushed = state.get("pushed") if isinstance(state.get("pushed"), dict) else {}
    pushed_norm = {normalize_url(k) for k in pushed.keys()}
    fresh = [it for it in filtered if it["url"] not in pushed_norm]

    # 5) 均衡选取：国内外交替 + 源轮转 + 单源上限
    selected = select_balanced(fresh, max(1, args.limit), max(1, args.max_per_source))

    if args.json:
        print(json.dumps({
            "candidates": len(candidates), "filtered": len(filtered),
            "selected": selected,
            "feed_stats": [
                {"group": g, "name": n, "items": c, "error": e} for g, n, c, e in feed_stats
            ],
        }, ensure_ascii=False, indent=2, default=str))
    else:
        ok_feeds = sum(1 for _g, _n, c, e in feed_stats if not e)
        print("源 %d/%d 可用；候选 %d 条，过滤后 %d 条（过期 %d / 非中文 %d / 关键词 %d），去重后待选 %d 条，选取 %d 条" % (
            ok_feeds, len(feed_stats), len(candidates), len(filtered),
            skipped_old, skipped_lang, skipped_kw, len(fresh), len(selected),
        ))
        for it in selected:
            pub = it["published"].astimezone().strftime("%m-%d %H:%M") if it.get("published") else "未知时间"
            print("  - [%s/%s] %s | %s" % (
                GROUP_LABEL.get(it.get("group"), it.get("group")),
                it.get("source", "?"), it.get("title") or it["url"], pub,
            ))

    if args.dry_run or not selected:
        if not args.dry_run and not selected:
            print("没有新文章需要投稿。")
        return 0

    # 6) 投稿
    tags = list(args.tag)
    if "agent" not in tags:
        tags.append("agent")
    note = args.note or ("agent 定时投稿：%s" % datetime.now().strftime("%Y-%m-%d %H:%M"))
    results = _submit(opener, args.base, args.token, [it["url"] for it in selected], tags, note, args.status)

    added = dup = failed = 0
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    by_url = {it["url"]: it for it in selected}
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
            meta = by_url.get(url, {})
            print("  %-9s id=%-6s [%s] %s%s" % (
                status, item_id, meta.get("source", "?"), url,
                (" error=" + error) if error else "",
            ))
    state["pushed"] = pushed
    state["last_run"] = now_iso
    _save_state(state_file, state)

    summary = {"selected": len(selected), "parsed": added, "duplicate": dup, "failed": failed, "last_run": now_iso}
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print("完成：入队 %d，重复 %d，失败 %d（%s）" % (added, dup, failed, args.base))
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
