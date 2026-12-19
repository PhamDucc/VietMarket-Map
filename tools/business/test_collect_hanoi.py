"""Synthetic directory pages exercise checkpoints without an external service."""

import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import collect_hanoi as collect
import lay_danh_sach as portal
from lay_danh_sach import Portal


def listing(page):
    first, last = (1, 10) if page == 1 else (11, 12)
    header = f'<span id="document_page_info">{first} - {last} | 12</span>'
    body = "".join(
        f"""<tr>
    <td><a href="/thong-tin-doanh-nghiep/syn-{i}"><span class="ten-du-an">SYN {i}</span></a></td>
    <td><span class="kinh-phi">0</span><span class="kinh-phi">Công ty</span></td>
    <td><span class="chu-dau-tu">Địa chỉ {i}</span></td></tr>"""
        for i in range(first, last + 1)
    )
    return (
        header
        + body
        + """<input type="hidden" name="__VIEWSTATE" value="dummy">
    <a href="javascript:__doPostBack('c$grvDocument','Page$2')">2</a>"""
    )


class DirectoryTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        path = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(contextlib.chdir(path))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.db = stack.enter_context(contextlib.closing(portal.connect()))
        self.client = stack.enter_context(patch.object(portal, "Portal")).return_value
        self.wait = stack.enter_context(patch.object(collect.time, "sleep"))

    def status(self):
        return json.loads(Path("crawl_status.json").read_text("utf8"))

    def test_priority_uses_directory_url_only(self):
        self.client.get.return_value = listing(1)
        collect.crawl(self.db, 1)
        self.client.get.return_value = "<td>Mã số doanh nghiệp</td><td>0123456789</td>"
        selected = Path("selected.csv")
        selected.write_text("site_id,nguon\nHN-1,wrong\nHN-1,other\n", encoding="utf8")
        collect.priority_details(self.db, selected, self.client)
        self.client.get.assert_called_with(portal.INDEX + "/syn-1")
        self.assertEqual(self.client.get.call_count, 2)
        self.assertEqual(
            self.db.execute("SELECT ma_so FROM rows WHERE site_id='HN-1'").fetchone()[0], "0123456789"
        )

    def test_pause_during_details_does_not_signal_finished(self):
        self.client.get.side_effect = [listing(1), listing(2)]
        collect.crawl(self.db)
        self.assertEqual(self.status()["state"], "listing_finished")
        Path("list.csv").write_text("site_id\nHN-1\nHN-2\n", encoding="utf8")

        def pause(*args):
            Path("pause-crawl").touch()
            return "<td>Mã số doanh nghiệp</td><td>0000000001</td>"

        self.client.get.side_effect = pause
        collect.crawl(self.db, priority=Path("list.csv"))
        self.assertEqual(self.status()["state"], "paused")
        self.assertEqual(self.status()["details_fetched"], 1)

    def test_resume_from_committed_page(self):
        self.client.get.side_effect = [listing(1), listing(2)]
        collect.crawl(self.db, 1)
        self.assertEqual(self.status()["state"], "paused")
        self.assertEqual(self.status()["unique_site_ids"], 10)
        collect.crawl(self.db)
        self.assertEqual(self.client.get.call_args.args[1]["__EVENTARGUMENT"], "Page$2")
        self.assertEqual(self.status()["state"], "listing_finished")
        with open("danh_ba.csv", encoding="utf-8-sig") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 12)
        collect.crawl(self.db)
        self.assertEqual(self.client.get.call_count, 2)

    def test_transient_failure_and_cursor_integrity(self):
        self.client.get.side_effect = [TimeoutError(), listing(1), listing(1)]
        with self.assertRaises(ValueError):
            collect.crawl(self.db)
        self.wait.assert_called_once_with(30)
        self.assertEqual(self.db.execute("SELECT done FROM meta").fetchone()[0], 1)

    def test_block_does_not_retry(self):
        self.client.get.side_effect = HTTPError(portal.INDEX, 429, "slow", {}, None)
        with self.assertRaises(SystemExit):
            collect.crawl(self.db)
        self.wait.assert_not_called()
        self.assertEqual(self.status()["reason"], "HTTP 429")
        self.assertEqual(self.status()["page"], 0)

    def test_changed_record_discards_stale_registration(self):
        self.client.get.return_value = listing(1)
        portal.run(self.db, 1, 0, client=self.client)
        self.db.execute(
            "UPDATE rows SET ma_so='0000000011',chi_tiet='da_lay',nganh='prior',tinh_trang='active',ngay_dang_ky='prior'"
        )
        self.db.execute("UPDATE rows SET dia_chi='old' WHERE rowid=1")
        portal.run(self.db, 1, 0, restart=True, client=self.client)
        rows = self.db.execute(
            "SELECT ma_so,chi_tiet,nganh,tinh_trang,ngay_dang_ky FROM rows ORDER BY rowid LIMIT 2"
        ).fetchall()
        self.assertEqual(rows[0], ("", "can_cap_nhat", "", "", ""))
        self.assertEqual(rows[1], ("0000000011", "da_lay", "prior", "active", "prior"))

    def test_no_partial_page_or_repeated_id(self):
        for broken in [listing(1).replace("1 - 10", "1 - 5"), listing(1).replace("syn-2", "syn-1")]:
            with self.assertRaises(ValueError):
                portal.page(broken, 1)

    def test_missing_detail_also_starts_the_request_delay(self):
        client = object.__new__(Portal)
        client.last = 0
        client.wait = 5.5
        client.rules = unittest.mock.Mock()
        client.op = unittest.mock.Mock()
        client.op.open.side_effect = HTTPError(portal.INDEX, 404, "gone", {}, None)
        with patch.object(portal.time, "monotonic", side_effect=[100, 101, 102, 104]):
            for _ in range(2):
                with self.assertRaises(HTTPError):
                    client.get(portal.INDEX)
        self.wait.assert_called_with(4.5)

    def test_transient_file_lock_does_not_lose_progress(self):
        original = Path.replace
        events = []

        def interrupted(src, target):
            events.append(src)
            if len(events) == 1:
                raise PermissionError("temporarily busy")
            return original(src, target)

        with patch.object(Path, "replace", interrupted):
            collect.atomic_status("crawl_status.json", {"page": 76})
        self.assertEqual(self.status()["page"], 76)
        self.assertEqual(len(events), 2)

    def test_pause_and_single_writer(self):
        Path("pause-crawl").touch()
        collect.crawl(self.db)
        self.client.get.assert_not_called()
        with (
            collect.single_writer("lock.sqlite"),
            self.assertRaises(SystemExit),
            collect.single_writer("lock.sqlite"),
        ):
            self.fail("Two concurrent writers")


if __name__ == "__main__":
    unittest.main()
