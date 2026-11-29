
from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.modulos.cobros.infraestructura.cobro_modelo import CobroModelo
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import (
    LiquidacionModelo,
)
from app.modulos.pagos.aplicacion.confirmar_pago_mercado_pago import (
    ConfirmarPagoMercadoPago,
)
from app.modulos.pagos.infraestructura.orden_mercado_pago_modelo import (
    OrdenMercadoPagoModelo,
)
from app.modulos.pagos.infraestructura.pago_modelo import PagoModelo

PROVEEDOR_ORDER_ID = "orden-prueba-123"
EXTERNAL_REFERENCE = "referencia-prueba-123"
VALOR = Decimal("5000.00")


class ConsultaFalsa:
    def __init__(self, resultado):
        self.resultado = resultado

    def filter(self, *args, **kwargs):
        return self

    def with_for_update(self):
        return self

    def first(self):
        return self.resultado


def preparar_caso(
    estado_liquidacion="PENDIENTE",
    estado_orden="created",
    pago_existente=None,
    liquidacion_encontrada=True,
):
    liquidacion = LiquidacionModelo(
        id=uuid4(),
        estancia_id=uuid4(),
        fecha_hora_corte=datetime.now().astimezone(),
        valor_total=VALOR,
        estado=estado_liquidacion,
    )

    orden = OrdenMercadoPagoModelo(
        id=uuid4(),
        cobro_id=None,
        liquidacion_id=liquidacion.id,
        proveedor_order_id=PROVEEDOR_ORDER_ID,
        external_reference=EXTERNAL_REFERENCE,
        estado=estado_orden,
        estado_detalle="pending",
        valor=VALOR,
        moneda="COP",
        clave_idempotencia="clave-prueba-123",
    )

    sesion = Mock()

    def consultar(modelo):
        if modelo is OrdenMercadoPagoModelo:
            return ConsultaFalsa(orden)

        if modelo is PagoModelo:
            return ConsultaFalsa(pago_existente)

        if modelo is LiquidacionModelo:
            resultado = liquidacion if liquidacion_encontrada else None
            return ConsultaFalsa(resultado)

        raise AssertionError(f"Modelo inesperado: {modelo}")

    sesion.query.side_effect = consultar

    caso = ConfirmarPagoMercadoPago(sesion)

    return caso, sesion, orden, liquidacion


def datos_orden_acreditada():
    return {
        "id": PROVEEDOR_ORDER_ID,
        "external_reference": EXTERNAL_REFERENCE,
        "total_amount": "5000.00",
        "total_paid_amount": "5000.00",
        "currency_id": "COP",
        "status": "processed",
        "status_detail": "accredited",
        "transactions": {
            "payments": [
                {
                    "status": "processed",
                    "status_detail": "accredited",
                    "paid_amount": "5000.00",
                }
            ]
        },
    }


def test_orden_pendiente_no_registra_pago():
    caso, sesion, orden, liquidacion = preparar_caso()

    datos = datos_orden_acreditada()
    datos["status"] = "created"
    datos["status_detail"] = "pending"
    datos["total_paid_amount"] = "0"
    datos["transactions"]["payments"] = []

    resultado = caso.ejecutar(PROVEEDOR_ORDER_ID, datos)

    assert resultado["confirmado"] is False
    assert liquidacion.estado == "PENDIENTE"
    sesion.add.assert_not_called()
    sesion.commit.assert_called_once()


def test_pago_acreditado_registra_pago_y_actualiza_liquidacion():
    caso, sesion, orden, liquidacion = preparar_caso()

    resultado = caso.ejecutar(
        PROVEEDOR_ORDER_ID,
        datos_orden_acreditada(),
    )

    assert resultado["confirmado"] is True
    assert liquidacion.estado == "PAGADA"

    sesion.add.assert_called_once()

    pago = sesion.add.call_args.args[0]

    assert isinstance(pago, PagoModelo)
    assert pago.liquidacion_id == liquidacion.id
    assert pago.cobro_id is None
    assert pago.medio_pago == "MERCADO_PAGO"
    assert pago.valor == VALOR
    assert pago.clave_idempotencia == (
        f"mercado-pago-order:{PROVEEDOR_ORDER_ID}"
    )

    sesion.commit.assert_called_once()


def test_notificacion_repetida_no_duplica_pago():
    pago_existente = Mock()
    pago_existente.id = uuid4()

    caso, sesion, orden, liquidacion = preparar_caso(
        estado_liquidacion="PAGADA",
        pago_existente=pago_existente,
    )

    resultado = caso.ejecutar(
        PROVEEDOR_ORDER_ID,
        datos_orden_acreditada(),
    )

    assert resultado["confirmado"] is True
    assert resultado["pago_id"] == str(pago_existente.id)

    sesion.add.assert_not_called()
    sesion.commit.assert_called_once()


def test_rechazar_importe_diferente():
    caso, sesion, orden, liquidacion = preparar_caso()

    datos = datos_orden_acreditada()
    datos["total_amount"] = "6000.00"

    with pytest.raises(ValueError, match="importe de la orden"):
        caso.ejecutar(PROVEEDOR_ORDER_ID, datos)

    sesion.add.assert_not_called()
    sesion.rollback.assert_called_once()


