import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.infraestructura.base_datos.conexion import Base


class DetalleLiquidacionModelo(Base):
    __tablename__ = "detalles_liquidacion"

    __table_args__ = (
        UniqueConstraint(
            "liquidacion_id",
            "numero_segmento",
            name="uq_detalle_liquidacion_numero",
        ),
        CheckConstraint(
            "segundos_cobrados > 0",
            name="ck_detalle_liquidacion_segundos_positivos",
        ),
        CheckConstraint(
            "tarifa_periodo >= 0",
            name="ck_detalle_liquidacion_tarifa_no_negativa",
        ),
        CheckConstraint(
            "valor_segmento >= 0",
            name="ck_detalle_liquidacion_valor_no_negativo",
        ),
        Index(
            "ix_detalles_liquidacion_liquidacion_id",
            "liquidacion_id",
        ),
        CheckConstraint(
            "fecha_hora_fin > fecha_hora_inicio",
            name="ck_detalle_liquidacion_fechas_validas",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    liquidacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("liquidaciones.id", ondelete="CASCADE"),
        nullable=False,
    )

    numero_segmento: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    tarifa_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tarifas.id", ondelete="RESTRICT"),
        nullable=False,
    )

    version_tarifa: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    tarifa_aplicada: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    franja_horaria: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    fecha_hora_inicio: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    fecha_hora_fin: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    tarifa_periodo: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    segundos_cobrados: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    valor_segmento: Mapped[Decimal] = mapped_column(
        Numeric(18, 8),
        nullable=False,
    )
