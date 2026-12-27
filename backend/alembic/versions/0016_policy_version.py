"""Phiên bản điều khoản và chính sách mà người dùng đã đồng ý khi đăng ký."""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Để trống với tài khoản tạo trước khi có trang chính sách: không ghi thay người dùng điều họ chưa đồng ý
    op.execute("ALTER TABLE users ADD COLUMN policy_version text")


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP COLUMN policy_version")
