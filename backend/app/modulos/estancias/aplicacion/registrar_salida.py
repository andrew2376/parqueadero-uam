from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from app.modulos.accesos.aplicacion.validar_reingreso import ValidarReingreso
from app.modulos.cobros.infraestructura.cobro_modelo import CobroModelo
from app.modulos.estancias.dominio.estancia_repositorio import EstanciaRepositorio
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import (
    LiquidacionModelo,
)
from app.modulos.pagos.infraestructura.pago_modelo import PagoModelo
from app.modulos.sedes.infraestructura.sede_modelo import SedeModelo
from app.modulos.tarifas.dominio.franja_horaria import calcular_dia_operativo
from app.modulos.vehiculos.dominio.vehiculo import normalizar_placa


class RegistrarSalida:
    def __init__(self, repositorio: EstanciaRepositorio, sesion):
        self.repositorio = repositorio
        self.sesion = sesion

    def ejecutar(self, placa: str, sede_id: UUID) -> dict:
        placa_normalizada = normalizar_placa(placa)

        # 1. Buscar la estancia activa.
        estancia = self.repositorio.buscar_activa_por_placa(
            placa_normalizada,
            sede_id,
        )

        if estancia is None:
            return {
                "autorizado": False,
                "decision_barrera": "DENEGAR",
                "placa": placa_normalizada,
                "sede_id": sede_id,
                "motivo": "No existe una estancia activa para este vehículo.",
            }

        # 2. Consultar la sede.
        sede = self.sesion.get(SedeModelo, sede_id)

        if sede is None:
            return {
                "autorizado": False,
                "decision_barrera": "DENEGAR",
                "placa": placa_normalizada,
                "sede_id": sede_id,
                "motivo": "La sede no existe.",
            }

        zona_horaria = ZoneInfo(sede.zona_horaria)
        ahora = datetime.now(zona_horaria)

        # 3. Buscar la liquidación más reciente de la estancia.
        liquidacion = (
            self.sesion.query(LiquidacionModelo)
            .filter(
                LiquidacionModelo.estancia_id == estancia.id,
            )
            .order_by(
                LiquidacionModelo.fecha_hora_creacion.desc(),
            )
            .first()
        )

        cobro_id = None
        liquidacion_id = None

        if liquidacion is not None:
            # 4. Autorizar según el estado de la liquidación.
            liquidacion_id = liquidacion.id

            if liquidacion.estado == "PENDIENTE":
                return {
                    "autorizado": False,
                    "decision_barrera": "DENEGAR",
                    "placa": placa_normalizada,
                    "sede_id": sede_id,
                    "estancia_id": estancia.id,
                    "liquidacion_id": liquidacion.id,
                    "valor_pendiente": liquidacion.valor_total,
                    "estado_liquidacion": liquidacion.estado,
                    "motivo": "La liquidación está pendiente de pago.",
                }

            if liquidacion.estado == "CANCELADA":
                return {
                    "autorizado": False,
                    "decision_barrera": "DENEGAR",
                    "placa": placa_normalizada,
                    "sede_id": sede_id,
                    "estancia_id": estancia.id,
                    "liquidacion_id": liquidacion.id,
                    "estado_liquidacion": liquidacion.estado,
                    "motivo": "La liquidación fue cancelada. Debe generarse una nueva liquidación desde Caja.",
                }

            if liquidacion.estado == "VENCIDA":
                return {
                    "autorizado": False,
                    "decision_barrera": "DENEGAR",
                    "placa": placa_normalizada,
                    "sede_id": sede_id,
                    "estancia_id": estancia.id,
                    "liquidacion_id": liquidacion.id,
                    "estado_liquidacion": liquidacion.estado,
                    "motivo": "La liquidación está vencida. Debe generarse una nueva liquidación desde Caja.",
                }

            if liquidacion.estado not in ("PAGADA", "SIN_CARGO"):
                return {
                    "autorizado": False,
                    "decision_barrera": "DENEGAR",
                    "placa": placa_normalizada,
                    "sede_id": sede_id,
                    "estancia_id": estancia.id,
                    "liquidacion_id": liquidacion.id,
                    "estado_liquidacion": liquidacion.estado,
                    "motivo": "El estado de la liquidación no permite autorizar la salida.",
                }

            # PAGADA y SIN_CARGO permiten continuar.

        else:
            # 5. Compatibilidad con estancias del sistema anterior.
            dia_operativo = calcular_dia_operativo(
                fecha_hora=ahora,
                zona_horaria=sede.zona_horaria,
                inicio_dia_operativo=sede.inicio_dia_operativo,
            )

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
                    "decision_barrera": "DENEGAR",
                    "placa": placa_normalizada,
                    "sede_id": sede_id,
                    "dia_operativo": dia_operativo,
                    "estancia_id": estancia.id,
                    "motivo": "No existe una liquidación ni un cobro vigente para este vehículo.",
                }

            pago = (
                self.sesion.query(PagoModelo)
                .filter(
                    PagoModelo.cobro_id == cobro.id,
                )
                .first()
            )

            if pago is None:
                liquidacion = ValidarReingreso(self.sesion).buscar_liquidacion_pagada(
                    placa_normalizada, sede, dia_operativo, estancia.fecha_hora_entrada
                )
                if liquidacion is None:
                    return {
                        "autorizado": False,
                        "decision_barrera": "DENEGAR",
                        "placa": placa_normalizada,
                        "sede_id": sede_id,
                        "dia_operativo": dia_operativo,
                        "estancia_id": estancia.id,
                        "cobro_id": cobro.id,
                        "motivo": "El cobro del día operativo está pendiente de pago.",
                    }
                liquidacion_id = liquidacion.id

            cobro_id = cobro.id

        # 6. Registrar la salida.
        salida_registrada = self.repositorio.registrar_salida(
            estancia.id,
            ahora,
        )

        if not salida_registrada:
            return {
                "autorizado": False,
                "decision_barrera": "DENEGAR",
                "placa": placa_normalizada,
                "sede_id": sede_id,
                "estancia_id": estancia.id,
                "liquidacion_id": liquidacion_id,
                "cobro_id": cobro_id,
                "motivo": "La estancia ya fue cerrada o no pudo registrarse la salida.",
            }

        # 7. Autorizar la barrera.
        return {
            "autorizado": True,
            "decision_barrera": "AUTORIZAR",
            "placa": placa_normalizada,
            "sede_id": sede_id,
            "estancia_id": estancia.id,
            "liquidacion_id": liquidacion_id,
            "cobro_id": cobro_id,
            "fecha_hora_salida": ahora,
            "motivo": (
                "Salida autorizada. Liquidación pagada."
                if liquidacion_id is not None and liquidacion.estado == "PAGADA"
                else (
                    "Salida autorizada. Estancia sin cargo."
                    if liquidacion_id is not None
                    else "Salida autorizada. Cobro anterior pagado."
                )
            ),
        }
