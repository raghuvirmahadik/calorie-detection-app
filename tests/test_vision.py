import os
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from calorie_app import vision
from calorie_app.api import app

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


class ParseTests(unittest.TestCase):
    def test_parses_fenced_json(self):
        r = vision.parse_model_json('Here you go:\n```json\n[{"name":"roti","quantity":2}]\n```')
        self.assertEqual((r[0].name, r[0].quantity), ("roti", 2))

    def test_rejects_garbage(self):
        with self.assertRaises(vision.VisionError):
            vision.parse_model_json("I cannot help with that")

    def test_rejects_bad_fields(self):
        with self.assertRaises(vision.VisionError):
            vision.parse_model_json('[{"name":"roti","quantity":-5}]')

    def test_empty_list_is_valid(self):
        self.assertEqual(vision.parse_model_json("[]"), [])


class ProviderTests(unittest.TestCase):
    """No network: httpx.post is replaced by a fake so we can check what we send and how we read the reply."""

    def fake_response(self, payload):
        r = MagicMock()
        r.json.return_value = payload
        r.raise_for_status.return_value = None
        return r

    def test_gemini_request_and_parsing(self):
        reply = {"candidates": [{"content": {"parts": [{"text": '[{"name":"pizza","quantity":2}]'}]}}]}
        env = {"GEMINI_API_KEY": "test-key", "VISION_PROVIDER": "gemini"}
        with patch.dict(os.environ, env), patch("httpx.post", return_value=self.fake_response(reply)) as post:
            foods = vision.identify_foods(PNG, "image/png", ["roti"])
        self.assertEqual((foods[0].name, foods[0].quantity), ("pizza", 2))
        args, kwargs = post.call_args
        self.assertNotIn("test-key", args[0])                      # key is not in the URL
        self.assertEqual(kwargs["headers"]["x-goog-api-key"], "test-key")

    def test_gemini_empty_answer_is_a_clean_error(self):
        env = {"GEMINI_API_KEY": "test-key", "VISION_PROVIDER": "gemini"}
        with patch.dict(os.environ, env), patch("httpx.post", return_value=self.fake_response({"candidates": []})):
            with self.assertRaises(vision.VisionError):
                vision.identify_foods(PNG, "image/png", [])

    def test_gemini_missing_key(self):
        with patch.dict(os.environ, {"VISION_PROVIDER": "gemini"}):
            os.environ.pop("GEMINI_API_KEY", None)
            with self.assertRaises(vision.VisionError) as ctx:
                vision.identify_foods(PNG, "image/png", [])
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))

    def test_anthropic_request_and_parsing(self):
        reply = {"content": [{"type": "text", "text": '[{"name":"idli","quantity":3}]'}]}
        env = {"ANTHROPIC_API_KEY": "test-key", "VISION_PROVIDER": "anthropic"}
        with patch.dict(os.environ, env), patch("httpx.post", return_value=self.fake_response(reply)):
            foods = vision.identify_foods(PNG, "image/png", ["idli"])
        self.assertEqual(foods[0].name, "idli")

    def test_503_is_retried_then_succeeds(self):
        import httpx
        bad = MagicMock()
        bad.raise_for_status.side_effect = httpx.HTTPStatusError("busy", request=MagicMock(), response=MagicMock(status_code=503))
        good = self.fake_response({"candidates": [{"content": {"parts": [{"text": '[{"name":"pizza"}]'}]}}]})
        env = {"GEMINI_API_KEY": "test-key", "VISION_PROVIDER": "gemini"}
        with patch.dict(os.environ, env), patch("httpx.post", side_effect=[bad, good]) as post, patch("time.sleep"):
            foods = vision.identify_foods(PNG, "image/png", [])
        self.assertEqual(foods[0].name, "pizza")
        self.assertEqual(post.call_count, 2)

    def test_persistent_503_gives_clear_message(self):
        import httpx
        bad = MagicMock()
        bad.raise_for_status.side_effect = httpx.HTTPStatusError("busy", request=MagicMock(), response=MagicMock(status_code=503))
        env = {"GEMINI_API_KEY": "test-key", "VISION_PROVIDER": "gemini"}
        with patch.dict(os.environ, env), patch("httpx.post", return_value=bad), patch("time.sleep"):
            with self.assertRaises(vision.VisionError) as ctx:
                vision.identify_foods(PNG, "image/png", [])
        self.assertIn("busy", str(ctx.exception))

    def test_unknown_provider(self):
        with patch.dict(os.environ, {"VISION_PROVIDER": "banana"}):
            with self.assertRaises(vision.VisionError):
                vision.identify_foods(PNG, "image/png", [])


class PhotoApiTests(unittest.TestCase):
    def post(self, client, name, data, ctype):
        return client.post("/estimate-photo", files={"file": (name, data, ctype)})

    def test_demo_mode_end_to_end(self):
        with patch.dict(os.environ, {"VISION_PROVIDER": "demo"}):
            with TestClient(app) as c:
                r = self.post(c, "meal.png", PNG, "image/png")
                self.assertEqual(r.status_code, 200)
                body = r.json()
                self.assertEqual(body["mode"], "demo")
                self.assertGreater(body["totals"]["kcal"], 0)

    def test_rejects_non_image(self):
        with TestClient(app) as c:
            self.assertEqual(self.post(c, "x.txt", b"hello world", "text/plain").status_code, 415)

    def test_rejects_fake_content_type(self):
        with TestClient(app) as c:
            self.assertEqual(self.post(c, "x.png", b"not really a png", "image/png").status_code, 415)

    def test_rejects_oversized_file(self):
        with TestClient(app) as c:
            big = PNG + b"0" * (vision.MAX_BYTES + 10)
            self.assertEqual(self.post(c, "big.png", big, "image/png").status_code, 413)

    def test_missing_key_gives_clear_error_and_never_leaks(self):
        with patch.dict(os.environ, {"VISION_PROVIDER": "anthropic"}):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            with TestClient(app) as c:
                r = self.post(c, "meal.png", PNG, "image/png")
                self.assertEqual(r.status_code, 502)
                self.assertIn("ANTHROPIC_API_KEY", r.json()["detail"])

    def test_home_page_loads(self):
        with TestClient(app) as c:
            self.assertEqual(c.get("/").status_code, 200)


if __name__ == "__main__":
    unittest.main()
