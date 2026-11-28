
import hashlib
import hmac

import pytest

from app.modulos.pagos.aplicacion.confirmar_pago_mercado_pago import (
    ConfirmarPagoMercadoPago,
)

SECRETO = "secreto-prueba-mercado-pago"
DATA_ID = "123456789"
REQUEST_ID = "request-prueba-001"
TIMESTAMP = "1732800000"


def crear_firma(
    data_id: str = DATA_ID,
    request_id: str = REQUEST_ID,
    timestamp: str = TIMESTAMP,
    secreto: str = SECRETO,
) -> str:
    manifest = (
        f"id:{data_id.lower()};"
        f"request-id:{request_id};"
        f"ts:{timestamp};"
    )

    firma = hmac.new(
        secreto.encode("utf-8"),
        manifest.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return f"ts={timestamp},v1={firma}"


def test_aceptar_firma_valida():
    firma = crear_firma()

    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma=firma,
        request_id=REQUEST_ID,
        secreto=SECRETO,
    )

    assert resultado is True


def test_rechazar_firma_modificada():
    firma = crear_firma()

    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma=firma,
        request_id="request-diferente",
        secreto=SECRETO,
    )

    assert resultado is False


def test_rechazar_secreto_incorrecto():
    firma = crear_firma()

    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma=firma,
        request_id=REQUEST_ID,
        secreto="otro-secreto",
    )

    assert resultado is False


@pytest.mark.parametrize(
    ("firma", "request_id", "secreto"),
    [
        (None, REQUEST_ID, SECRETO),
        ("", REQUEST_ID, SECRETO),
        (crear_firma(), None, SECRETO),
        (crear_firma(), REQUEST_ID, None),
    ],
)
def test_rechazar_datos_de_firma_incompletos(
    firma,
    request_id,
    secreto,
):
    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma=firma,
        request_id=request_id,
        secreto=secreto,
    )

    assert resultado is False


def test_rechazar_firma_mal_formada():
    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma="firma-invalida",
        request_id=REQUEST_ID,
        secreto=SECRETO,
    )

    assert resultado is False
