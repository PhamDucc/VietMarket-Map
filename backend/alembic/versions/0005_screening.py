"""Dated and comparable market indicators, signed off independently per layer."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE market_measurements (
        study text NOT NULL, geo_code text NOT NULL REFERENCES admin_units(geo_code),
        metric text NOT NULL CHECK(metric IN ('business','access','anchors','competition')),
        measured double precision NOT NULL CHECK(measured>=0 AND measured<'Infinity'::float8),
        collected_on date NOT NULL, source text NOT NULL, evidence text NOT NULL,
        PRIMARY KEY(study,geo_code,metric))""")


def downgrade() -> None:
    op.execute("DROP TABLE market_measurements")