def test_rechazar_liquidacion_cancelada():
    caso, sesion, orden, liquidacion = preparar_caso(
        estado_liquidacion="CANCELADA",
    )

    with pytest.raises(
        ValueError,
        match="ya no está pendiente",
    ):
        caso.ejecutar(
            PROVEEDOR_ORDER_ID,
            datos_orden_acreditada(),
        )

    assert liquidacion.estado == "CANCELADA"
    sesion.add.assert_not_called()
    sesion.rollback.assert_called_once()


def test_rechazar_identificador_de_orden_diferente():
    caso, sesion, orden, liquidacion = preparar_caso()

    datos = datos_orden_acreditada()
    datos["id"] = "otra-orden"

    with pytest.raises(ValueError, match="identificador"):
        caso.ejecutar(PROVEEDOR_ORDER_ID, datos)

    sesion.add.assert_not_called()
    sesion.rollback.assert_called_once()


def test_rechazar_referencia_externa_diferente():
    caso, sesion, orden, liquidacion = preparar_caso()

    datos = datos_orden_acreditada()
    datos["external_reference"] = "referencia-ajena"

    with pytest.raises(ValueError, match="referencia externa"):
        caso.ejecutar(PROVEEDOR_ORDER_ID, datos)

    sesion.add.assert_not_called()
    sesion.rollback.assert_called_once()


def test_rechazar_moneda_diferente():
    caso, sesion, orden, liquidacion = preparar_caso()

    datos = datos_orden_acreditada()
    datos["currency_id"] = "USD"

    with pytest.raises(ValueError, match="moneda"):
        caso.ejecutar(PROVEEDOR_ORDER_ID, datos)

    sesion.add.assert_not_called()
    sesion.rollback.assert_called_once()


def test_pago_con_importe_total_pagado_incorrecto_no_se_confirma():
    caso, sesion, orden, liquidacion = preparar_caso()

    datos = datos_orden_acreditada()
    datos["total_paid_amount"] = "4000.00"

    resultado = caso.ejecutar(PROVEEDOR_ORDER_ID, datos)

    assert resultado["confirmado"] is False
    assert liquidacion.estado == "PENDIENTE"
    sesion.add.assert_not_called()
    sesion.commit.assert_called_once()


def test_pago_con_suma_de_transacciones_incorrecta_no_se_confirma():
    caso, sesion, orden, liquidacion = preparar_caso()

    datos = datos_orden_acreditada()
    datos["transactions"]["payments"][0]["paid_amount"] = "4000.00"

    resultado = caso.ejecutar(PROVEEDOR_ORDER_ID, datos)

    assert resultado["confirmado"] is False
    assert liquidacion.estado == "PENDIENTE"
    sesion.add.assert_not_called()
    sesion.commit.assert_called_once()


def test_pago_con_transaccion_no_acreditada_no_se_confirma():
    caso, sesion, orden, liquidacion = preparar_caso()

    datos = datos_orden_acreditada()
    datos["transactions"]["payments"][0]["status"] = "rejected"

    resultado = caso.ejecutar(PROVEEDOR_ORDER_ID, datos)

    assert resultado["confirmado"] is False
    assert liquidacion.estado == "PENDIENTE"
    sesion.add.assert_not_called()
    sesion.commit.assert_called_once()


def test_rechazar_liquidacion_inexistente():
    caso, sesion, orden, liquidacion = preparar_caso(
        liquidacion_encontrada=False,
    )

    with pytest.raises(ValueError, match="No existe la liquidación"):
        caso.ejecutar(
            PROVEEDOR_ORDER_ID,
            datos_orden_acreditada(),
        )

    sesion.add.assert_not_called()
    sesion.rollback.assert_called_once()


def test_rechazar_liquidacion_ya_pagada_sin_pago_registrado():
    caso, sesion, orden, liquidacion = preparar_caso(
        estado_liquidacion="PAGADA",
    )

    with pytest.raises(ValueError, match="ya fue pagada"):
        caso.ejecutar(
            PROVEEDOR_ORDER_ID,
            datos_orden_acreditada(),
        )

    sesion.add.assert_not_called()
    sesion.rollback.assert_called_once()


def test_pago_acreditado_asociado_a_cobro():
    caso, sesion, orden, liquidacion = preparar_caso()

    cobro_id = uuid4()
    cobro = Mock(spec=CobroModelo)
    cobro.id = cobro_id
    cobro.valor_tarifa = VALOR

    orden.cobro_id = cobro_id
    orden.liquidacion_id = None
    sesion.get.return_value = cobro

    resultado = caso.ejecutar(
        PROVEEDOR_ORDER_ID,
        datos_orden_acreditada(),
    )

    assert resultado["confirmado"] is True

    pago = sesion.add.call_args.args[0]

    assert pago.cobro_id == cobro_id
    assert pago.liquidacion_id is None
    assert pago.medio_pago == "MERCADO_PAGO"
    assert pago.valor == VALOR

    sesion.commit.assert_called_once()


def test_rechazar_cobro_inexistente():
    caso, sesion, orden, liquidacion = preparar_caso()

    orden.cobro_id = uuid4()
    orden.liquidacion_id = None
    sesion.get.return_value = None

    with pytest.raises(ValueError, match="No existe el cobro"):
        caso.ejecutar(
            PROVEEDOR_ORDER_ID,
            datos_orden_acreditada(),
        )

    sesion.add.assert_not_called()
    sesion.rollback.assert_called_once()
