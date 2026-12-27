"""SQL cho tài khoản, phiên, gói và lượt dùng."""

from datetime import datetime

from psycopg import Connection

from app.db.session import Row, query, query_one, transaction

TODAY = "(now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date"


def create_user(email: str, password_hash: str, policy_version: str) -> Row | None:
    """None nếu email đã có tài khoản."""
    return query_one(
        """INSERT INTO users(email, password_hash, consent_at, policy_version) VALUES (%s, %s, now(), %s)
           ON CONFLICT (email) DO NOTHING RETURNING id, email, created_at""",
        (email, password_hash, policy_version),
    )


def find_user(email: str) -> Row | None:
    return query_one("SELECT id, email, password_hash, created_at FROM users WHERE email=%s", (email,))


def create_session(token_hash: str, user_id: int, days: int) -> datetime:
    query("DELETE FROM user_sessions WHERE user_id=%s AND expires_at <= now() RETURNING 1", (user_id,))
    row = query_one(
        """INSERT INTO user_sessions(token_hash, user_id, expires_at)
           VALUES (%s, %s, now() + make_interval(days => %s)) RETURNING expires_at""",
        (token_hash, user_id, days),
    )
    assert row is not None
    return row["expires_at"]


def session_user(token_hash: str) -> Row | None:
    return query_one(
        """SELECT u.id, u.email, u.created_at FROM user_sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token_hash=%s AND s.expires_at > now()""",
        (token_hash,),
    )


def delete_session(token_hash: str) -> None:
    query("DELETE FROM user_sessions WHERE token_hash=%s RETURNING 1", (token_hash,))


def set_password(user_id: int, password_hash: str, keep_token_hash: str) -> None:
    """Đổi mật khẩu và đăng xuất mọi thiết bị khác."""
    with transaction() as conn:
        conn.execute("UPDATE users SET password_hash=%s WHERE id=%s", (password_hash, user_id))
        conn.execute(
            "DELETE FROM user_sessions WHERE user_id=%s AND token_hash <> %s", (user_id, keep_token_hash)
        )


def delete_user(user_id: int, attempt_keys: list[str]) -> None:
    """Xóa hẳn. Phiên, gói, lượt dùng, đơn và dự án bị xóa theo khóa ngoại ON DELETE CASCADE."""
    with transaction() as conn:
        conn.execute("DELETE FROM auth_attempts WHERE key = ANY(%s)", (attempt_keys,))
        conn.execute("DELETE FROM users WHERE id=%s", (user_id,))


def active_subscription(user_id: int) -> Row | None:
    """Gói cao nhất đang hiệu lực; ends_at là ngày hết hạn cuối cùng của các kỳ nối nhau."""
    return query_one(
        """SELECT s.plan, (SELECT max(n.ends_at) FROM subscriptions n
                           WHERE n.user_id = s.user_id AND n.plan = s.plan) AS ends_at
           FROM subscriptions s
           WHERE s.user_id=%s AND s.starts_at <= now() AND s.ends_at > now()
           ORDER BY (s.plan = 'business') DESC LIMIT 1""",
        (user_id,),
    )


def subscriptions(user_id: int) -> list[Row]:
    return query(
        """SELECT plan, source, starts_at, ends_at FROM subscriptions
           WHERE user_id=%s ORDER BY starts_at DESC, id DESC LIMIT 50""",
        (user_id,),
    )


def add_subscription(
    user_id: int, plan: str, days: int, source: str, conn: Connection[Row] | None = None
) -> Row:
    """Gia hạn nối tiếp kỳ còn lại của cùng gói, không làm mất ngày đã có."""
    if conn is None:
        with transaction() as own:
            return add_subscription(user_id, plan, days, source, own)
    # Khóa ở câu lệnh riêng: câu INSERT sau đó mới thấy kỳ vừa thêm bởi giao dịch chạy song song
    conn.execute("SELECT 1 FROM users WHERE id=%s FOR UPDATE", (user_id,))
    row = conn.execute(
        """INSERT INTO subscriptions(user_id, plan, source, starts_at, ends_at)
           SELECT %(user)s, %(plan)s, %(source)s, at, at + make_interval(days => %(days)s)
           FROM (SELECT greatest(now(), max(ends_at)) AS at FROM subscriptions
                 WHERE user_id=%(user)s AND plan=%(plan)s) AS begin
           RETURNING id, plan, source, starts_at, ends_at""",
        {"user": user_id, "plan": plan, "days": days, "source": source},
    ).fetchone()
    assert row is not None
    return row


def used_today(user_id: int, feature: str) -> int:
    row = query_one(
        f"SELECT used FROM feature_usage WHERE user_id=%s AND feature=%s AND day={TODAY}",
        (user_id, feature),
    )
    return int(row["used"]) if row else 0


def take_use(user_id: int, feature: str, limit: int) -> bool:
    """Trừ một lượt trong một câu lệnh nên hai yêu cầu đồng thời không vượt được hạn mức."""
    return (
        query_one(
            f"""INSERT INTO feature_usage AS u(user_id, feature, day, used) VALUES (%s, %s, {TODAY}, 1)
                ON CONFLICT (user_id, feature, day) DO UPDATE SET used = u.used + 1 WHERE u.used < %s
                RETURNING used""",
            (user_id, feature, limit),
        )
        is not None
    )


def return_use(user_id: int, feature: str) -> None:
    query(
        f"""UPDATE feature_usage SET used = used - 1
            WHERE user_id=%s AND feature=%s AND day={TODAY} AND used > 0 RETURNING 1""",
        (user_id, feature),
    )


def record_attempt(key: str, limit: int, minutes: int) -> bool:
    """Ghi một lần thử. False nếu khóa này đã đủ số lần trong khoảng thời gian."""
    query("DELETE FROM auth_attempts WHERE at < now() - interval '1 day' RETURNING 1")
    return (
        query_one(
            """INSERT INTO auth_attempts(key) SELECT %(key)s
               WHERE (SELECT count(*) FROM auth_attempts
                      WHERE key=%(key)s AND at > now() - make_interval(mins => %(minutes)s)) < %(limit)s
               RETURNING id""",
            {"key": key, "minutes": minutes, "limit": limit},
        )
        is not None
    )


def clear_attempts(key: str) -> None:
    query("DELETE FROM auth_attempts WHERE key=%s RETURNING 1", (key,))
