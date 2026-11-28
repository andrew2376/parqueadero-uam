
from uuid import UUID

from sqlalchemy.orm import Session

from app.modulos.estancias.infraestructura.estancia_modelo import EstanciaModelo
from app.modulos.liquidaciones.infraestructura.detalle_liquidacion_modelo import (
    DetalleLiquidacionModelo,
)
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import (
    LiquidacionModelo,
)
from app.modulos.tarifas.aplicacion.calcular_costo_estancia import (
    ResultadoCostoEstancia,
)


class LiquidacionRepositorioSQLAlchemy:
    """Persistencia de liquidaciones y sus detalles."""

    ESTADOS_ACTIVOS = ("PENDIENTE", "PAGADA", "SIN_CARGO")

    def __init__(self, sesion: Session):
        self.sesion = sesion

    def bloquear_estancia(self, estancia_id: UUID) -> EstanciaModelo | None:
        """
        Bloquea la estancia mientras se consulta o crea su liquidación.

        El bloqueo evita que dos solicitudes concurrentes generen
        liquidaciones diferentes para la misma estancia.
        """
        return (
            self.sesion.query(EstanciaModelo)
            .filter(
                EstanciaModelo.id == estancia_id,
                EstanciaModelo.estado == "DENTRO",
                EstanciaModelo.fecha_hora_salida.is_(None),
            )
            .with_for_update()
            .first()
        )

    def buscar_por_estancia_activa(
        self,
        estancia_id: UUID,
    ) -> LiquidacionModelo | None:
        """
        Busca una liquidación que todavía debe conservarse para la estancia.

        Incluye pendientes, pagadas y sin cargo. Las canceladas y vencidas
        no bloquean la creación de una nueva liquidación.
        """
        return (
            self.sesion.query(LiquidacionModelo)
            .filter(
                LiquidacionModelo.estancia_id == estancia_id,
                LiquidacionModelo.estado.in_(self.ESTADOS_ACTIVOS),
            )
            .first()
        )

    def buscar_por_id(
        self,
        liquidacion_id: UUID,
    ) -> LiquidacionModelo | None:
        """Busca una liquidación por su identificador."""
        return self.sesion.get(LiquidacionModelo, liquidacion_id)

    def guardar(
        self,
        estancia_id: UUID,
        resultado: ResultadoCostoEstancia,
    ) -> LiquidacionModelo:
        """
        Guarda la liquidación congelada y todos sus segmentos.

        No ejecuta commit: la transacción queda bajo el control
        del caso de uso que coordina la operación.
        """
        estado = (
            "SIN_CARGO"
            if resultado.valor_total == 0
            else "PENDIENTE"
        )

        liquidacion = LiquidacionModelo(
            estancia_id=estancia_id,
            fecha_hora_corte=resultado.fecha_hora_corte,
            valor_total=resultado.valor_total,
            estado=estado,
        )

        self.sesion.add(liquidacion)
        self.sesion.flush()

        detalles = [
            DetalleLiquidacionModelo(
                liquidacion_id=liquidacion.id,
                numero_segmento=numero,
                tarifa_id=segmento.tarifa_id,
                version_tarifa=segmento.version_tarifa,
                tarifa_aplicada=segmento.tarifa_aplicada,
                franja_horaria=segmento.franja_horaria.value,
                fecha_hora_inicio=segmento.fecha_hora_inicio,
                fecha_hora_fin=segmento.fecha_hora_fin,
                tarifa_periodo=segmento.tarifa_periodo,
                segundos_cobrados=segmento.segundos_cobrados,
                valor_segmento=segmento.valor_segmento,
            )
            for numero, segmento in enumerate(
                resultado.segmentos,
                start=1,
            )
        ]

        self.sesion.add_all(detalles)
        self.sesion.flush()

        return liquidacion
