"""Lấy lần lượt trang công khai từ Cổng TTĐT Hà Nội. Không dùng thư viện ngoài."""

import argparse
import csv
import datetime
import http.cookiejar
import json
import re
import sqlite3
import sys
import time
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib import error, parse, request, robotparser

HOST = "https://hanoi.gov.vn"
INDEX = HOST + "/thong-tin-doanh-nghiep"
UA = "HanoiMarketResearch/1.0 (educational directory sampling)"
FIELDS = [
    "site_id",
    "ten",
    "loai_hinh",
    "dia_chi",
    "ma_so",
    "tinh_trang",
    "nganh",
    "ngay_dang_ky",
    "nguon",
    "ngay_lay",
    "chi_tiet",
]


def clean(s):
    return " ".join(unescape(re.sub("<[^>]+>", " ", s)).split())


def safe(s):
    return "'" + s if s.startswith(("=", "+", "-", "@")) else s


def now():
    return datetime.datetime.now(datetime.UTC).date().isoformat()


class Hidden(HTMLParser):
    def __init__(self):
        super().__init__()
        self.data = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "input" and a.get("type") == "hidden" and a.get("name"):
            self.data[a["name"]] = a.get("value", "")


def page(src, want):
    m = re.search(r'id=["\']document_page_info["\'][^>]*>\s*(\d+)\s*-\s*(\d+)\s*\|\s*(\d+)', src)
    if not m:
        raise ValueError("Không thấy chỉ báo phân trang. Kiểm tra nguồn.")
    first, last, total = map(int, m.groups())
    if first != (want - 1) * 10 + 1:
        raise ValueError(f"Nhận sai trang {want}. Hãy kiểm tra bộ lọc hoặc phiên cổng thông tin.")
    rows = []
    for tr in re.findall(r"(?is)<tr\b[^>]*>(.*?)</tr>", src):
        if 'class="ten-du-an"' not in tr:
            continue

        def spans(name, tr=tr):
            return [clean(x) for x in re.findall('(?is)<span class="' + name + '"[^>]*>(.*?)</span>', tr)]

        names = spans("ten-du-an")
        kinds = spans("kinh-phi")
        add = spans("chu-dau-tu")
        u = re.search(r"""(?i)href=["'](/?thong-tin-doanh-nghiep/[^'"]+-([0-9]+))["']""", tr)
        if not names or len(kinds) != 2 or not add or not u:
            raise ValueError("Dòng dữ liệu không đúng định dạng.")
        url = HOST + "/" + unescape(u[1]).lstrip("/")
        rows.append(("HN-" + u[2], names[0], kinds[1], add[0], url, now()))
    if (
        last != min(total, want * 10)
        or not rows
        or last - first + 1 != len(rows)
        or len(set(r[0] for r in rows)) != len(rows)
    ):
        raise ValueError(f"Trang {want} chỉ đọc được {len(rows)}/{last - first + 1} dòng.")
    nxt = None
    if last < total:
        h = Hidden()
        h.feed(src)
        targets = re.findall(r"__doPostBack\('([^']+\$grvDocument)','Page\$(\d+)'\)", unescape(src))
        target = next((k for k, v in targets if int(v) == want + 1), None)
        if not target or "__VIEWSTATE" not in h.data:
            raise ValueError("Không thấy liên kết sang trang kế tiếp.")
        h.data.update(__EVENTTARGET=target, __EVENTARGUMENT="Page$" + str(want + 1))
        nxt = h.data
    return rows, nxt, total


