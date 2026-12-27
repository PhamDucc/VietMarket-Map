"""SQL cho đơn thanh toán."""

from app.db.session import Row, query, query_one, transaction
from app.repositories.accounts import add_subscription

ORDER = """SELECT p.*, s.starts_at, s.ends_at,
                  CASE WHEN p.status = 'pending' AND p.expires_at <= now() THEN 'expired' ELSE p.status END AS state
           FROM payments p LEFT JOIN subscriptions s ON s.id = p.subscription_id"""


def create(ref: str, user_id: int, plan: str, days: int, amount_vnd: int, minutes: int) -> Row:
    row = query_one(
        """INSERT INTO payments(ref, user_id, plan, days, amount_vnd, expires_at)
           VALUES (%s, %s, %s, %s, %s, now() + make_interval(mins => %s)) RETURNING *""",
        (ref, user_id, plan, days, amount_vnd, minutes),
    )
    assert row is not None
    return row


def find(ref: str) -> Row | None:
    return query_one(f"{ORDER} WHERE p.ref=%s", (ref,))


def of_user(user_id: int) -> list[Row]:
    return query(f"{ORDER} WHERE p.user_id=%s ORDER BY p.created_at DESC, p.id DESC LIMIT 50", (user_id,))


def mark_paid(ref: str, code: str, transaction_no: str, bank_code: str) -> bool:
    """Ghi đơn đã trả và mở gói trong cùng một giao dịch. False nếu đơn đã được ghi trước đó.

    Đơn từng thất bại vẫn nhận được: khách đã trả tiền thì phải có gói.
    """
    with transaction() as conn:
        order = conn.execute(
            """UPDATE payments SET status='paid', paid_at=now(), response_code=%s, transaction_no=%s, bank_code=%s
               WHERE ref=%s AND status <> 'paid' RETURNING id, user_id, plan, days""",
            (code, transaction_no, bank_code, ref),
        ).fetchone()
        if not order:
            return False
        sub = add_subscription(order["user_id"], order["plan"], order["days"], "payment", conn)
        conn.execute("UPDATE payments SET subscription_id=%s WHERE id=%s", (sub["id"], order["id"]))
        return True


def mark_failed(ref: str, code: str) -> bool:
    return (
        query_one(
            "UPDATE payments SET status='failed', response_code=%s WHERE ref=%s AND status='pending' RETURNING id",
            (code, ref),
        )
        is not None
    )
