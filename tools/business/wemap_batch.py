"""Process a monitored local listing using a key entered only in the desktop dialog."""

import argparse
import contextlib
import json
import math
import time
from collections import Counter
from pathlib import Path

import toa_do as geo
from collect_hanoi import atomic_status, single_writer

STATUS = "wemap_status.json"
INPUT = Path("danh_ba.csv")


def prompt(total):
    import tkinter as tk
    from tkinter import ttk

    window = tk.Tk()
    window.title("VietMarket Map | WeMap")
    window.resizable(False, False)
    window.attributes("-topmost", True)
    frame = ttk.Frame(window, padding=22)
    frame.grid()
    ttk.Label(frame, text="Tra địa chỉ doanh nghiệp Hà Nội", font=("Segoe UI", 14, "bold")).grid(
        sticky="w", columnspan=2
    )
    ttk.Label(
        frame,
        text=f"Hiện có {total} địa chỉ mới. Đợt này có thể xử lý thêm các địa chỉ\ncrawler thu được, tối đa bằng số lượt bạn chọn.",
    ).grid(sticky="w", pady=10, columnspan=2)
    ttk.Label(frame, text="API Key WeMap (ẩn)").grid(row=2, column=0, sticky="w")
    key = ttk.Entry(frame, show="•", width=34)
    key.grid(row=2, column=1, padx=8, pady=6)
    ttk.Label(frame, text="Số lượt tối đa").grid(row=3, column=0, sticky="w")
    limit = ttk.Entry(frame, width=34)
    limit.insert(0, "5")
    limit.grid(row=3, column=1, padx=8, pady=6)
    ttk.Label(frame, text="Nghỉ giữa hai lượt (giây)").grid(row=4, column=0, sticky="w")
    delay = ttk.Entry(frame, width=34)
    delay.insert(0, "2")
    delay.grid(row=4, column=1, padx=8, pady=6)
    ttk.Label(
        frame,
        text="Chỉ gửi địa chỉ và khóa đến apis.wemap.asia qua HTTPS.\nKhóa chỉ ở trong bộ nhớ khi chạy. Kết quả lưu trên máy.\nChọn số lượt theo hạn mức, phí và quyền lưu dữ liệu của gói.",
    ).grid(sticky="w", columnspan=2, pady=8)
    message = ttk.Label(frame, text="", foreground="#b42318")
    message.grid(sticky="w", columnspan=2)
    result = []

    def submit():
        value = key.get().strip()
        try:
            n = int(limit.get())
            seconds = float(delay.get().replace(",", "."))
            if not 1 <= n <= 100000 or not 1 <= seconds <= 3600 or not math.isfinite(seconds):
                raise ValueError
        except ValueError:
            message.configure(text="Chọn 1–100.000 lượt và khoảng nghỉ từ 1 tới 3.600 giây.")
            return
        if not value or not value.isascii() or any(c.isspace() for c in value):
            message.configure(text="Kiểm tra khóa WeMap, không dán URL hoặc dấu cách.")
            return
        result.append((value, n, seconds))
        key.delete(0, "end")
        window.destroy()

    actions = ttk.Frame(frame)
    actions.grid(columnspan=2, sticky="e", pady=6)
    ttk.Button(actions, text="Hủy", command=window.destroy).pack(side="left", padx=6)
    ttk.Button(actions, text="Bắt đầu", command=submit).pack(side="left")
    window.bind("<Return>", lambda _: submit())
    window.after(150, key.focus_force)
    window.mainloop()
    return result.pop() if result else None


def snapshot(db):
    sites, queries = geo.data(INPUT)
    known = {r[0] for r in db.execute("SELECT k FROM cache")}
    return sites, [(k, q) for k, q in queries.items() if k not in known]


def report(db, sites, state, attempts, limit, reason="", *, export=False):
    if export:
        geo.export(db, sites, Counter(k for _, k, _, _ in sites if k))
    cached, matched = db.execute(
        """SELECT count(*),count(*) FILTER (WHERE matches<>'[]') FROM cache"""
    ).fetchone()
    atomic_status(
        STATUS,
        dict(
            usage_tracking=True,
            last_observation=geo.usage.latest(db),
            state=state,
            reason=reason,
            attempts=attempts,
            limit=limit,
            addresses_cached=cached,
            addresses_with_candidates=matched,
            sites_seen=len(sites),
        ),
    )


def more_input():
    try:
        path = Path("crawl_status.json")
        state = json.loads(path.read_text("utf8"))
        return state["state"] in {"collecting", "retrying"} and time.time() - path.stat().st_mtime < 900
    except (OSError, ValueError, KeyError):
        return False


def work(db, token, limit, delay, *, send=None, wait=time.sleep):
    if not 1 <= limit <= 100000 or not math.isfinite(delay) or delay < 1:
        raise ValueError("Invalid budget")
    attempts = 0

    def started():
        nonlocal attempts
        attempts += 1

    bounds = geo.boxes()
    while True:
        sites, pending = snapshot(db)
        report(db, sites, "processing", attempts, limit, export=True)
        if Path("pause-wemap").exists():
            report(db, sites, "paused", attempts, limit)
            return
        if not pending and INPUT.name == "danh_ba.csv" and more_input():
            report(db, sites, "waiting_for_listing", attempts, limit)
            wait(30)
            continue
        if not pending:
            report(db, sites, "queue_empty", attempts, limit)
            return
        for item in pending[:25]:
            if Path("pause-wemap").exists():
                report(db, sites, "paused", attempts, limit, export=True)
                return
            if attempts:
                wait(delay)
            if Path("pause-wemap").exists():
                report(db, sites, "paused", attempts, limit, export=True)
                return
            before = attempts
            if not geo.lookup(db, [item], 1, delay, token, bounds, send=send, on_attempt=started):
                last = geo.usage.latest(db) or {}
                code = last.get("http_status")
                if attempts == before:
                    reason = "retry_after_hold"
                elif code and code >= 400:
                    reason = f"HTTP {code}"
                elif last.get("remaining") == 0:
                    reason = "provider_window_exhausted"
                else:
                    reason = "check_limits_or_network"
                report(db, sites, "stopped", attempts, limit, reason, export=True)
                return
            if attempts >= limit:
                report(db, sites, "limit_reached", attempts, limit, export=True)
                return
            report(db, sites, "processing", attempts, limit, export=attempts % 5 == 0 and len(sites) < 1000)


def main():
    global INPUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--local-form", action="store_true", help="Use a single-use IPv4 loopback form instead of Tk"
    )
    parser.add_argument(
        "--selection", type=Path, help="Only submit the selected CSV. Do not follow the active directory."
    )
    args = parser.parse_args()
    if args.selection:
        INPUT = args.selection
    with single_writer("wemap-lock.sqlite"), contextlib.closing(geo.database()) as db:
        geo.usage.archive_legacy(db)
        sites, pending = snapshot(db)
        if not pending and (args.selection or not more_input()):
            report(db, sites, "queue_empty", 0, 0, export=True)
            return
        report(db, sites, "waiting_for_key", 0, 0, export=True)
        if args.local_form:
            from local_prompt import prompt as local_prompt

            choice = local_prompt(len(pending))
        else:
            choice = prompt(len(pending))
        if not choice:
            report(db, sites, "cancelled", 0, 0)
            return
        work(db, *choice)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # Redact transport errors, including request URLs.
        atomic_status(STATUS, dict(state="stopped", reason=type(exc).__name__))
        raise SystemExit(1) from None
