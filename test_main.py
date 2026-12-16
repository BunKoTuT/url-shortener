import os
import tempfile
import unittest
from fastapi.testclient import TestClient

import database
import main


class TestURLShortener(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.old_db = database.DB_PATH
        database.DB_PATH = os.path.join(self.tmpdir.name, "test.db")
        database.init_db()
        main.request_logs.clear()
        self.client = TestClient(main.app)

    def tearDown(self):
        database.DB_PATH = self.old_db
        self.tmpdir.cleanup()

    def test_homepage(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("URL Shortener", res.text)

    def test_shorten_redirect_and_stats(self):
        res = self.client.post("/shorten", json={"url": "https://example.com/hello"})
        self.assertEqual(res.status_code, 200)
        code = res.json()["code"]

        # 跳轉前點擊數是 0
        stats = self.client.get(f"/stats/{code}").json()
        self.assertEqual(stats["total_clicks"], 0)

        # 測試 302 轉址（follow_redirects=False 才會拿到 302 而不是跟著跳去 example.com）
        redir = self.client.get(f"/{code}", follow_redirects=False)
        self.assertEqual(redir.status_code, 302)
        self.assertEqual(redir.headers["location"], "https://example.com/hello")

        # 跳轉後點擊數變成 1
        stats = self.client.get(f"/stats/{code}").json()
        self.assertEqual(stats["total_clicks"], 1)
        self.assertEqual(len(stats["daily_clicks"]), 1)

    def test_custom_alias_and_errors(self):
        # 成功建立自訂短碼
        res = self.client.post("/shorten", json={"url": "https://example.com", "custom_code": "my-link"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["code"], "my-link")

        # 重複短碼 → 409
        dup = self.client.post("/shorten", json={"url": "https://example.com", "custom_code": "my-link"})
        self.assertEqual(dup.status_code, 409)

        # 保留字 → 400
        reserved = self.client.post("/shorten", json={"url": "https://example.com", "custom_code": "docs"})
        self.assertEqual(reserved.status_code, 400)

        # 過短或非法字元 → 400
        bad = self.client.post("/shorten", json={"url": "https://example.com", "custom_code": "a!"})
        self.assertEqual(bad.status_code, 400)

    def test_not_found(self):
        self.assertEqual(self.client.get("/no-such-code", follow_redirects=False).status_code, 404)
        self.assertEqual(self.client.get("/stats/no-such-code").status_code, 404)

    def test_rate_limit(self):
        for _ in range(main.RATE_LIMIT):
            r = self.client.post("/shorten", json={"url": "https://example.com"})
            self.assertEqual(r.status_code, 200)
        blocked = self.client.post("/shorten", json={"url": "https://example.com"})
        self.assertEqual(blocked.status_code, 429)


if __name__ == "__main__":
    unittest.main()