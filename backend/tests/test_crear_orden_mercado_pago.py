
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.modulos.cobros.infraestructura.cobro_modelo import CobroModelo
from app.modulos.pagos.aplicacion.crear_orden_mercado_pago import (
    CrearOrdenMercadoPago,
)
from app.modulos.pagos.infraestructura.orden_mercado_pago_modelo import (
    OrdenMercadoPagoModelo,
)
from app.modulos.pagos.infraestructura.pago_modelo import PagoModelo


class ConsultaFalsa:
    def __init__(self, resultado):
        self.resultado = resultado

    def filter(self, *args, **kwargs):
        return self

    def with_for_update(self):
        return self

    def first(self):
        return self.resultado


class SesionFalsa:
    def __init__(self, resultados=None):
        self.resultados = resultados or {}
        self.agregados = []
        self.commit_count = 0
        self.rollback_count = 0

    def query(self, modelo):
        resultados_modelo = self.resultados.get(modelo, [])

        if resultados_modelo:
            resultado = resultados_modelo.pop(0)
        else:
            resultado = None

        return ConsultaFalsa(resultado)

    def get(self, modelo, identificador):
        return self.resultados.get((modelo, identificador))

    def add(self, objeto):
        self.agregados.append(objeto)

    def commit(self):
        self.commit_count += 1

    def refresh(self, objeto):
        pass

    def rollback(self):
        self.rollback_count += 1


def preparar_caso():
    cobro_id = uuid4()

    cobro = SimpleNamespace(
        id=cobro_id,
        placa="ABC123",
        valor_tarifa=Decimal("5000.00"),
    )

    sesion = SesionFalsa(
        {
            OrdenMercadoPagoModelo: [None],
            CobroModelo: [cobro],
            PagoModelo: [None],
        }
    )

    cliente = Mock()
    cliente.crear_orden.return_value = {
        "id": "orden-mp-123",
        "checkout_url": "https://mercadopago.com/checkout/123",
        "status": "CREATED",
        "status_detail": "created",
    }

    caso = CrearOrdenMercadoPago(sesion, cliente)

    return caso, sesion, cliente, cobro_id


def test_crea_orden_correctamente_para_un_cobro():
    caso, sesion, cliente, cobro_id = preparar_caso()

    respuesta = caso.ejecutar(
        cobro_id=cobro_id,
        email=" usuario@correo.com ",
        clave_idempotencia=" clave-123 ",
    )

    assert respuesta["cobro_id"] == cobro_id
    assert respuesta["estado"] == "CREATED"
    assert respuesta["valor"] == Decimal("5000.00")
    assert respuesta["moneda"] == "COP"
    assert respuesta["checkout_url"] == (
        "https://mercadopago.com/checkout/123"
    )

    cliente.crear_orden.assert_called_once()

    datos = cliente.crear_orden.call_args.kwargs["datos"]

    assert datos["payer"]["email"] == "usuario@correo.com"
    assert datos["total_amount"] == "5000.00"
    assert datos["external_reference"] == respuesta["external_reference"]

    assert (
        cliente.crear_orden.call_args.kwargs["clave_idempotencia"]
        == "clave-123"
    )

    assert len(sesion.agregados) == 1
    assert isinstance(sesion.agregados[0], OrdenMercadoPagoModelo)
    assert sesion.commit_count == 2


def test_rechaza_correo_vacio():
    caso, _, cliente, cobro_id = preparar_caso()

    with pytest.raises(ValueError, match="correo electrónico"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="   ",
            clave_idempotencia="clave-123",
        )

    cliente.crear_orden.assert_not_called()


def test_rechaza_clave_de_idempotencia_vacia():
    caso, _, cliente, cobro_id = preparar_caso()

    with pytest.raises(ValueError, match="idempotencia"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="usuario@correo.com",
            clave_idempotencia="   ",
        )

    cliente.crear_orden.assert_not_called()


def test_rechaza_clave_de_idempotencia_mayor_a_100_caracteres():
    caso, _, cliente, cobro_id = preparar_caso()

    with pytest.raises(ValueError, match="100 caracteres"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="usuario@correo.com",
            clave_idempotencia="a" * 101,
        )

    cliente.crear_orden.assert_not_called()