def detail(src):
    pairs = {
        clean(k): clean(v) for k, v in re.findall(r"(?is)<td[^>]*>([^<>]+?)</td>\s*<td[^>]*>(.*?)</td>", src)
    }
    if not ("Mã số doanh nghiệp" in pairs or "Tình trạng hoạt động" in pairs or "Ngày đăng ký" in pairs):
        raise ValueError("Trang chi tiết không khớp cấu trúc. Kiểm tra trang nguồn.")
    return tuple(
        pairs.get(k, "")
        for k in ("Mã số doanh nghiệp", "Tình trạng hoạt động", "Ngành nghề chính", "Ngày đăng ký")
    )


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Portal:
    def __init__(self):
        self.op = request.build_opener(NoRedirect, request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.last = 0
        self.wait = 5.5
        self.rules = robotparser.RobotFileParser()
        text = self.get(HOST + "/robots.txt", robots=True)
        if "user-agent:" not in text.lower():
            raise ValueError("Không đọc được quy tắc truy cập.")
        self.rules.parse(text.splitlines())
        self.wait = max(5.5, (self.rules.crawl_delay(UA) or 0) + 0.5)

    def get(self, url, data=None, robots=False):
        if not robots and not (url.startswith(INDEX) and self.rules.can_fetch(UA, url)):
            raise ValueError("URL không thuộc danh bạ được phép truy cập.")
        time.sleep(max(0, self.wait - (time.monotonic() - self.last)))
        req = request.Request(
            url,
            data=parse.urlencode(data).encode() if data else None,
            headers={"User-Agent": UA, "Accept": "text/html,text/plain", "Referer": INDEX},
        )
        try:
            with self.op.open(req, timeout=30) as r:
                return r.read(3500000).decode("utf-8-sig")
        finally:
            self.last = time.monotonic()


def connect():
    db = sqlite3.connect("danh_ba.sqlite")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS meta(id INTEGER PRIMARY KEY,done INTEGER,form TEXT,total INTEGER);
    INSERT OR IGNORE INTO meta VALUES(1,0,NULL,0);
    CREATE TABLE IF NOT EXISTS rows(site_id TEXT PRIMARY KEY,ten TEXT,loai_hinh TEXT,dia_chi TEXT,ma_so TEXT DEFAULT '',tinh_trang TEXT DEFAULT '',nganh TEXT DEFAULT '',ngay_dang_ky TEXT DEFAULT '',nguon TEXT,ngay_lay TEXT,chi_tiet TEXT DEFAULT 'chua_lay');
    """)
    return db


def export(db, file):
    with Path(file + ".tmp").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for row in db.execute("select " + ",".join(FIELDS) + " from rows order by rowid"):
            w.writerow([safe(v) for v in row])
    Path(file + ".tmp").replace(file)


def run(db, pages, details, restart=False, *, client=None):
    done, form, total = db.execute("select done,form,total from meta").fetchone()
    if restart:
        done = 0
        form = None
        total = 0
    api = client or (Portal() if pages or details else None)
    for n in range(done + 1, done + 1 + pages):
        if n > 1 and not form:
            break
        rows, frm, reported = page(api.get(INDEX, json.loads(form) if form else None), n)
        if total and total != reported:
            print("Chú ý: tổng thay đổi, nên đối chiếu hoặc quét lại.", flush=True)
        total = reported
        form = json.dumps(frm, ensure_ascii=False) if frm else None
        with db:
            db.executemany(
                """INSERT INTO rows(site_id,ten,loai_hinh,dia_chi,nguon,ngay_lay) VALUES(?,?,?,?,?,?)
            ON CONFLICT(site_id) DO UPDATE SET
              ma_so=CASE WHEN ten<>excluded.ten OR dia_chi<>excluded.dia_chi THEN '' ELSE ma_so END,
              nganh=CASE WHEN ten<>excluded.ten OR dia_chi<>excluded.dia_chi THEN '' ELSE nganh END,
              tinh_trang=CASE WHEN ten<>excluded.ten OR dia_chi<>excluded.dia_chi THEN '' ELSE tinh_trang END,
              ngay_dang_ky=CASE WHEN ten<>excluded.ten OR dia_chi<>excluded.dia_chi THEN '' ELSE ngay_dang_ky END,
              ngay_lay=excluded.ngay_lay,chi_tiet=CASE WHEN ten<>excluded.ten OR dia_chi<>excluded.dia_chi THEN 'can_cap_nhat' ELSE chi_tiet END,
            ten=excluded.ten,loai_hinh=excluded.loai_hinh,dia_chi=excluded.dia_chi,nguon=excluded.nguon""",
                rows,
            )
            db.execute("update meta set done=?,form=?,total=? where id=1", (n, form, total))
        print("Trang", n, "đọc", len(rows), "dòng. Tổng cổng báo", reported, flush=True)
    for k, url in db.execute(
        "select site_id,nguon from rows where chi_tiet!='da_lay' order by rowid limit ?", (details,)
    ).fetchall():
        vals = detail(api.get(url))
        with db:
            db.execute(
                "update rows set ma_so=?,tinh_trang=?,nganh=?,ngay_dang_ky=?,chi_tiet='da_lay',ngay_lay=? where site_id=?",
                (*vals, now(), k),
            )
        print("Đã lấy chi tiết", k, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pages", type=int, default=0, help="Số trang tiếp theo, mặc định 0")
    p.add_argument(
        "--details", type=int, default=0, help="Số trang chi tiết bổ sung, được chạy sau phần danh sách"
    )
    p.add_argument("--restart", action="store_true", help="Đọc lại từ trang 1, giữ hồ sơ đã có")
    args = p.parse_args()
    if min(args.pages, args.details) < 0:
        p.error("Số trang phải không âm")
    db = connect()
    try:
        run(db, args.pages, args.details, args.restart)
    except (ValueError, OSError, error.URLError) as e:
        print("Dừng thu thập.", str(e)[:200], file=sys.stderr)
        return 1
    finally:
        export(db, "danh_ba.csv")
        print("Số mã hồ sơ cổng đã lưu", db.execute("select count(*) from rows").fetchone()[0])
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
