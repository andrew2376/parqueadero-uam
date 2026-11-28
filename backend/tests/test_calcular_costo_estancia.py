
from datetime import datetime
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.modulos.tarifas.aplicacion.calcular_costo_estancia import (
    CalcularCostoEstancia,
)
from app.modulos.tarifas.dominio.franja_horaria import FranjaHoraria
from app.modulos.tarifas.dominio.tarifa import Tarifa

ZONA = ZoneInfo("America/Bogota")


class TarifaRepositorioMemoria:
    def __init__(self, tarifas):
        self.tarifas = tarifas

    def buscar_vigente(self, sede_id, tipo_vehiculo, fecha):
        candidatas = [
            tarifa
            for tarifa in self.tarifas
            if tarifa.sede_id == sede_id
            and tarifa.tipo_vehiculo == tipo_vehiculo
            and tarifa.vigencia_desde <= fecha
            and (
                tarifa.vigencia_hasta is None
                or tarifa.vigencia_hasta > fecha
            )
        ]

        return max(
            candidatas,
            key=lambda tarifa: tarifa.version,
            default=None,
        )


def crear_tarifa(
    sede_id,
    version,
    inicio,
    fin=None,
    diurna="3000",
    nocturna="2000",
    tipo_vehiculo="CARRO",
):
    return Tarifa(
        id=uuid4(),
        sede_id=sede_id,
        tipo_vehiculo=tipo_vehiculo,
        tarifa_diurna=Decimal(diurna),
        tarifa_nocturna=Decimal(nocturna),
        activa=fin is None,
        version=version,
        vigencia_desde=inicio,
        vigencia_hasta=fin,
    )


def test_calcular_dos_horas_diurnas():
    sede_id = uuid4()
    tarifa = crear_tarifa(
        sede_id,
        1,
        datetime(2026, 11, 1, 0, 0, tzinfo=ZONA),
    )

    resultado = CalcularCostoEstancia(
        TarifaRepositorioMemoria([tarifa])
    ).ejecutar(
        sede_id=sede_id,
        tipo_vehiculo="CARRO",
        fecha_hora_entrada=datetime(
            2026, 11, 23, 10, 0, tzinfo=ZONA
        ),
        fecha_hora_corte=datetime(
            2026, 11, 23, 12, 0, tzinfo=ZONA
        ),
        zona_horaria="America/Bogota",
    )

    assert resultado.valor_total == Decimal("500.00")
    assert len(resultado.segmentos) == 1
    assert resultado.segmentos[0].franja_horaria == FranjaHoraria.DIURNA


def test_calcular_dos_horas_nocturnas():
    sede_id = uuid4()
    tarifa = crear_tarifa(
        sede_id,
        1,
        datetime(2026, 11, 1, 0, 0, tzinfo=ZONA),
    )

    resultado = CalcularCostoEstancia(
        TarifaRepositorioMemoria([tarifa])
    ).ejecutar(
        sede_id=sede_id,
        tipo_vehiculo="CARRO",
        fecha_hora_entrada=datetime(
            2026, 11, 23, 20, 0, tzinfo=ZONA
        ),
        fecha_hora_corte=datetime(
            2026, 11, 23, 22, 0, tzinfo=ZONA
        ),
        zona_horaria="America/Bogota",
    )

    assert resultado.valor_total == Decimal("333.33")
    assert resultado.segmentos[0].franja_horaria == FranjaHoraria.NOCTURNA


def test_dividir_estancia_entre_dia_y_noche():
    sede_id = uuid4()
    tarifa = crear_tarifa(
        sede_id,
        1,
        datetime(2026, 11, 1, 0, 0, tzinfo=ZONA),
    )

    resultado = CalcularCostoEstancia(
        TarifaRepositorioMemoria([tarifa])
    ).ejecutar(
        sede_id=sede_id,
        tipo_vehiculo="CARRO",
        fecha_hora_entrada=datetime(
            2026, 11, 23, 17, 0, tzinfo=ZONA
        ),
        fecha_hora_corte=datetime(
            2026, 11, 23, 19, 0, tzinfo=ZONA
        ),
        zona_horaria="America/Bogota",
    )

    assert len(resultado.segmentos) == 2
    assert resultado.segmentos[0].franja_horaria == FranjaHoraria.DIURNA
    assert resultado.segmentos[1].franja_horaria == FranjaHoraria.NOCTURNA
    assert resultado.valor_total == Decimal("416.67")


def test_respetar_cambio_de_version_de_tarifa():
    sede_id = uuid4()

    primera = crear_tarifa(
        sede_id,
        1,
        datetime(2026, 11, 1, 0, 0, tzinfo=ZONA),
        datetime(2026, 11, 23, 11, 0, tzinfo=ZONA),
        diurna="3000",
        nocturna="2000",
    )

    segunda = crear_tarifa(
        sede_id,
        2,
        datetime(2026, 11, 23, 11, 0, tzinfo=ZONA),
        diurna="4000",
        nocturna="2500",
    )

    resultado = CalcularCostoEstancia(
        TarifaRepositorioMemoria([primera, segunda])
    ).ejecutar(
        sede_id=sede_id,
        tipo_vehiculo="CARRO",
        fecha_hora_entrada=datetime(
            2026, 11, 23, 10, 0, tzinfo=ZONA
        ),
        fecha_hora_corte=datetime(
            2026, 11, 23, 12, 0, tzinfo=ZONA
        ),
        zona_horaria="America/Bogota",
    )

    assert len(resultado.segmentos) == 2
    assert resultado.segmentos[0].version_tarifa == 1
    assert resultado.segmentos[1].version_tarifa == 2
    assert resultado.valor_total == Decimal("583.33")


def test_moto_con_tarifa_cero():
    sede_id = uuid4()
    tarifa = crear_tarifa(
        sede_id,
        1,
        datetime(2026, 11, 1, 0, 0, tzinfo=ZONA),
        diurna="0",
        nocturna="0",
        tipo_vehiculo="MOTO",
    )

    resultado = CalcularCostoEstancia(
        TarifaRepositorioMemoria([tarifa])
    ).ejecutar(
        sede_id=sede_id,
        tipo_vehiculo="MOTO",
        fecha_hora_entrada=datetime(
            2026, 11, 23, 10, 0, tzinfo=ZONA
        ),
        fecha_hora_corte=datetime(
            2026, 11, 23, 12, 0, tzinfo=ZONA
        ),
        zona_horaria="America/Bogota",
    )

    assert resultado.valor_total == Decimal("0.00")


def test_rechazar_fecha_sin_zona_horaria():
    calculador = CalcularCostoEstancia(
        TarifaRepositorioMemoria([])
    )

    with pytest.raises(ValueError):
        calculador.ejecutar(
            sede_id=uuid4(),
            tipo_vehiculo="CARRO",
            fecha_hora_entrada=datetime(2026, 11, 23, 10, 0),
            fecha_hora_corte=datetime(
                2026, 11, 23, 12, 0, tzinfo=ZONA
            ),
            zona_horaria="America/Bogota",
        )


def test_rechazar_corte_anterior_a_entrada():
    calculador = CalcularCostoEstancia(
        TarifaRepositorioMemoria([])
    )

    with pytest.raises(ValueError):
        calculador.ejecutar(
            sede_id=uuid4(),
            tipo_vehiculo="CARRO",
            fecha_hora_entrada=datetime(
                2026, 11, 23, 12, 0, tzinfo=ZONA
            ),
            fecha_hora_corte=datetime(
                2026, 11, 23, 10, 0, tzinfo=ZONA
            ),
            zona_horaria="America/Bogota",
        )


def test_rechazar_estancia_sin_tarifa_vigente():
    calculador = CalcularCostoEstancia(
        TarifaRepositorioMemoria([])
    )

    with pytest.raises(ValueError, match="No existe una tarifa vigente"):
        calculador.ejecutar(
            sede_id=uuid4(),
            tipo_vehiculo="CARRO",
            fecha_hora_entrada=datetime(
                2026, 11, 23, 10, 0, tzinfo=ZONA
            ),
            fecha_hora_corte=datetime(
                2026, 11, 23, 12, 0, tzinfo=ZONA
            ),
            zona_horaria="America/Bogota",
        )
