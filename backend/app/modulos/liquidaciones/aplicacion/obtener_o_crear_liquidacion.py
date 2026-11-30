from collections.abc import Callable
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.modulos.accesos.aplicacion.validar_reingreso import ValidarReingreso
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import (
    LiquidacionModelo,
)
from app.modulos.liquidaciones.infraestructura.liquidacion_repositorio_sqlalchemy import (
    LiquidacionRepositorioSQLAlchemy,
)
from app.modulos.sedes.infraestructura.sede_modelo import SedeModelo
from app.modulos.tarifas.aplicacion.calcular_costo_estancia import (
    CalcularCostoEstancia,
)
from app.modulos.tarifas.dominio.franja_horaria import calcular_dia_operativo
from app.modulos.tarifas.infraestructura.tarifa_repositorio_sqlalchemy import (
    TarifaRepositorioSQLAlchemy,
)


class ObtenerOCrearLiquidacion:
    """
    Obtiene una liquidación existente o crea una nueva.

    La primera consulta calcula y congela el valor.
    Las consultas posteriores reutilizan la liquidación existente.
    """

    def __init__(
        self,
        sesion: Session,
        reloj: Callable[[str], datetime] | None = None,
    ):
        self.sesion = sesion

        self.repositorio = LiquidacionRepositorioSQLAlchemy(sesion)

        self.calculador = CalcularCostoEstancia(TarifaRepositorioSQLAlchemy(sesion))

        self.reloj = reloj or (lambda zona_horaria: datetime.now(ZoneInfo(zona_horaria)))

    def ejecutar(self, estancia_id: UUID) -> LiquidacionModelo:
        """
        Obtiene la liquidación congelada o genera una nueva.
        """

        try:
            # 1. Bloquear la estancia y comprobar que siga activa.
            estancia = self.repositorio.bloquear_estancia(estancia_id)

            if estancia is None:
                raise ValueError("No existe una estancia activa para generar la liquidación.")

            # 2. Buscar una liquidación previamente generada.
            liquidacion_existente = self.repositorio.buscar_por_estancia_activa(estancia.id)

            if liquidacion_existente is not None:
                self.sesion.commit()
                return liquidacion_existente

            # 3. Obtener la sede.
            sede = self.sesion.get(SedeModelo, estancia.sede_id)

            if sede is None:
                raise ValueError("No se encontró la sede asociada a la estancia.")

            # 4. Obtener la fecha y hora de corte.
            fecha_hora_corte = self.reloj(sede.zona_horaria)

            if fecha_hora_corte.tzinfo is None or fecha_hora_corte.utcoffset() is None:
                raise ValueError("La fecha de corte debe incluir información de zona horaria.")

            dia_operativo = calcular_dia_operativo(
                fecha_hora_corte, sede.zona_horaria, sede.inicio_dia_operativo
            )
            pase = ValidarReingreso(self.sesion).buscar_liquidacion_pagada(
                estancia.placa, sede, dia_operativo, estancia.fecha_hora_entrada
            )
            if pase is not None:
                self.sesion.commit()
                return pase

            # 5. Calcular el costo proporcional de la estancia.
            resultado = self.calculador.ejecutar(
                sede_id=estancia.sede_id,
                tipo_vehiculo=estancia.tipo_vehiculo,
                fecha_hora_entrada=estancia.fecha_hora_entrada,
                fecha_hora_corte=fecha_hora_corte,
                zona_horaria=sede.zona_horaria,
            )

            # 6. Guardar la liquidación y sus detalles.
            liquidacion = self.repositorio.guardar(
                estancia_id=estancia.id,
                resultado=resultado,
            )

            # 7. Confirmar la transacción.
            self.sesion.commit()

            return liquidacion

        except Exception:
            self.sesion.rollback()
            raise
