"""Đơn thanh toán VNPay (môi trường thử nghiệm)."""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Giá và số ngày chép vào đơn: đổi bảng giá sau này không làm sai đơn cũ.
    # Không lưu trạng thái "hết hạn": đơn chờ quá expires_at được hiện là hết hạn, IPN đến muộn vẫn ghi nhận được
    op.execute("""CREATE TABLE payments(
        id bigserial PRIMARY KEY,
        ref text NOT NULL UNIQUE,
        user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        plan text NOT NULL CHECK (plan IN ('pro','business')),
        days int NOT NULL CHECK (days > 0),
        amount_vnd bigint NOT NULL CHECK (amount_vnd > 0),
        status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','paid','failed')),
        response_code text,
        transaction_no text,
        bank_code text,
        subscription_id bigint UNIQUE REFERENCES subscriptions(id) ON DELETE SET NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        expires_at timestamptz NOT NULL,
        paid_at timestamptz,
        CHECK ((status = 'paid') = (paid_at IS NOT NULL))
    )""")
    op.execute("CREATE INDEX payments_user_idx ON payments(user_id, created_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE payments")
