"""Tài khoản, phiên đăng nhập, gói dịch vụ và lượt dùng theo ngày."""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE users(
        id bigserial PRIMARY KEY,
        email text NOT NULL UNIQUE CHECK (email = lower(email) AND length(email) <= 254),
        password_hash text NOT NULL,
        consent_at timestamptz NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    # Chỉ lưu SHA-256 của mã phiên: lộ database cũng không đăng nhập thay người dùng được
    op.execute("""CREATE TABLE user_sessions(
        token_hash text PRIMARY KEY,
        user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at timestamptz NOT NULL DEFAULT now(),
        expires_at timestamptz NOT NULL
    )""")
    op.execute("CREATE INDEX user_sessions_user_idx ON user_sessions(user_id)")
    op.execute("""CREATE TABLE subscriptions(
        id bigserial PRIMARY KEY,
        user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        plan text NOT NULL CHECK (plan IN ('pro','business')),
        source text NOT NULL CHECK (source IN ('grant','payment')),
        starts_at timestamptz NOT NULL,
        ends_at timestamptz NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        CHECK (ends_at > starts_at)
    )""")
    op.execute("CREATE INDEX subscriptions_user_idx ON subscriptions(user_id, ends_at)")
    op.execute("""CREATE TABLE feature_usage(
        user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        feature text NOT NULL,
        day date NOT NULL,
        used int NOT NULL CHECK (used >= 0),
        PRIMARY KEY (user_id, feature, day)
    )""")
    # Đếm lần thử trong database: nhiều phiên bản backend chạy song song vẫn dùng chung một bộ đếm
    op.execute("""CREATE TABLE auth_attempts(
        id bigserial PRIMARY KEY,
        key text NOT NULL,
        at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX auth_attempts_key_idx ON auth_attempts(key, at)")


def downgrade() -> None:
    op.execute("DROP TABLE auth_attempts")
    op.execute("DROP TABLE feature_usage")
    op.execute("DROP TABLE subscriptions")
    op.execute("DROP TABLE user_sessions")
    op.execute("DROP TABLE users")
