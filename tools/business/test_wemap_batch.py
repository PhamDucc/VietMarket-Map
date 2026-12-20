"""Mock geocoding tests. No network calls or real addresses."""

import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import wemap_batch as batch


class BatchTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(contextlib.chdir(stack.enter_context(tempfile.TemporaryDirectory())))
        self.stdout = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.db = stack.enter_context(contextlib.closing(batch.geo.database()))
        stack.enter_context(patch.object(batch.geo, "boxes", return_value=[]))
        stack.enter_context(patch.object(batch.geo, "locate", return_value="00166"))
        self.value = "placeholder-for-test-only"
        with batch.INPUT.open("w", encoding="utf8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["site_id", "ten", "dia_chi"])
            for i, address in enumerate(("1 A", "1 A", "2 B", "3 C")):
                writer.writerow([f"SYN-{i}", "Example", address + ", Hà Nội"])

    def status(self):
        return json.loads(Path(batch.STATUS).read_text("utf8"))

    def execute(self, limit, send):
        batch.work(self.db, self.value, limit, 1, send=send, wait=lambda s: None)
        self.assertNotIn(self.value, self.stdout.getvalue())
        for file in Path(".").iterdir():
            self.assertNotIn(self.value.encode(), file.read_bytes())

    def test_cache_covers_shared_address_and_resume(self):
        send = Mock(return_value=[{"lat": "21.01", "lon": "105.77", "address": {"house_number": "1"}}])
        self.execute(1, send)
        self.assertEqual(self.status()["state"], "limit_reached")
        self.assertEqual(send.call_count, 1)
        with Path("ung_vien.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["phan_loai"] for r in rows], ["can_duyet", "can_duyet", "chua_tra", "chua_tra"])
        self.assertEqual(rows[0]["ung_vien"], rows[1]["ung_vien"])
        send.return_value = []
        self.execute(5, send)
        self.assertEqual(send.call_count, 3)
        self.assertEqual(self.status()["addresses_cached"], 3)
        self.assertEqual(self.status()["addresses_with_candidates"], 1)
        self.assertEqual(self.status()["state"], "queue_empty")

    def test_429_stops_and_honors_hold(self):
        send = Mock(side_effect=HTTPError("https://example.test", 429, "wait", {"Retry-After": "120"}, None))
        self.execute(4, send)
        self.assertEqual(self.status()["reason"], "HTTP 429")
        self.execute(4, send)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(self.status()["attempts"], 0)

    def test_echo_or_auth_error_is_never_logged(self):
        send = Mock(return_value=[{"lon": 105.8, "lat": 21, "display_name": self.value}])
        self.execute(3, send)
        self.assertEqual(self.status()["addresses_cached"], 0)
        send.side_effect = HTTPError("https://example.test/" + self.value, 403, "denied", {}, None)
        self.execute(3, send)
        self.assertEqual(self.status()["reason"], "HTTP 403")
        self.assertEqual(send.call_count, 2)

    def test_pause_keeps_all_queries_pending(self):
        Path("pause-wemap").touch()
        send = Mock()
        self.execute(3, send)
        send.assert_not_called()
        self.assertEqual(self.status()["state"], "paused")


if __name__ == "__main__":
    unittest.main()