@pytest.mark.parametrize(
    ("cobro_id", "liquidacion_id"),
    [
        (None, None),
        (uuid4(), uuid4()),
    ],
)
def test_exige_exactamente_un_origen(cobro_id, liquidacion_id):
    caso, _, cliente, _ = preparar_caso()

    with pytest.raises(ValueError, match="exactamente un cobro"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="usuario@correo.com",
            clave_idempotencia="clave-123",
            liquidacion_id=liquidacion_id,
        )

    cliente.crear_orden.assert_not_called()


def test_rechaza_cobro_inexistente():
    cobro_id = uuid4()

    sesion = SesionFalsa(
        {
            OrdenMercadoPagoModelo: [None],
            CobroModelo: [None],
        }
    )

    cliente = Mock()
    caso = CrearOrdenMercadoPago(sesion, cliente)

    with pytest.raises(ValueError, match="El cobro no existe"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="usuario@correo.com",
            clave_idempotencia="clave-123",
        )

    cliente.crear_orden.assert_not_called()


def test_rechaza_cobro_que_ya_tiene_un_pago():
    caso, sesion, cliente, cobro_id = preparar_caso()

    sesion.resultados[PagoModelo] = [
        SimpleNamespace(cobro_id=cobro_id)
    ]

    with pytest.raises(ValueError, match="ya se encuentra pagado"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="usuario@correo.com",
            clave_idempotencia="clave-123",
        )

    cliente.crear_orden.assert_not_called()


def test_rechaza_importe_igual_a_cero():
    caso, _, cliente, cobro_id = preparar_caso()

    cobro = SimpleNamespace(
        id=cobro_id,
        placa="ABC123",
        valor_tarifa=Decimal("0.00"),
    )

    caso.sesion.resultados[CobroModelo] = [cobro]

    with pytest.raises(ValueError, match="mayor que cero"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="usuario@correo.com",
            clave_idempotencia="clave-123",
        )

    cliente.crear_orden.assert_not_called()


def test_reutiliza_orden_existente_con_checkout_url():
    orden_id = uuid4()
    cobro_id = uuid4()

    orden = SimpleNamespace(
        id=orden_id,
        cobro_id=cobro_id,
        liquidacion_id=None,
        estado="CREATED",
        valor=Decimal("5000.00"),
        moneda="COP",
        checkout_url="https://mercadopago.com/checkout/existente",
        external_reference="referencia-existente",
        clave_idempotencia="clave-123",
    )

    sesion = SesionFalsa(
        {
            OrdenMercadoPagoModelo: [orden],
        }
    )

    cliente = Mock()
    caso = CrearOrdenMercadoPago(sesion, cliente)

    respuesta = caso.ejecutar(
        cobro_id=cobro_id,
        email="usuario@correo.com",
        clave_idempotencia="clave-123",
    )

    assert respuesta["orden_id"] == orden_id
    assert respuesta["checkout_url"] == (
        "https://mercadopago.com/checkout/existente"
    )

    cliente.crear_orden.assert_not_called()
    assert sesion.commit_count == 0


def test_rechaza_reutilizar_clave_para_otro_cobro():
    orden = SimpleNamespace(
        cobro_id=uuid4(),
        liquidacion_id=None,
        checkout_url="https://mercadopago.com/checkout/existente",
    )

    sesion = SesionFalsa(
        {
            OrdenMercadoPagoModelo: [orden],
        }
    )

    cliente = Mock()
    caso = CrearOrdenMercadoPago(sesion, cliente)

    with pytest.raises(ValueError, match="otra operación"):
        caso.ejecutar(
            cobro_id=uuid4(),
            email="usuario@correo.com",
            clave_idempotencia="clave-123",
        )

    cliente.crear_orden.assert_not_called()


def test_rechaza_respuesta_del_proveedor_sin_checkout_url():
    caso, _, cliente, cobro_id = preparar_caso()

    cliente.crear_orden.return_value = {
        "id": "orden-mp-123",
        "status": "CREATED",
    }

    with pytest.raises(ValueError, match="identificador o el enlace"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="usuario@correo.com",
            clave_idempotencia="clave-123",
        )


def test_propaga_error_del_proveedor():
    caso, _, cliente, cobro_id = preparar_caso()

    cliente.crear_orden.side_effect = RuntimeError(
        "Error simulado del proveedor"
    )

    with pytest.raises(RuntimeError, match="Error simulado"):
        caso.ejecutar(
            cobro_id=cobro_id,
            email="usuario@correo.com",
            clave_idempotencia="clave-123",
        )
