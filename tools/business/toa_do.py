"""Tra từng địa chỉ duy nhất bằng WeMap v2. Chỉ gửi khi có --live. Python 3.9+."""

import argparse
import csv
import datetime as dt
import getpass
import hashlib
import json
import math
import re
import sqlite3
import time
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import wemap_usage as usage
from gis import boxes, locate

URL = "https://apis.wemap.asia/v2/geocode-2/search"
BOX = "105.28,20.56,106.02,21.39"


def normal(s):
    return " ".join(unicodedata.normalize("NFC", s or "").split())


def safe(s):
    return "'" + s if isinstance(s, str) and s.lstrip().startswith(("+", "-", "=", "@")) else s


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def flat(text):
    return " ".join(
        "".join(
            i
            for i in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
            if not unicodedata.combining(i)
        ).split()
    )


def cleanq(text):
    x = re.sub(r"\s*,\s*", ", ", normal(text)).strip(" ,")
    return re.sub(
        r",\s*(?:(?:thành phố|tp\.?)\s+)?hà nội(?:,\s*việt nam)?[.]?$", ", Hà Nội, Việt Nam", x, flags=re.I
    )


def key(q):
    return digest("vn2|" + BOX + "|" + q.casefold())


def data(file, *, selected=None):
    edits = {}
    if selected is not None:
        with open(selected, encoding="utf-8-sig", newline="") as choices:
            for pick in csv.DictReader(choices):
                sid = normal(pick["site_id"])
                if sid in edits or not normal(pick["query"]):
                    raise ValueError("Duplicate or empty address override")
                edits[sid] = pick
    ids = set()
    sites = []
    queries = {}
    with open(file, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"site_id", "ten", "dia_chi"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV cần cột site_id,ten,dia_chi và dấu phẩy.")
        for i, row in enumerate(reader, 2):
            if None in row:
                raise ValueError(f"Lỗi định dạng CSV ở dòng {i}.")
            r = {k: normal(v) for k, v in row.items()}
            sid = r["site_id"]
            if not sid or sid in ids or sid.startswith(("=", "+", "-", "@")):
                raise ValueError(f"Dòng {i} thiếu hoặc trùng site_id hoặc ID không hợp lệ.")
            ids.add(sid)
            pick = edits.get(sid)
            if pick and normal(pick["dia_chi"]).casefold() == r["dia_chi"].casefold():
                r["query"] = normal(pick["query"])
                r["ma_xa_du_kien"] = normal(pick.get("ma_xa_gis") or r.get("ma_xa_du_kien"))
            q = cleanq(r.get("query") or r["dia_chi"])
            reason = ""
            if not q:
                reason = "thieu_dia_chi"
            elif r.get("bo_qua") == "1":
                reason = "bo_qua"
            elif r.get("chi_tiet") == "can_cap_nhat":
                reason = "ho_so_thay_doi"
            elif flat(r.get("tinh_trang", "")) not in ("", "dang hoat dong", "active"):
                reason = "kiem_tra_trang_thai"
            elif not re.search(r"\bha noi\b", flat(q)):
                reason = "kiem_tra_tinh"
            elif not re.search(r"\d", q) and not r.get("query"):
                reason = "dia_chi_it_chi_tiet"
            elif len(q) > 400 or "@" in q or "://" in q:
                reason = "kiem_tra_chuoi"
            code = r.get("ma_xa_du_kien", "")
            if code and not re.fullmatch(r"\d{5}", code):
                reason = "ma_xa_khong_du_5_so"
            k = key(q) if not reason else ""
            if k:
                queries.setdefault(k, q)
            sites.append((r, k, reason, q))
    return sites, queries


def database():
    d = sqlite3.connect("tra_cuu.sqlite")
    d.execute("CREATE TABLE IF NOT EXISTS cache (k TEXT PRIMARY KEY, stamp TEXT, matches TEXT)")
    d.execute("CREATE TABLE IF NOT EXISTS hold (id INTEGER PRIMARY KEY, until_ts REAL)")
    return d


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(q, token, *, on_response=None):
    params = dict(q=q, format="jsonv2", limit=5, addressdetails=1, viewbox=BOX, bounded=1, key=token)
    req = Request(
        URL + "?" + urlencode(params),
        headers={"Accept": "application/json", "User-Agent": "HanoiMarketResearch/1.0"},
    )
    with build_opener(NoRedirect).open(req, timeout=30) as r:
        if on_response is not None:
            on_response(r.status, r.headers)
        hits = json.loads(r.read(2000000))
    if not isinstance(hits, list):
        raise ValueError("Không phải danh sách")
    return hits


def clean_hits(hits, bounds):
    result = []
    seen = set()
    for h in hits:
        x, y = float(h["lon"]), float(h["lat"])
        if not (-180 <= x <= 180 and -90 <= y <= 90):
            raise ValueError("Tọa độ sai")
        addr = h.get("address") or {}
        label = normal(h.get("display_name"))
        cid = digest(json.dumps([x, y, label], ensure_ascii=False))[:16]
        if cid in seen:
            continue
        seen.add(cid)
        code = locate(x, y, bounds)
        result.append(
            dict(
                ung_vien="W-" + cid,
                lon=x,
                lat=y,
                ma_xa_gis=code if code.isdigit() else "",
                kiem_tra_ranh="trong_ha_noi" if code.isdigit() else code,
                so_nha=addr.get("house_number", "") or "",
                duong=addr.get("road", "") or "",
                loai_diem=h.get("type", ""),
                nhan=label,
                ghi_cong=h.get("licence", ""),
            )
        )
    return result


def lookup(db, pending, limit, interval, token, bounds, send=None, *, on_attempt=None):
    hold = db.execute("select until_ts from hold where id=1").fetchone()
    if hold and hold[0] > time.time():
        print("Còn thời gian chờ do giới hạn API (giây)", math.ceil(hold[0] - time.time()))
        return False
    for i, (k, q) in enumerate(pending[:limit], 1):
        if i > 1:
            time.sleep(interval)
        request_id = usage.start(db)
        if on_attempt is not None:
            on_attempt()
        remaining = None

        def observed(status, headers, request_id=request_id):
            nonlocal remaining
            remaining = usage.observe(db, request_id, status, headers, token)

        try:
            hits = fetch(q, token, on_response=observed) if send is None else send(q, token)
            if token and token in json.dumps(hits, ensure_ascii=False):
                raise ValueError("Unsafe response")
            vals = clean_hits(hits, bounds)
        except HTTPError as exc:
            observed(exc.code, exc.headers)
            if exc.code == 429:
                retry = str((exc.headers or {}).get("Retry-After", ""))
                delay = float(retry) if retry.isdigit() and len(retry) < 10 else 60
                if retry and not retry.isdigit():
                    try:
                        from email.utils import parsedate_to_datetime

                        delay = max(delay, parsedate_to_datetime(retry).timestamp() - time.time())
                    except (TypeError, ValueError, OverflowError):
                        pass
                with db:
                    db.execute("INSERT OR REPLACE INTO hold VALUES(1,?)", (time.time() + delay,))
                print(
                    "Hết hạn mức hoặc quá nhanh. Kiểm tra gói trước khi chạy tiếp. Chờ ít nhất",
                    math.ceil(delay),
                    "giây.",
                )
            else:
                print("Dừng do HTTP", exc.code, "ở truy vấn", i, "Kiểm tra quyền API và dữ liệu đầu vào.")
            return False
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            print("Dừng vì lỗi mạng hoặc phản hồi khác định dạng, truy vấn", i)
            return False
        stamp = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
        with db:
            db.execute(
                "insert or replace into cache values(?,?,?)", (k, stamp, json.dumps(vals, ensure_ascii=False))
            )
        print("Đã tra", i, "số ứng viên", len(vals), flush=True)
        if remaining == 0:
            print("Dừng đợt tra vì phản hồi báo còn 0 lượt trong cửa sổ giới hạn.")
            return False
    return True


def export(db, sites, counts):
    a = ["site_id", "ten", "ma_so", "loai_hinh", "tinh_trang", "dia_chi", "nguon", "ma_xa_du_kien"]
    b = [
        "query",
        "so_ho_so_cung_dia_chi",
        "ngay_tra",
        "phan_loai",
        "ung_vien",
        "lon",
        "lat",
        "ma_xa_gis",
        "kiem_tra_ranh",
        "so_nha",
        "duong",
        "loai_diem",
        "nhan",
        "ghi_cong",
    ]
    b.append("nghi_trung_ten_dia_chi")
    repeated = Counter((r["ten"].casefold(), q.casefold()) for r, _, _, q in sites if q)
    outcome = Counter()
    with open("ung_vien.tmp", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=a + b)
        writer.writeheader()
        for r, k, why, q in sites:
            d = {item: r.get(item, "") for item in a}
            d.update(
                query=q,
                so_ho_so_cung_dia_chi=counts.get(k, ""),
                nghi_trung_ten_dia_chi="co" if repeated[(r["ten"].casefold(), q.casefold())] > 1 else "",
            )
            row = db.execute("select stamp,matches from cache where k=?", (k,)).fetchone() if k else None
            hits = json.loads(row[1]) if row else []
            status = why or ("chua_tra" if not row else "khong_tim_thay" if not hits else "can_duyet")
            outcome[status] += 1
            for h in hits or [{}]:
                z = dict(d, **h, ngay_tra=row[0] if row else "", phan_loai=status)
                if h and h["ma_xa_gis"]:
                    if d["ma_xa_du_kien"] and d["ma_xa_du_kien"] != h["ma_xa_gis"]:
                        z["kiem_tra_ranh"] = "lech_ma_xa"
                    elif not h["so_nha"]:
                        z["phan_loai"] = "kiem_tra_thieu_so_nha"
                writer.writerow({k: safe(v) for k, v in z.items()})
    Path("ung_vien.tmp").replace("ung_vien.csv")
    print("Phân loại hồ sơ", dict(outcome))


def publish(review):
    selected = {}
    out = []
    bad = []
    with open(review, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not all(r.get(k, "").strip() for k in ["site_id", "ung_vien", "bang_chung"]):
                raise ValueError("Thiếu site_id, ung_vien hoặc bang_chung.")
            if r["site_id"] in selected:
                raise ValueError("Không chọn hai ứng viên cho một site_id.")
            selected[r["site_id"]] = r
    with open("ung_vien.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            pick = selected.get(r["site_id"])
            if not pick or pick["ung_vien"] != r["ung_vien"]:
                continue
            if not r["ma_xa_gis"] or r["kiem_tra_ranh"] != "trong_ha_noi":
                bad.append(r["site_id"])
                continue
            props = {
                k: r[k]
                for k in [
                    "site_id",
                    "ten",
                    "ma_so",
                    "loai_hinh",
                    "dia_chi",
                    "ma_xa_gis",
                    "nguon",
                    "ngay_tra",
                    "ghi_cong",
                ]
            }
            props.update(nguon_toa_do="WeMap Search v2", bang_chung=pick["bang_chung"])
            out.append(
                dict(
                    type="Feature",
                    geometry=dict(type="Point", coordinates=[float(r["lon"]), float(r["lat"])]),
                    properties=props,
                )
            )
    if not out or bad or len(out) != len(selected):
        raise ValueError("Không xuất. Kiểm tra lựa chọn trống, ID sai, trùng hoặc lệch ranh.")
    dst = Path("da_duyet.geojson")
    temp = dst.with_suffix(".tmp")
    temp.write_text(
        json.dumps(dict(type="FeatureCollection", features=out), ensure_ascii=False, allow_nan=False),
        encoding="utf8",
    )
    temp.replace(dst)
    print("Đã xuất", len(out), "địa điểm đã duyệt.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", nargs="?", default="danh_ba.csv")
    ap.add_argument("--live", action="store_true", help="Gửi query đến WeMap và lưu tọa độ trên máy")
    ap.add_argument("--limit", type=int, default=5, help="Tối đa bao nhiêu địa chỉ mới trong lần chạy này")
    ap.add_argument("--delay", type=float, default=2.0, help="Nghỉ giữa hai yêu cầu (giây)")
    ap.add_argument("--publish", metavar="DUYET.csv", help="Xuất GeoJSON từ bảng duyệt và ung_vien.csv")
    args = ap.parse_args()
    if args.publish:
        if args.live:
            ap.error("Tách việc tra khỏi việc xuất bản.")
        publish(args.publish)
        return 0
    if args.limit < 1 or not math.isfinite(args.delay) or args.delay <= 0:
        ap.error("Cần limit và delay dương.")
    sites, queries = data(args.file)
    db = database()
    known = {r[0] for r in db.execute("select k from cache")}
    pending = [(k, q) for k, q in queries.items() if k not in known]
    counts = Counter(k for _, k, _, _ in sites if k)
    print(
        "Hồ sơ",
        len(sites),
        "| Dòng đủ điều kiện sơ bộ",
        sum(counts.values()),
        "| Địa chỉ duy nhất",
        len(queries),
        "| Chưa tra",
        len(pending),
    )
    ok = True
    try:
        if args.live and pending:
            token = (getpass.getpass("Nhập khóa WeMap cục bộ (ẩn): ")).strip()
            if not token:
                ap.error("Thiếu API key.")
            ok = lookup(db, pending, args.limit, args.delay, token, boxes())
        elif not args.live:
            print(
                "Xem trước ngoại tuyến. Không gửi dữ liệu. Số lượt tối đa nếu dùng --live",
                min(len(pending), args.limit),
            )
    finally:
        export(db, sites, counts)
        db.close()
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit("Đã dừng. Truy vấn hoàn thành đã lưu.") from None
    except (OSError, ValueError, sqlite3.Error) as exc:
        raise SystemExit(str(exc)[:200]) from None
