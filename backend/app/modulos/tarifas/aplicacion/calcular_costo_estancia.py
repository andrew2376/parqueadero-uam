
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from app.modulos.tarifas.dominio.franja_horaria import (
    FranjaHoraria,
    determinar_franja_horaria,
)
from app.modulos.tarifas.dominio.tarifa_repositorio import TarifaRepositorio

SEGUNDOS_PERIODO_TARIFARIO = Decimal("43200")
CENTAVO = Decimal("0.01")


@dataclass(frozen=True)
class SegmentoCostoEstancia:
    """Detalle del costo generado durante un segmento de tiempo."""

    tarifa_id: UUID
    version_tarifa: int
    tarifa_aplicada: str
    franja_horaria: FranjaHoraria
    fecha_hora_inicio: datetime
    fecha_hora_fin: datetime
    tarifa_periodo: Decimal
    segundos_cobrados: int
    valor_segmento: Decimal


@dataclass(frozen=True)
class ResultadoCostoEstancia:
    """Resultado completo de la liquidación proporcional."""

    sede_id: UUID
    tipo_vehiculo: str
    fecha_hora_entrada: datetime
    fecha_hora_corte: datetime
    segmentos: tuple[SegmentoCostoEstancia, ...]
    valor_total: Decimal


class CalcularCostoEstancia:
    """
    Calcula el costo de una estancia usando tarifas proporcionales.

    Cada tarifa diurna o nocturna representa un período completo
    de 12 horas. El cálculo respeta los cambios de franja y las
    versiones históricas de las tarifas.
    """

    def __init__(self, repositorio: TarifaRepositorio):
        self.repositorio = repositorio

    def ejecutar(
        self,
        sede_id: UUID,
        tipo_vehiculo: str,
        fecha_hora_entrada: datetime,
        fecha_hora_corte: datetime,
        zona_horaria: str,
    ) -> ResultadoCostoEstancia:
        zona = ZoneInfo(zona_horaria)

        self._validar_fechas(
            fecha_hora_entrada,
            fecha_hora_corte,
        )

        entrada_local = fecha_hora_entrada.astimezone(zona)
        corte_local = fecha_hora_corte.astimezone(zona)

        if corte_local <= entrada_local:
            raise ValueError(
                "La fecha de corte debe ser posterior a la fecha de entrada."
            )

        tipo_normalizado = tipo_vehiculo.strip().upper()
        if tipo_normalizado not in {"CARRO", "MOTO"}:
            raise ValueError("El tipo de vehículo debe ser CARRO o MOTO.")

        segmentos: list[SegmentoCostoEstancia] = []
        cursor = entrada_local

        while cursor < corte_local:
            tarifa = self.repositorio.buscar_vigente(
                sede_id,
                tipo_normalizado,
                cursor,
            )

            if tarifa is None:
                raise ValueError(
                    "No existe una tarifa vigente para "
                    f"{tipo_normalizado} en {cursor.isoformat()}."
                )

            franja = determinar_franja_horaria(cursor, zona_horaria)

            siguiente_cambio_franja = self._siguiente_cambio_franja(
                cursor,
                zona,
            )

            limites = [
                corte_local,
                siguiente_cambio_franja,
            ]

            if tarifa.vigencia_hasta is not None:
                fin_vigencia_local = tarifa.vigencia_hasta.astimezone(zona)
                limites.append(fin_vigencia_local)

            fin_segmento = min(limites)

            if fin_segmento <= cursor:
                raise ValueError(
                    "No fue posible avanzar al siguiente segmento de tarifa."
                )

            segundos = int(
                (fin_segmento - cursor).total_seconds()
            )

            tarifa_periodo = tarifa.obtener_valor(franja)

            valor_segmento = (
                tarifa_periodo
                * Decimal(segundos)
                / SEGUNDOS_PERIODO_TARIFARIO
            )

            segmentos.append(
                SegmentoCostoEstancia(
                    tarifa_id=tarifa.id,
                    version_tarifa=tarifa.version,
                    tarifa_aplicada=(
                        f"{tipo_normalizado}_{franja.value}_V{tarifa.version}"
                    ),
                    franja_horaria=franja,
                    fecha_hora_inicio=cursor,
                    fecha_hora_fin=fin_segmento,
                    tarifa_periodo=tarifa_periodo,
                    segundos_cobrados=segundos,
                    valor_segmento=valor_segmento,
                )
            )

            cursor = fin_segmento

        total_sin_redondear = sum(
            (segmento.valor_segmento for segmento in segmentos),
            Decimal("0"),
        )

        total = total_sin_redondear.quantize(
            CENTAVO,
            rounding=ROUND_HALF_UP,
        )

        return ResultadoCostoEstancia(
            sede_id=sede_id,
            tipo_vehiculo=tipo_normalizado,
            fecha_hora_entrada=entrada_local,
            fecha_hora_corte=corte_local,
            segmentos=tuple(segmentos),
            valor_total=total,
        )

    @staticmethod
    def _validar_fechas(
        fecha_hora_entrada: datetime,
        fecha_hora_corte: datetime,
    ) -> None:
        for nombre, fecha in (
            ("entrada", fecha_hora_entrada),
            ("corte", fecha_hora_corte),
        ):
            if fecha.tzinfo is None or fecha.utcoffset() is None:
                raise ValueError(
                    f"La fecha y hora de {nombre} debe incluir zona horaria."
                )

    @staticmethod
    def _siguiente_cambio_franja(
        fecha_local: datetime,
        zona: ZoneInfo,
    ) -> datetime:
        """
        Devuelve el siguiente cambio de franja: 06:00 o 18:00.
        """

        hoy = fecha_local.date()

        candidatos = [
            datetime.combine(hoy, time(6, 0), tzinfo=zona),
            datetime.combine(hoy, time(18, 0), tzinfo=zona),
        ]

        futuros = [
            candidato
            for candidato in candidatos
            if candidato > fecha_local
        ]

        if futuros:
            return min(futuros)

        manana = hoy + timedelta(days=1)

        return datetime.combine(
            manana,
            time(6, 0),
            tzinfo=zona,
        )
