"""Vincular pagos y órdenes de Mercado Pago a liquidaciones."""

import sqlalchemy as sa
from alembic import op

revision = "a91fc8d72eb4"
down_revision = "ba74120379a0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for tabla, restriccion in (
        ("pagos", "ck_pago_cobro_o_liquidacion"),
        ("ordenes_mercado_pago", "ck_orden_mp_cobro_o_liquidacion"),
    ):
        op.add_column(tabla, sa.Column("liquidacion_id", sa.Uuid(), nullable=True))
        op.create_foreign_key(
            f"fk_{tabla}_liquidacion",
            tabla,
            "liquidaciones",
            ["liquidacion_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        op.alter_column(tabla, "cobro_id", nullable=True)
        op.create_check_constraint(
            restriccion,
            tabla,
            "(cobro_id IS NULL) <> (liquidacion_id IS NULL)",
        )

    op.create_unique_constraint("uq_pago_liquidacion", "pagos", ["liquidacion_id"])
    op.create_index("ix_orden_mp_liquidacion_id", "ordenes_mercado_pago", ["liquidacion_id"])


def downgrade() -> None:
    op.drop_index("ix_orden_mp_liquidacion_id", table_name="ordenes_mercado_pago")
    op.drop_constraint("uq_pago_liquidacion", "pagos", type_="unique")

    for tabla, restriccion in (
        ("pagos", "ck_pago_cobro_o_liquidacion"),
        ("ordenes_mercado_pago", "ck_orden_mp_cobro_o_liquidacion"),
    ):
        op.alter_column(tabla, "cobro_id", nullable=False)
        op.drop_constraint(restriccion, tabla, type_="check")
        op.drop_constraint(f"fk_{tabla}_liquidacion", tabla, type_="foreignkey")
        op.drop_column(tabla, "liquidacion_id")
