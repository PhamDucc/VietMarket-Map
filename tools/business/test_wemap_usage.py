"""Offline tests only. The opener is replaced before entering either transport."""

import contextlib
import csv
import io
import json
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import quote_plus

import toa_do
import wemap_batch as batch
import wemap_usage as usage


class UsageTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(contextlib.chdir(stack.enter_context(tempfile.TemporaryDirectory())))
        self.folder = Path(".")
        self.value = "mock-credential-only"
        self.stdout = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.db = stack.enter_context(contextlib.closing(toa_do.database()))
        self.opener = stack.enter_context(patch.object(toa_do, "build_opener")).return_value
        stack.enter_context(patch.object(toa_do, "boxes", return_value=[]))
        with batch.INPUT.open("w", encoding="utf8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["site_id", "ten", "dia_chi"])
            for i in (1, 2, 3):
                w.writerow([f"X-{i}", "Test", f"{i} Mẫu, Hà Nội"])

    def reply(self, headers):
        response = io.BytesIO(b"[]")
        response.status = 200
        response.headers = headers
        return response

    def test_stop_after_zero_without_losing_cache_or_sending_probe(self):
        self.opener.open.return_value = self.reply(
            {
                "X-RateLimit-Limit": "250",
                "x-Ratelimit-remaining": "0",
                "X-RateLimit-Reset": "1750000000",
                "Set-Cookie": self.value,
                "X-Request-ID": self.value,
            }
        )
        batch.work(self.db, self.value, 3, 2, wait=Mock())
        s = usage.inspect(self.folder)
        self.assertEqual(s["local_attempts_observed"], 1)
        self.assertEqual(s["cached_addresses"], 1)
        self.assertIsNone(s["account_quota_remaining"])
        obs = s["last_observation"]
        self.assertEqual((obs["rate_limit"], obs["remaining"], obs["reset_raw"]), (250, 0, 1750000000))
        self.assertEqual(
            json.loads(Path(batch.STATUS).read_text("utf8"))["reason"], "provider_window_exhausted"
        )
        self.opener.open.assert_called_once()
        for p in self.folder.iterdir():
            self.assertNotIn(self.value.encode(), p.read_bytes())
        self.assertNotIn(self.value, self.stdout.getvalue())

    def test_read_only_legacy_and_migration(self):
        for i, name in enumerate(("first_attempts.json", batch.STATUS), 2):
            Path(name).write_text(
                json.dumps(dict(updated_utc=f"2026-01-0{i}T00:00:00Z", attempts=i, limit=5)), "utf8"
            )
        before = {p: p.read_bytes() for p in self.folder.iterdir()}
        report = usage.inspect(self.folder)
        self.assertEqual(report["local_attempts_observed"], 5)
        self.assertIsNone(report["last_observation"])
        self.assertEqual(before, {p: p.read_bytes() for p in self.folder.iterdir()})
        usage.archive_legacy(self.db)
        usage.archive_legacy(self.db)
        self.opener.open.return_value = self.reply({})
        batch.work(self.db, self.value, 1, 2)
        after = usage.inspect(self.folder)
        self.assertEqual(after["local_attempts_observed"], 6)
        self.assertIsNone(after["last_observation"]["remaining"])
        self.opener.open.assert_called_once()

    def test_missing_cache(self):
        with self.assertRaises(FileNotFoundError):
            usage.inspect(Path("missing"))
        self.assertFalse(Path("missing").exists())
        self.opener.open.assert_not_called()

    def test_http_failure_and_retry_after(self):
        self.opener.open.side_effect = HTTPError(
            "https://example.invalid", 429, "slow", {"Retry-After": "120", "RateLimit-Remaining": "0"}, None
        )
        batch.work(self.db, self.value, 3, 2)
        batch.work(self.db, self.value, 3, 2)
        report = usage.inspect(self.folder)
        self.assertEqual(report["tracked_attempts"], 1)
        self.assertEqual(report["last_observation"]["http_status"], 429)
        self.assertEqual(report["last_observation"]["retry_after_s"], 120)
        self.opener.open.assert_called_once()

    def test_unknown_never_carries_forward_or_leaks(self):
        self.opener.open.side_effect = [self.reply({"RateLimit-Remaining": "9"}), TimeoutError(self.value)]
        batch.work(self.db, self.value, 3, 2, wait=Mock())
        last = usage.inspect(self.folder)["last_observation"]
        self.assertIsNone(last["remaining"])
        self.assertIsNone(last["http_status"])
        self.assertNotIn(self.value, self.stdout.getvalue())
        self.assertEqual(self.opener.open.call_count, 2)

    def test_headers_reject_invalid_values(self):
        for v in ("-1", "12.0", "∞", "99999999999999999999", "123456", "secret", "2, 8"):
            self.assertIsNone(usage.numbers({"RateLimit-Remaining": v}, "123456")[1])
        self.assertIsNone(usage.numbers({"RateLimit-Remaining": "7", "RateLimit-Limit": "1"}, self.value)[1])
        headers = Message()
        headers.add_header("RateLimit-Remaining", "12")
        headers.add_header("RateLimit-Remaining", "0")
        self.assertEqual(usage.numbers(headers, self.value)[1], 0)

    def test_encoded_echo_is_not_cached(self):
        secret = self.value + '+/=? "check"\\'
        url = "https://example.invalid/?key=" + quote_plus(secret)
        for value in (url, secret):
            send = Mock(return_value=[{"lat": 21, "lon": 105.8, "display_name": value}])
            batch.work(self.db, secret, 1, 1, send=send)
            self.assertEqual(usage.inspect(self.folder)["cached_addresses"], 0)
        for p in self.folder.iterdir():
            data = p.read_bytes()
            self.assertNotIn(secret.encode(), data)
            self.assertNotIn(quote_plus(secret).encode(), data)

    def test_hold_survives_restart_on_503_and_zero(self):
        for code in (503, 200):
            self.db.execute("DELETE FROM hold")
            self.opener.open.reset_mock()
            headers = {"Retry-After": "120"}
            if code == 503:
                self.opener.open.side_effect = HTTPError(
                    "https://example.invalid", code, "busy", headers, None
                )
            else:
                self.opener.open.side_effect = None
                self.opener.open.return_value = self.reply({**headers, "RateLimit-Remaining": "0"})
            with patch("time.time", return_value=100.0):
                batch.work(self.db, self.value, 3, 1, wait=Mock())
                batch.work(self.db, self.value, 3, 1, wait=Mock())
            self.opener.open.assert_called_once()
            self.assertEqual(self.db.execute("SELECT until_ts FROM hold").fetchone(), (220.0,))

    def test_retry_date_and_malformed_seconds(self):
        with patch("time.time", return_value=100.0):
            self.assertEqual(usage.retry_seconds("Thu, 01 Jan 1970 00:04:00 GMT"), 140)
        for v in ("²", "123456"):
            self.assertIsNone(usage.numbers({"Retry-After": v}, "123456")[-1])
        self.opener.open.side_effect = HTTPError(
            "https://example.invalid", 429, "busy", {"Retry-After": "123456"}, None
        )
        batch.work(self.db, "123456", 1, 1)
        self.assertNotIn("123456", self.stdout.getvalue())
        self.assertIsNone(usage.latest(self.db)["retry_after_s"])

    def test_direct_lookup_stops_without_second_call(self):
        self.opener.open.return_value = self.reply({"RateLimit-Remaining": "0"})
        self.assertFalse(toa_do.lookup(self.db, [("a", "A"), ("b", "B")], 2, 0, self.value, []))
        self.opener.open.assert_called_once()
