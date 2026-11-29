
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from app.modulos.pagos.infraestructura.mercado_pago_cliente import (
    MercadoPagoCliente,
    MercadoPagoError,
)


@pytest.fixture
def configuracion():
    return SimpleNamespace(
        mercado_pago_access_token="TEST_ACCESS_TOKEN",
        mercado_pago_base_url="https://api.mercadopago.com/",
    )


@pytest.fixture
def cliente(configuracion):
    return MercadoPagoCliente(configuracion)


def test_obtener_headers_incluye_token_y_clave_idempotencia(cliente):
    headers = cliente._obtener_headers("clave-prueba-123")

    assert headers["Authorization"] == "Bearer TEST_ACCESS_TOKEN"
    assert headers["Content-Type"] == "application/json"
    assert headers["X-Idempotency-Key"] == "clave-prueba-123"


def test_obtener_headers_sin_clave_idempotencia(cliente):
    headers = cliente._obtener_headers()

    assert headers["Authorization"] == "Bearer TEST_ACCESS_TOKEN"
    assert headers["Content-Type"] == "application/json"
    assert "X-Idempotency-Key" not in headers


def test_rechaza_peticion_sin_access_token():
    configuracion = SimpleNamespace(
        mercado_pago_access_token=None,
        mercado_pago_base_url="https://api.mercadopago.com",
    )

    cliente = MercadoPagoCliente(configuracion)

    with pytest.raises(MercadoPagoError, match="Access Token"):
        cliente._obtener_headers()


def test_crear_orden_envia_peticion_correctamente(
    cliente,
    monkeypatch,
):
    respuesta_esperada = {
        "id": "orden-123",
        "checkout_url": "https://mercadopago.com/checkout/123",
        "status": "CREATED",
    }

    respuesta_http = Mock()
    respuesta_http.json.return_value = respuesta_esperada
    respuesta_http.raise_for_status.return_value = None

    post_simulado = Mock(return_value=respuesta_http)
    monkeypatch.setattr(
        "app.modulos.pagos.infraestructura.mercado_pago_cliente.httpx.post",
        post_simulado,
    )

    datos = {
        "total_amount": "5000.00",
        "external_reference": "referencia-123",
    }

    resultado = cliente.crear_orden(
        datos=datos,
        clave_idempotencia="clave-123",
    )

    assert resultado == respuesta_esperada

    post_simulado.assert_called_once_with(
        "https://api.mercadopago.com/v1/orders",
        headers={
            "Authorization": "Bearer TEST_ACCESS_TOKEN",
            "Content-Type": "application/json",
            "X-Idempotency-Key": "clave-123",
        },
        json=datos,
        timeout=20.0,
    )


def test_consultar_orden_envia_peticion_correctamente(
    cliente,
    monkeypatch,
):
    respuesta_esperada = {
        "id": "orden-123",
        "status": "processed",
    }

    respuesta_http = Mock()
    respuesta_http.json.return_value = respuesta_esperada
    respuesta_http.raise_for_status.return_value = None

    get_simulado = Mock(return_value=respuesta_http)
    monkeypatch.setattr(
        "app.modulos.pagos.infraestructura.mercado_pago_cliente.httpx.get",
        get_simulado,
    )

    resultado = cliente.consultar_orden("orden-123")

    assert resultado == respuesta_esperada

    get_simulado.assert_called_once_with(
        "https://api.mercadopago.com/v1/orders/orden-123",
        headers={
            "Authorization": "Bearer TEST_ACCESS_TOKEN",
            "Content-Type": "application/json",
        },
        timeout=20.0,
    )


def test_crear_orden_controla_error_http(cliente, monkeypatch):
    request = httpx.Request(
        "POST",
        "https://api.mercadopago.com/v1/orders",
    )
    response = httpx.Response(
        400,
        request=request,
    )

    respuesta_http = Mock()
    respuesta_http.raise_for_status.side_effect = (
        httpx.HTTPStatusError(
            "Error HTTP",
            request=request,
            response=response,
        )
    )

    monkeypatch.setattr(
        "app.modulos.pagos.infraestructura.mercado_pago_cliente.httpx.post",
        Mock(return_value=respuesta_http),
    )

    with pytest.raises(MercadoPagoError, match="Código HTTP: 400"):
        cliente.crear_orden(
            datos={"total_amount": "5000.00"},
            clave_idempotencia="clave-123",
        )


def test_consultar_orden_controla_error_http(cliente, monkeypatch):
    request = httpx.Request(
        "GET",
        "https://api.mercadopago.com/v1/orders/orden-123",
    )
    response = httpx.Response(
        404,
        request=request,
    )

    respuesta_http = Mock()
    respuesta_http.raise_for_status.side_effect = (
        httpx.HTTPStatusError(
            "Error HTTP",
            request=request,
            response=response,
        )
    )

    monkeypatch.setattr(
        "app.modulos.pagos.infraestructura.mercado_pago_cliente.httpx.get",
        Mock(return_value=respuesta_http),
    )

    with pytest.raises(MercadoPagoError, match="Código HTTP: 404"):
        cliente.consultar_orden("orden-123")


def test_crear_orden_controla_error_de_conexion(cliente, monkeypatch):
    monkeypatch.setattr(
        "app.modulos.pagos.infraestructura.mercado_pago_cliente.httpx.post",
        Mock(
            side_effect=httpx.ConnectError(
                "Error de conexión"
            )
        ),
    )

    with pytest.raises(MercadoPagoError, match="No fue posible conectar"):
        cliente.crear_orden(
            datos={"total_amount": "5000.00"},
            clave_idempotencia="clave-123",
        )


def test_consultar_orden_controla_error_de_conexion(cliente, monkeypatch):
    monkeypatch.setattr(
        "app.modulos.pagos.infraestructura.mercado_pago_cliente.httpx.get",
        Mock(
            side_effect=httpx.ConnectError(
                "Error de conexión"
            )
        ),
    )

    with pytest.raises(MercadoPagoError, match="No fue posible conectar"):
        cliente.consultar_orden("orden-123")
