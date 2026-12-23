"""Collect a bounded, resumable public registry supplement. Never edit map identities."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from company_map import before_ward, read_csv
from lay_danh_sach import INDEX, Portal, detail, now
from location_checks import LANE, historic_name


def candidates(directory):
    rows = [
        r
        for r in read_csv(directory)
        if not r["nganh"]
        and not r["ma_so"]
        and historic_name(r["dia_chi"]).startswith("phuong ")
        and LANE.search(before_ward(r["dia_chi"]))
    ]
    shared = Counter(r["dia_chi"] for r in rows)
    for r in sorted(rows, key=lambda r: (-shared[r["dia_chi"]], r["site_id"])):
        sid = r["site_id"]
        if re.fullmatch(r"HN-\d+", sid) and re.fullmatch(
            re.escape(INDEX) + r"/[\w-]+-" + sid[3:], r["nguon"]
        ):
            yield r


def collect(directory, output, cap):
    if not 1 <= cap <= 100:
        raise ValueError("Use 1 to 100 detail requests per batch")
    seen = json.loads(output.read_text("utf8")) if output.exists() else {}
    if not isinstance(seen, dict):
        raise TypeError("Invalid checkpoint")
    todo = [r for r in candidates(directory) if r["site_id"] not in seen][:cap]
    if not todo:
        return
    client = Portal()
    for row in todo:
        if (output.parent / "pause-crawl").exists():
            break
        code, _, industry, _ = detail(client.get(row["nguon"]))
        sid = row["site_id"]
        seen[sid] = {k: row[k] for k in ("ten", "dia_chi", "nguon")} | {
            "registration": code if re.fullmatch(r"\d{10}(?:-?\d{3})?", code) else "",
            "industry": industry[:500],
            "collected": now(),
        }
        tmp = output.with_name(output.name + ".part")
        with tmp.open("x", encoding="utf8") as stream:
            json.dump(seen, stream, ensure_ascii=False)
        tmp.replace(output)
        if len(seen) % 10 == 0:
            print("Checked", len(seen), flush=True)
    print("With industry", sum(bool(x["industry"]) for x in seen.values()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--cap", type=int, required=True)
    args = p.parse_args()
    collect(args.directory, args.output, args.cap)
