"""Cấp gói cho một tài khoản đã đăng ký, dùng khi demo hoặc hỗ trợ khách.

python -m pipelines.grant_plan ban@example.com --plan pro --days 30
"""

import argparse
import sys
from datetime import timedelta, timezone

from app.db.session import close_pool
from app.repositories import accounts as repo


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description="Cấp hoặc gia hạn gói dịch vụ")
    ap.add_argument("email")
    ap.add_argument("--plan", choices=("pro", "business"), default="pro")
    ap.add_argument("--days", type=int, default=30, choices=range(1, 367), metavar="1-366")
    args = ap.parse_args()
    try:
        user = repo.find_user(args.email.strip().lower())
        if not user:
            sys.exit("Không có tài khoản với email này.")
        row = repo.add_subscription(user["id"], args.plan, args.days, "grant")
        end = row["ends_at"].astimezone(timezone(timedelta(hours=7)))
        print(f"Đã cấp gói {row['plan']} đến {end:%d/%m/%Y}.")
    finally:
        close_pool()


if __name__ == "__main__":
    main()
