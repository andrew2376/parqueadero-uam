
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class PagoEfectivoCrear(BaseModel):
    cobro_id: UUID | None = None
    liquidacion_id: UUID | None = None

    clave_idempotencia: str = Field(
        min_length=1,
        max_length=100,
    )

    valor: Decimal = Field(
        gt=0,
        decimal_places=2,
    )

    @model_validator(mode="after")
    def validar_origen_pago(self):
        if (self.cobro_id is None) == (self.liquidacion_id is None):
            raise ValueError(
                "Debe indicar exactamente un cobro o una liquidación."
            )
        return self


class PagoRespuesta(BaseModel):
    id: UUID
    cobro_id: UUID | None = None
    liquidacion_id: UUID | None = None
    medio_pago: str
    valor: Decimal
    fecha_hora_pago: datetime
    clave_idempotencia: str


class CobroConsultaRespuesta(BaseModel):
    cobro_id: UUID
    sede_id: UUID
    sede_nombre: str
    placa: str
    dia_operativo: date
    tarifa_aplicada: str
    valor_tarifa: Decimal
    pagado: bool
    pago_id: UUID | None = None
    fecha_hora_pago: datetime | None = None
    vehiculo_dentro: bool


class LiquidacionConsultaRespuesta(BaseModel):
    estancia_id: UUID
    liquidacion_id: UUID
    sede_id: UUID
    sede_nombre: str
    placa: str
    fecha_hora_entrada: datetime
    fecha_hora_corte: datetime
    valor_total: Decimal
    estado_liquidacion: str
    requiere_pago: bool
    sin_cargo: bool
    pagado: bool
    pago_id: UUID | None = None
    fecha_hora_pago: datetime | None = None
    vehiculo_dentro: bool


class OrdenMercadoPagoCrear(BaseModel):
    cobro_id: UUID | None = None
    liquidacion_id: UUID | None = None

    email: str = Field(
        min_length=5,
        max_length=254,
    )

    clave_idempotencia: str = Field(
        min_length=1,
        max_length=100,
    )

    @model_validator(mode="after")
    def validar_origen_orden(self):
        if (self.cobro_id is None) == (self.liquidacion_id is None):
            raise ValueError(
                "Debe indicar exactamente un cobro o una liquidación."
            )
        return self


class OrdenMercadoPagoRespuesta(BaseModel):
    orden_id: UUID
    cobro_id: UUID | None = None
    liquidacion_id: UUID | None = None
    estado: str
    valor: Decimal
    moneda: str
    checkout_url: str | None = None
    external_reference: str
