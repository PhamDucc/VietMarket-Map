"""Exercise the offline form with a synthetic input only."""

import io
import unittest
from http.client import HTTPMessage
from types import SimpleNamespace
from urllib.parse import urlencode

from local_prompt import Handler


class LocalPromptTests(unittest.TestCase):
    def test_submit(self):
        host = "127.0.0.1:9000"
        server = SimpleNamespace(host=host, nonce="one-use", count=3, selection=None)
        handler = Handler.__new__(Handler)
        handler.server = server
        handler.path = "/"
        handler.headers = HTTPMessage()
        handler.headers["Host"] = host
        handler.wfile = io.BytesIO()
        handler.request_version = "HTTP/1.1"
        handler.requestline = "GET / HTTP/1.1"
        handler.command = "GET"
        handler.do_GET()
        self.assertIn(b"no-store", handler.wfile.getvalue())
        self.assertIn(b"one-use", handler.wfile.getvalue())
        handler.path = "/run"
        handler.command = "POST"
        handler.headers["Content-Type"] = "application/x-www-form-urlencoded"
        data = urlencode(dict(limit="5", delay="2", nonce=server.nonce, credential="fake-only")).encode()
        handler.headers["Content-Length"] = str(len(data))
        handler.rfile = io.BytesIO(data)
        handler.do_POST()
        self.assertIsNone(server.selection)
        handler.headers["Origin"] = "http://" + host
        handler.do_POST()
        self.assertEqual(server.selection, ("fake-only", 5, 2))
        self.assertNotIn(b"fake-only", handler.wfile.getvalue())
