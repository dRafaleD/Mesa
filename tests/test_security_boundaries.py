import asyncio
import unittest
from unittest.mock import patch

import httpx
from osint.request_policy import PoliteAsyncClient
from osint.username_checker import _request_timeout


class SecurityBoundaryTests(unittest.TestCase):
    def test_missing_and_invalid_timeouts_keep_client_default(self):
        for value in (None, "bad", float("nan"), float("inf")):
            self.assertIs(_request_timeout({"timeout_seconds": value}), httpx.USE_CLIENT_DEFAULT)
        self.assertEqual(_request_timeout({"timeout_seconds": 20}), 20)

class BoundedHttpTests(unittest.IsolatedAsyncioTestCase):
    async def test_stall_is_cancelled_and_next_request_can_finish(self):
        async def handler(request):
            if request.url.path == "/stall":
                await asyncio.sleep(10)
            return httpx.Response(200, text="ordinary")
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as raw:
            client = PoliteAsyncClient(raw, max_concurrent=1, request_deadline_seconds=0.05, origin_interval_seconds=0)
            with self.assertRaises(httpx.TimeoutException):
                await client.get("https://example.test/stall")
            self.assertEqual((await client.get("https://example.test/ok")).text, "ordinary")

    async def test_oversized_and_compressed_responses_are_rejected(self):
        for headers, body in (({}, b"x" * 100), ({"Content-Encoding": "gzip"}, b"")):
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, headers=headers, content=body))) as raw:
                client = PoliteAsyncClient(raw, max_response_bytes=16)
                with self.assertRaises(httpx.DecodingError):
                    await client.get("https://example.test/")

    async def test_redirect_body_has_the_same_budget_as_final_response(self):
        class Chunks(httpx.AsyncByteStream):
            async def __aiter__(self):
                for _ in range(10):
                    yield b"x" * 8
        def handler(request):
            if request.url.path == "/redirect":
                return httpx.Response(302, headers={"Location": "/ok"}, stream=Chunks())
            return httpx.Response(200, text="ok")
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True) as raw:
            client = PoliteAsyncClient(raw, max_response_bytes=16)
            with self.assertRaises(httpx.DecodingError):
                await client.get("https://example.test/redirect")

    async def test_normal_redirects_keep_history_and_readable_response(self):
        def handler(request):
            if request.url.path == "/redirect":
                return httpx.Response(302, headers={"Location": "/ok"}, content=b"small")
            return httpx.Response(200, json={"ok": True})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True) as raw:
            response = await PoliteAsyncClient(raw).get("https://example.test/redirect")
            self.assertEqual(response.json(), {"ok": True})
            self.assertEqual(len(response.history), 1)
