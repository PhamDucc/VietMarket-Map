"""Dự án người dùng lưu: phương án trên bản đồ, so sánh mặt bằng, ô lưới Cầu Giấy."""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # content chỉ giữ lựa chọn của người dùng, không giữ kết quả tính: mở lại thì tính trên dữ liệu hiện tại.
    # Backend kiểm tra cấu trúc theo app/schemas/project.py trước khi ghi
    op.execute("""CREATE TABLE projects(
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
        content jsonb NOT NULL CHECK (content->>'kind' IN ('map','sites','grid')),
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX projects_user_idx ON projects(user_id, updated_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE projects")
