from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modulos.cobros.infraestructura.cobro_modelo import CobroModelo
from app.modulos.estancias.infraestructura.estancia_modelo import EstanciaModelo
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import LiquidacionModelo
from app.modulos.pagos.infraestructura.pago_modelo import PagoModelo
from app.modulos.sedes.infraestructura.sede_modelo import SedeModelo
from app.modulos.tarifas.dominio.franja_horaria import calcular_dia_operativo
from app.modulos.vehiculos.dominio.vehiculo import normalizar_placa


class ValidarReingreso:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def buscar_liquidacion_pagada(
        self, placa: str, sede: SedeModelo, dia_operativo: date, hasta: datetime
    ) -> LiquidacionModelo | None:
        inicio = datetime.combine(
            dia_operativo, sede.inicio_dia_operativo, ZoneInfo(sede.zona_horaria)
        )
        return (
            self.sesion.query(LiquidacionModelo)
            .join(EstanciaModelo, EstanciaModelo.id == LiquidacionModelo.estancia_id)
            .join(PagoModelo, PagoModelo.liquidacion_id == LiquidacionModelo.id)
            .filter(
                EstanciaModelo.placa == placa,
                EstanciaModelo.sede_id == sede.id,
                EstanciaModelo.estado == "SALIO",
                EstanciaModelo.fecha_hora_entrada >= inicio,
                EstanciaModelo.fecha_hora_salida <= hasta,
                LiquidacionModelo.estado == "PAGADA",
            )
            .order_by(EstanciaModelo.fecha_hora_salida.desc())
            .first()
        )

    def ejecutar(
        self,
        placa: str,
        sede_id: UUID,
    ) -> dict:

        placa_normalizada = normalizar_placa(placa)

        sede = self.sesion.get(SedeModelo, sede_id)

        if sede is None:
            raise ValueError("La sede no existe.")

        zona_horaria = ZoneInfo(sede.zona_horaria)

        ahora = datetime.now(zona_horaria)

        dia_operativo = calcular_dia_operativo(ahora, sede.zona_horaria, sede.inicio_dia_operativo)

        cobro = (
            self.sesion.query(CobroModelo)
            .filter(
                CobroModelo.placa == placa_normalizada,
                CobroModelo.sede_id == sede_id,
                CobroModelo.dia_operativo == dia_operativo,
            )
            .first()
        )

        if cobro is None:
            return {
                "autorizado": False,
                "placa": placa_normalizada,
                "sede_id": sede_id,
                "dia_operativo": dia_operativo,
                "motivo": "No existe un cobro vigente para este vehículo.",
                "cobro_id": None,
            }

        pago = (
            self.sesion.query(PagoModelo)
            .filter(
                PagoModelo.cobro_id == cobro.id,
            )
            .first()
        )

        if (
            pago is None
            and self.buscar_liquidacion_pagada(placa_normalizada, sede, dia_operativo, ahora)
            is None
        ):
            return {
                "autorizado": False,
                "placa": placa_normalizada,
                "sede_id": sede_id,
                "dia_operativo": dia_operativo,
                "motivo": "El cobro del día operativo está pendiente de pago.",
                "cobro_id": cobro.id,
            }

        return {
            "autorizado": True,
            "placa": placa_normalizada,
            "sede_id": sede_id,
            "dia_operativo": dia_operativo,
            "motivo": "Reingreso autorizado. El cobro del día operativo ya está pagado.",
            "cobro_id": cobro.id,
        }
