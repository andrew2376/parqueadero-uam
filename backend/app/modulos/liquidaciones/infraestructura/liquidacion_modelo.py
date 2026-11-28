import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.infraestructura.base_datos.conexion import Base


class LiquidacionModelo(Base):
    __tablename__ = "liquidaciones"

    __table_args__ = (
        CheckConstraint(
            "valor_total >= 0",
            name="ck_liquidacion_valor_no_negativo",
        ),
        CheckConstraint(
            "estado IN ('PENDIENTE', 'PAGADA', 'SIN_CARGO', 'CANCELADA', 'VENCIDA')",
            name="ck_liquidacion_estado_valido",
        ),
        Index(
            "uq_liquidacion_estancia_activa",
            "estancia_id",
            unique=True,
            postgresql_where=text(
                "estado IN ('PENDIENTE', 'PAGADA', 'SIN_CARGO')"
            ),
            sqlite_where=text(
                "estado IN ('PENDIENTE', 'PAGADA', 'SIN_CARGO')"
            ),
        ),
        Index(
            "ix_liquidaciones_estancia_id",
            "estancia_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    estancia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("estancias.id", ondelete="RESTRICT"),
        nullable=False,
    )

    fecha_hora_corte: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    valor_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    estado: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDIENTE",
    )

    fecha_hora_creacion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )