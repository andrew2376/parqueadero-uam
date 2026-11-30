from datetime import datetime, time
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

import app.modulos.liquidaciones.aplicacion.obtener_o_crear_liquidacion as modulo
from app.modulos.liquidaciones.aplicacion.obtener_o_crear_liquidacion import (
    ObtenerOCrearLiquidacion,
)

ZONA = "America/Bogota"
SEDE_ID = uuid4()
ESTANCIA_ID = uuid4()

FECHA_ENTRADA = datetime(
    2026,
    11,
    28,
    8,
    0,
    tzinfo=ZoneInfo(ZONA),
)

FECHA_CORTE = datetime(
    2026,
    11,
    28,
    10,
    0,
    tzinfo=ZoneInfo(ZONA),
)


class RepositorioFalso:
    def __init__(self, estancia, liquidacion_existente=None):
        self.estancia = estancia
        self.liquidacion_existente = liquidacion_existente
        self.liquidacion_guardada = None
        self.resultado_guardado = None

    def bloquear_estancia(self, estancia_id):
        if estancia_id != self.estancia.id:
            return None

        return self.estancia

    def buscar_por_estancia_activa(self, estancia_id):
        return self.liquidacion_existente

    def guardar(self, estancia_id, resultado):
        self.resultado_guardado = resultado

        self.liquidacion_guardada = SimpleNamespace(
            id=uuid4(),
            estancia_id=estancia_id,
            valor_total=resultado.valor_total,
            estado=("SIN_CARGO" if resultado.valor_total == Decimal("0") else "PENDIENTE"),
        )

        return self.liquidacion_guardada


def preparar_caso(monkeypatch, liquidacion_existente=None, pase=None):
    estancia = SimpleNamespace(
        id=ESTANCIA_ID,
        placa="ABC123",
        sede_id=SEDE_ID,
        tipo_vehiculo="CARRO",
        fecha_hora_entrada=FECHA_ENTRADA,
        fecha_hora_salida=None,
        estado="DENTRO",
    )

    sede = SimpleNamespace(
        id=SEDE_ID,
        zona_horaria=ZONA,
        inicio_dia_operativo=time(6),
    )

    sesion = Mock()
    sesion.get.return_value = sede
    monkeypatch.setattr(
        modulo.ValidarReingreso,
        "buscar_liquidacion_pagada",
        Mock(return_value=pase),
    )

    repositorio = RepositorioFalso(
        estancia,
        liquidacion_existente,
    )

    calculador = Mock()

    resultado = SimpleNamespace(
        sede_id=SEDE_ID,
        tipo_vehiculo="CARRO",
        fecha_hora_entrada=FECHA_ENTRADA,
        fecha_hora_corte=FECHA_CORTE,
        segmentos=(),
        valor_total=Decimal("5000.00"),
    )

    calculador.ejecutar.return_value = resultado

    monkeypatch.setattr(
        modulo,
        "LiquidacionRepositorioSQLAlchemy",
        lambda sesion: repositorio,
    )

    monkeypatch.setattr(
        modulo,
        "TarifaRepositorioSQLAlchemy",
        lambda sesion: Mock(),
    )

    monkeypatch.setattr(
        modulo,
        "CalcularCostoEstancia",
        lambda repositorio: calculador,
    )

    caso_uso = ObtenerOCrearLiquidacion(
        sesion=sesion,
        reloj=lambda zona: FECHA_CORTE,
    )

    return caso_uso, sesion, repositorio, calculador, resultado


def test_reingreso_con_pase_pagado_no_crea_otra_liquidacion(monkeypatch):
    pase = SimpleNamespace(id=uuid4(), estado="PAGADA")
    caso, sesion, repositorio, calculador, _ = preparar_caso(monkeypatch, pase=pase)

    assert caso.ejecutar(ESTANCIA_ID) is pase
    assert repositorio.liquidacion_guardada is None
    calculador.ejecutar.assert_not_called()
    sesion.commit.assert_called_once()


def test_reutilizar_liquidacion_existente(monkeypatch):
    existente = SimpleNamespace(
        id=uuid4(),
        estancia_id=ESTANCIA_ID,
        valor_total=Decimal("5000.00"),
        estado="PENDIENTE",
    )

    caso, sesion, repositorio, calculador, _ = preparar_caso(
        monkeypatch,
        liquidacion_existente=existente,
    )

    resultado = caso.ejecutar(ESTANCIA_ID)

    assert resultado is existente
    assert resultado.valor_total == Decimal("5000.00")

    calculador.ejecutar.assert_not_called()
    assert repositorio.liquidacion_guardada is None

    sesion.commit.assert_called_once()
    sesion.rollback.assert_not_called()


def test_crear_liquidacion_cuando_no_existe(monkeypatch):
    caso, sesion, repositorio, calculador, resultado_esperado = preparar_caso(monkeypatch)

    resultado = caso.ejecutar(ESTANCIA_ID)

    assert resultado is repositorio.liquidacion_guardada
    assert resultado.valor_total == Decimal("5000.00")
    assert resultado.estado == "PENDIENTE"

    calculador.ejecutar.assert_called_once()

    assert repositorio.resultado_guardado is resultado_esperado

    sesion.commit.assert_called_once()
    sesion.rollback.assert_not_called()


def test_generar_nueva_liquidacion_si_la_anterior_fue_cancelada(
    monkeypatch,
):
    # Una liquidación cancelada no se considera activa.
    caso, sesion, repositorio, calculador, _ = preparar_caso(
        monkeypatch,
        liquidacion_existente=None,
    )

    resultado = caso.ejecutar(ESTANCIA_ID)

    assert resultado is repositorio.liquidacion_guardada
    assert resultado.estado == "PENDIENTE"

    calculador.ejecutar.assert_called_once()
    sesion.commit.assert_called_once()


def test_rechazar_estancia_que_no_esta_activa(monkeypatch):
    caso, sesion, repositorio, calculador, _ = preparar_caso(monkeypatch)

    repositorio.bloquear_estancia = Mock(return_value=None)

    with pytest.raises(
        ValueError,
        match="No existe una estancia activa",
    ):
        caso.ejecutar(ESTANCIA_ID)

    calculador.ejecutar.assert_not_called()
    sesion.rollback.assert_called_once()
    sesion.commit.assert_not_called()


def test_crear_liquidacion_sin_cargo(monkeypatch):
    caso, sesion, repositorio, calculador, resultado_esperado = preparar_caso(monkeypatch)

    resultado_esperado.valor_total = Decimal("0.00")

    liquidacion = caso.ejecutar(ESTANCIA_ID)

    assert liquidacion.valor_total == Decimal("0.00")
    assert liquidacion.estado == "SIN_CARGO"

    calculador.ejecutar.assert_called_once()
    sesion.commit.assert_called_once()
    sesion.rollback.assert_not_called()
