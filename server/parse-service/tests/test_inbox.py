#!/usr/bin/env python3
"""待收队列接口自测（标准库 unittest + Flask test_client，不访问外网）。

运行：python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

_TMP_DIR = tempfile.mkdtemp(prefix="rk-inbox-test-")
os.environ["READKEEP_INBOX_DB"] = os.path.join(_TMP_DIR, "inbox.db")
os.environ["READKEEP_API_TOKEN"] = "test-token"

import app as svc  # noqa: E402

AUTH = {"Authorization": "Bearer test-token"}
SAMPLE_ARTICLE = {
    "title": "示例文章",
    "author": "作者",
    "site": "站点",
    "domain": "example.com",
    "abs": "摘要",
    "words": 100,
    "mins": 1,
    "imgs": 0,
    "content_html": "<p>正文</p>",
    "url": "https://example.com/a",
}


def fake_parse_ok(url):
    return {"ok": True, "article": dict(SAMPLE_ARTICLE, url=url)}


def fake_parse_fail(url):
    return {"ok": False, "error": "blocked", "url": url}


def fake_parse_mixed(url):
    if "good" in url:
        return {"ok": True, "article": dict(SAMPLE_ARTICLE, url=url)}
    return {"ok": False, "error": "blocked", "url": url}


class InboxApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        svc.API_TOKENS = ["test-token"]
        svc.INBOX_RATE_LIMIT_PER_MINUTE = 1000
        cls.client = svc.app.test_client()

    def setUp(self):
        svc._rate_hits.clear()
        conn = svc._inbox_db()
        conn.execute("DELETE FROM inbox")
        conn.commit()
        conn.close()

    def _post(self, path, payload, headers=None, json_body=True):
        h = AUTH if headers is None else headers
        if json_body:
            return self.client.post(path, json=payload, headers=h)
        return self.client.post(path, data=payload, headers=h)

    # ---------- 鉴权 ----------
    def test_auth_required(self):
        r = self.client.post("/api/inbox", json={"url": "https://example.com/a"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.get_json()["error"], "unauthorized")
        r = self.client.post(
            "/api/inbox", json={"url": "https://example.com/a"},
            headers={"Authorization": "Bearer wrong"},
        )
        self.assertEqual(r.status_code, 401)
        r = self.client.get("/api/inbox")
        self.assertEqual(r.status_code, 401)
        r = self.client.post("/api/inbox/ack", json={"ids": [1]})
        self.assertEqual(r.status_code, 401)
        r = self.client.post("/api/parse", json={"url": "https://example.com/a"})
        self.assertEqual(r.status_code, 401)
        # OPTIONS 预检不鉴权
        r = self.client.options("/api/inbox")
        self.assertEqual(r.status_code, 204)
        # /api/image 保持公开（不校验 token）
        r = self.client.get("/api/image?url=")
        self.assertEqual(r.status_code, 400)

    def test_cors_allows_authorization(self):
        r = self.client.options("/api/inbox")
        self.assertIn("Authorization", r.headers.get("Access-Control-Allow-Headers", ""))

    def test_multiple_tokens_rotation(self):
        """逗号分隔多 token：新旧 token 并存，便于零中断轮换。"""
        saved = list(svc.API_TOKENS)
        try:
            svc.API_TOKENS = ["old-token", "new-token"]
            for tok in ("old-token", "new-token"):
                r = self.client.get("/api/inbox", headers={"Authorization": "Bearer " + tok})
                self.assertEqual(r.status_code, 200, tok)
            r = self.client.get("/api/inbox", headers={"Authorization": "Bearer other"})
            self.assertEqual(r.status_code, 401)
        finally:
            svc.API_TOKENS = saved

    # ---------- 投稿 / 解析 ----------
    @mock.patch.object(svc, "_parse_url", side_effect=fake_parse_ok)
    def test_submit_parsed_and_list(self, _m):
        r = self._post("/api/inbox", {
            "url": "https://example.com/a", "tags": ["AI", "agent"],
            "note": "为什么选它", "status": "later",
        })
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["status"], "parsed")
        self.assertEqual(data["article"]["title"], "示例文章")
        item_id = data["id"]

        r = self.client.get("/api/inbox", headers=AUTH)
        self.assertEqual(r.status_code, 200)
        items = r.get_json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], item_id)
        self.assertEqual(items[0]["tags"], ["AI", "agent"])
        self.assertEqual(items[0]["note"], "为什么选它")
        self.assertEqual(items[0]["article_status"], "later")
        self.assertEqual(items[0]["article"]["content_html"], "<p>正文</p>")

        r = self.client.get("/api/inbox/%d" % item_id, headers=AUTH)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["item"]["url"], "https://example.com/a")

        r = self.client.get("/api/inbox/999999", headers=AUTH)
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"], "not_found")

    @mock.patch.object(svc, "_parse_url", side_effect=fake_parse_ok)
    def test_duplicate_returns_existing_id(self, m_parse):
        r1 = self._post("/api/inbox", {"url": "https://example.com/a"})
        r2 = self._post("/api/inbox", {"url": "https://example.com/a"})
        self.assertEqual(r2.status_code, 200)
        d2 = r2.get_json()
        self.assertTrue(d2["ok"])
        self.assertEqual(d2["status"], "duplicate")
        self.assertEqual(d2["id"], r1.get_json()["id"])
        self.assertEqual(m_parse.call_count, 1)

    @mock.patch.object(svc, "_parse_url", side_effect=fake_parse_fail)
    def test_parse_failed_recorded_not_listed(self, _m):
        r = self._post("/api/inbox", {"url": "https://example.com/bad"})
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertFalse(data["ok"])
        self.assertEqual(data["status"], "failed")
        self.assertEqual(data["error"], "blocked")
        self.assertIsNotNone(data["id"])
        items = self.client.get("/api/inbox", headers=AUTH).get_json()["items"]
        self.assertEqual(items, [])
        item = self.client.get("/api/inbox/%d" % data["id"], headers=AUTH).get_json()["item"]
        self.assertEqual(item["status"], "failed")
        self.assertEqual(item["error"], "blocked")

    @mock.patch.object(svc, "_parse_url", side_effect=fake_parse_mixed)
    def test_batch_partial_failure(self, _m):
        r = self._post("/api/inbox", {"urls": [
            "https://example.com/good1", "https://example.com/bad2", "ftp://invalid",
        ]})
        self.assertEqual(r.status_code, 200)
        results = r.get_json()["results"]
        self.assertEqual(len(results), 3)
        self.assertEqual(results[0]["status"], "parsed")
        self.assertTrue(results[0]["ok"])
        self.assertEqual(results[1]["status"], "failed")
        self.assertFalse(results[1]["ok"])
        self.assertEqual(results[2]["status"], "failed")
        self.assertEqual(results[2]["error"], "invalid_request")
        items = self.client.get("/api/inbox", headers=AUTH).get_json()["items"]
        self.assertEqual(len(items), 1)

    def test_batch_too_large_rejected(self):
        r = self._post("/api/inbox", {"urls": ["https://example.com/%d" % i for i in range(11)]})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"], "invalid_request")

    def test_invalid_requests(self):
        r = self._post("/api/inbox", {})
        self.assertEqual(r.status_code, 400)
        r = self._post("/api/inbox", {"url": "not-a-url"})
        self.assertEqual(r.status_code, 400)
        r = self._post("/api/inbox", {"url": "https://example.com/a", "status": "archived"})
        self.assertEqual(r.status_code, 400)
        r = self._post("/api/inbox", {"url": "https://example.com/a", "tags": "AI"})
        self.assertEqual(r.status_code, 400)
        r = self._post("/api/inbox", "not-json", json_body=False)
        self.assertEqual(r.status_code, 400)

    # ---------- ACK / 清理 ----------
    @mock.patch.object(svc, "_parse_url", side_effect=fake_parse_ok)
    def test_ack_idempotent(self, _m):
        item_id = self._post("/api/inbox", {"url": "https://example.com/a"}).get_json()["id"]
        r = self._post("/api/inbox/ack", {"ids": [item_id, 999999]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["acked"], 1)
        self.assertEqual(self.client.get("/api/inbox", headers=AUTH).get_json()["items"], [])
        r = self._post("/api/inbox/ack", {"ids": [item_id]})
        self.assertEqual(r.get_json()["acked"], 0)
        item = self.client.get("/api/inbox/%d" % item_id, headers=AUTH).get_json()["item"]
        self.assertEqual(item["status"], "delivered")

        r = self._post("/api/inbox/ack", {"ids": "bad"})
        self.assertEqual(r.status_code, 400)
        r = self._post("/api/inbox/ack", {"ids": ["x"]})
        self.assertEqual(r.status_code, 400)

    @mock.patch.object(svc, "_parse_url", side_effect=fake_parse_ok)
    def test_cleanup_delivered_older_than_30_days(self, _m):
        old_id = self._post("/api/inbox", {"url": "https://example.com/old"}).get_json()["id"]
        conn = svc._inbox_db()
        conn.execute(
            "UPDATE inbox SET status='delivered', delivered_at=? WHERE id=?",
            (svc._utc_iso(-31), old_id),
        )
        conn.commit()
        conn.close()
        # 新写入顺带触发清理
        self._post("/api/inbox", {"url": "https://example.com/new"})
        conn = svc._inbox_db()
        row = conn.execute("SELECT id FROM inbox WHERE id=?", (old_id,)).fetchone()
        conn.close()
        self.assertIsNone(row)

    # ---------- 限流 ----------
    @mock.patch.object(svc, "_parse_url", side_effect=fake_parse_ok)
    def test_inbox_rate_limit(self, _m):
        svc.INBOX_RATE_LIMIT_PER_MINUTE = 2
        svc._rate_hits.clear()
        try:
            r1 = self._post("/api/inbox", {"url": "https://example.com/1"})
            r2 = self._post("/api/inbox", {"url": "https://example.com/2"})
            r3 = self._post("/api/inbox", {"url": "https://example.com/3"})
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r3.status_code, 429)
            self.assertEqual(r3.get_json()["error"], "rate_limited")
        finally:
            svc.INBOX_RATE_LIMIT_PER_MINUTE = 1000
            svc._rate_hits.clear()


class ImageOptimizeTest(unittest.TestCase):
    """图片压缩转码：原图体积大幅下降，且保持可解码。"""

    def _noisy_image(self, fmt: str, size=(720, 405), frames: int = 1) -> bytes:
        from PIL import Image
        import io as _io
        import random

        rnd = random.Random(7)
        # 纯随机噪声快速生成大体积测试图，避免逐像素循环拖慢测试
        imgs = [
            Image.frombytes("RGB", size, rnd.randbytes(size[0] * size[1] * 3))
            for _ in range(frames)
        ]
        buf = _io.BytesIO()
        if frames > 1:
            imgs[0].save(
                buf, fmt, save_all=True, append_images=imgs[1:],
                duration=[100] * frames, loop=0,
            )
        else:
            imgs[0].save(buf, fmt)
        return buf.getvalue()

    def test_static_png_to_webp_smaller(self):
        from PIL import Image
        import io as _io

        raw = self._noisy_image("PNG")
        self.assertGreater(len(raw), 32 * 1024)
        out, ctype = svc._optimize_image(raw, "image/png")
        self.assertEqual(ctype, "image/webp")
        self.assertLess(len(out), len(raw))
        with Image.open(_io.BytesIO(out)) as im:
            self.assertLessEqual(im.size[0], svc.IMAGE_MAX_WIDTH)
            self.assertEqual(im.format, "WEBP")

    def test_animated_gif_to_webp_smaller(self):
        from PIL import Image
        import io as _io

        raw = self._noisy_image("GIF", size=(320, 180), frames=4)
        self.assertGreater(len(raw), 32 * 1024)
        out, ctype = svc._optimize_image(raw, "image/gif")
        self.assertEqual(ctype, "image/webp")
        self.assertLess(len(out), len(raw))
        with Image.open(_io.BytesIO(out)) as im:
            self.assertLessEqual(im.size[0], svc.GIF_MAX_WIDTH)
            self.assertGreater(getattr(im, "n_frames", 1), 1)

    def test_tiny_image_untouched(self):
        from PIL import Image
        import io as _io

        buf = _io.BytesIO()
        Image.new("RGB", (8, 8), (1, 2, 3)).save(buf, "PNG")
        raw = buf.getvalue()
        out, ctype = svc._optimize_image(raw, "image/png")
        self.assertEqual(out, raw)
        self.assertEqual(ctype, "image/png")

    def test_broken_bytes_fallback(self):
        raw = b"not an image" * 5000
        out, ctype = svc._optimize_image(raw, "image/png")
        self.assertEqual(out, raw)
        self.assertEqual(ctype, "image/png")

    def test_fetch_image_retries_network_error_once(self):
        calls = []
        def fake(url):
            calls.append(url)
            if len(calls) == 1:
                return None, "", "network"
            return b"\x89PNG\r\n\x1a\n" + b"0" * 16, "image/png", ""
        with mock.patch.object(svc, "_fetch_image_once", side_effect=fake):
            data, ctype, error = svc._fetch_image("https://example.com/a.png")
        self.assertEqual(len(calls), 2)
        self.assertEqual(error, "")
        self.assertEqual(ctype, "image/png")
        self.assertTrue(data.startswith(b"\x89PNG"))

    def test_fetch_image_no_retry_on_blocked(self):
        with mock.patch.object(svc, "_fetch_image_once", return_value=(None, "", "blocked")) as m:
            data, _ctype, error = svc._fetch_image("https://example.com/b.png")
        self.assertIsNone(data)
        self.assertEqual(error, "blocked")
        self.assertEqual(m.call_count, 1)

    def test_cache_key_versioned(self):
        d1 = svc._image_cache_digest("https://example.com/a.png")
        saved = svc.IMAGE_TRANSCODE_VERSION
        try:
            svc.IMAGE_TRANSCODE_VERSION = saved + "-next"
            d2 = svc._image_cache_digest("https://example.com/a.png")
        finally:
            svc.IMAGE_TRANSCODE_VERSION = saved
        self.assertNotEqual(d1, d2)


if __name__ == "__main__":
    unittest.main()
