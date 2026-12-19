"""End-to-end automated verification for Bagong House Bilingual Guest Concierge (SAIG #32)."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

os.environ["QUIET_HTTP"] = "1"

import app
import benchmark_20qa


def _http_req(base_url: str, path: str, method: str = "GET", payload: dict | None = None) -> tuple[int, str]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        try:
            return err.code, err.read().decode("utf-8")
        finally:
            err.close()


class BagongConciergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls._tmpdir.name) / "test_bagong.db"
        cls.server = app.create_server("127.0.0.1", 0, cls.db_path, default_use_llm=False)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmpdir.cleanup()

    def test_01_homepage_and_zero_cdn(self) -> None:
        status, html = _http_req(self.base_url, "/")
        self.assertEqual(status, 200)
        self.assertIn("巴公房子住客助手", html)
        self.assertIn("Bagong House Concierge", html)
        self.assertIn("#8C2D23", html)
        self.assertIn("#F8F4EC", html)
        self.assertIn("#B08D57", html)
        self.assertIn("一键转前台", html)
        self.assertIn("Transfer to Front Desk", html)
        # Zero external CDN dependencies
        self.assertIsNone(re.search(r"<(?:script|link)[^>]+https?://", html, re.I))

        status_h, body_h = _http_req(self.base_url, "/api/health")
        self.assertEqual(status_h, 200)
        self.assertTrue(json.loads(body_h)["ok"])

        status_kb, body_kb = _http_req(self.base_url, "/api/kb")
        self.assertEqual(status_kb, 200)
        kb_json = json.loads(body_kb)
        self.assertGreaterEqual(len(kb_json["items"]), 12)
        self.assertEqual(len(kb_json["timeline"]), 4)

    def test_02_benchmark_20qa_passes(self) -> None:
        summary = benchmark_20qa.run_benchmark(use_llm=False, write_report=False)
        self.assertGreaterEqual(summary["passed"], 17, f"Expected >=17/20, got {summary['passed']}/20")
        self.assertEqual(summary["passed"], 20, f"Offline benchmark failures: {[r for r in summary['results'] if not r['passed']]}")

    def test_03_english_natural_and_accurate(self) -> None:
        status, raw = _http_req(
            self.base_url,
            "/api/chat",
            method="POST",
            payload={
                "message": "When is breakfast served and how far is Lihuangpi Road?",
                "lang": "en",
                "use_llm": False,
            },
        )
        self.assertEqual(status, 200)
        data = json.loads(raw)
        self.assertEqual(data["lang"], "en")
        self.assertTrue(benchmark_20qa._is_natural_english(data["reply"]))
        self.assertIn("07:00", data["reply"])
        self.assertIn("Lihuangpi", data["reply"])

    def test_04_historical_answers_include_explicit_citations(self) -> None:
        for lang, q, must in [
            ("zh", "巴公房子是1910年谁建的？有什么建筑特色？", "1910"),
            ("en", "Tell me about Bagong House's 1910 origin and heritage restoration.", "Panoff"),
        ]:
            status, raw = _http_req(
                self.base_url,
                "/api/chat",
                method="POST",
                payload={"message": q, "lang": lang, "use_llm": False},
            )
            self.assertEqual(status, 200)
            data = json.loads(raw)
            self.assertEqual(data["lang"], lang)
            self.assertGreaterEqual(len(data["citations"]), 1)
            self.assertIn(must, data["reply"])
            if lang == "zh":
                self.assertIn("史实出处", data["reply"])
            else:
                self.assertIn("Historical Sources", data["reply"])

    def test_05_front_desk_ticket_flow_and_queue(self) -> None:
        # Escalation detection in chat
        status, raw = _http_req(
            self.base_url,
            "/api/chat",
            method="POST",
            payload={"message": "房间空调不制冷，想转前台报修", "lang": "zh", "use_llm": False},
        )
        self.assertEqual(status, 200)
        chat_res = json.loads(raw)
        self.assertTrue(chat_res["suggest_front_desk"])
        self.assertEqual(chat_res["suggested_category"], "设施报修")

        # Create ticket via API
        status, raw = _http_req(
            self.base_url,
            "/api/tickets",
            method="POST",
            payload={
                "guest_name": "Ms. Lin",
                "room_no": "306",
                "contact_pref": "客房内线",
                "category": "设施报修",
                "note": "306房间空调不制冷，麻烦工程师傅来看一下。",
                "lang": "zh",
            },
        )
        self.assertEqual(status, 201)
        created = json.loads(raw)
        self.assertTrue(created["ok"])
        ticket_no = created["ticket"]["ticket_no"]
        self.assertRegex(ticket_no, r"^FD-[0-9A-F]{4}$")

        # Verify appears in queue
        status, raw = _http_req(self.base_url, "/api/tickets")
        self.assertEqual(status, 200)
        queue = json.loads(raw)
        self.assertTrue(any(t["ticket_no"] == ticket_no and t["status"] == "open" for t in queue["tickets"]))

        # Mark handled
        status, raw = _http_req(
            self.base_url,
            f"/api/tickets/{ticket_no}/status",
            method="POST",
            payload={"status": "done"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["ticket"]["status"], "done")

    def test_06_privacy_red_line_blocks_ids_and_never_stores_in_sqlite(self) -> None:
        secret_cn_id = "420102199005123456"
        secret_passport = "E87654321"

        # 1) Chat endpoint blocks both ZH ID and EN passport
        for msg, expected_lang, secret in [
            (f"帮我登记入住，身份证号 {secret_cn_id}", "zh", secret_cn_id),
            (f"Here is my passport number {secret_passport} for check-in", "en", secret_passport),
        ]:
            status, raw = _http_req(
                self.base_url,
                "/api/chat",
                method="POST",
                payload={"message": msg, "lang": expected_lang, "use_llm": False},
            )
            self.assertEqual(status, 200)
            data = json.loads(raw)
            self.assertTrue(data["privacy_blocked"])
            self.assertNotIn(secret, data["reply"])

        # 2) Ticket endpoint rejects ID/passport payloads with 400
        for bad_payload in [
            {"guest_name": "张三", "room_no": "201", "category": "入住协助", "note": f"身份证 {secret_cn_id}", "lang": "zh"},
            {"guest_name": f"John {secret_passport}", "room_no": "202", "category": "入住协助", "note": "Check-in help", "lang": "en"},
        ]:
            status, raw = _http_req(self.base_url, "/api/tickets", method="POST", payload=bad_payload)
            self.assertEqual(status, 400)
            res = json.loads(raw)
            self.assertFalse(res["ok"])
            self.assertTrue(res["privacy_blocked"])

        # 3) Inspect SQLite directly to prove ZERO ID/passport strings ever entered storage
        with sqlite3.connect(str(self.db_path)) as conn:
            rows = conn.execute("SELECT * FROM front_desk_tickets").fetchall()
        dumped = json.dumps(rows, ensure_ascii=False)
        self.assertNotIn(secret_cn_id, dumped)
        self.assertNotIn(secret_passport, dumped)


if __name__ == "__main__":
    unittest.main(verbosity=2)
