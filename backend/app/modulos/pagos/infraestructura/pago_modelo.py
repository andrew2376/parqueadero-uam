
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.infraestructura.base_datos.conexion import Base


class PagoModelo(Base):
    __tablename__ = "pagos"

    __table_args__ = (
        UniqueConstraint(
            "cobro_id",
            name="uq_pago_cobro",
        ),
        UniqueConstraint(
            "liquidacion_id",
            name="uq_pago_liquidacion",
        ),
        UniqueConstraint(
            "clave_idempotencia",
            name="uq_pago_clave_idempotencia",
        ),
        CheckConstraint(
            """
            (
                cobro_id IS NOT NULL
                AND liquidacion_id IS NULL
            )
            OR
            (
                cobro_id IS NULL
                AND liquidacion_id IS NOT NULL
            )
            """,
            name="ck_pago_cobro_o_liquidacion",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    cobro_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cobros.id", ondelete="RESTRICT"),
        nullable=True,
    )

    liquidacion_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("liquidaciones.id", ondelete="RESTRICT"),
        nullable=True,
    )

    medio_pago: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="EFECTIVO",
    )

    valor: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    fecha_hora_pago: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    clave_idempotencia: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
