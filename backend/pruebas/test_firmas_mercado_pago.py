
import hashlib
import hmac

import pytest

from app.modulos.pagos.aplicacion.confirmar_pago_mercado_pago import (
    ConfirmarPagoMercadoPago,
)

SECRETO = "secreto-prueba-mercado-pago"
DATA_ID = "123456789"
REQUEST_ID = "request-prueba-001"
TIMESTAMP = "1730000000"


def generar_firma(
    data_id=DATA_ID,
    request_id=REQUEST_ID,
    timestamp=TIMESTAMP,
    secreto=SECRETO,
):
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


def test_validar_firma_acepta_firma_correcta():
    firma = generar_firma()

    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma=firma,
        request_id=REQUEST_ID,
        secreto=SECRETO,
    )

    assert resultado is True


def test_validar_firma_acepta_data_id_sin_distinguir_mayusculas():
    firma = generar_firma(data_id=DATA_ID.upper())

    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID.upper(),
        firma=firma,
        request_id=REQUEST_ID,
        secreto=SECRETO,
    )

    assert resultado is True


@pytest.mark.parametrize(
    ("data_id", "firma", "request_id", "secreto"),
    [
        (None, generar_firma(), REQUEST_ID, SECRETO),
        (DATA_ID, None, REQUEST_ID, SECRETO),
        (DATA_ID, generar_firma(), None, SECRETO),
        (DATA_ID, generar_firma(), REQUEST_ID, None),
        ("", generar_firma(), REQUEST_ID, SECRETO),
        (DATA_ID, "", REQUEST_ID, SECRETO),
        (DATA_ID, generar_firma(), "", SECRETO),
        (DATA_ID, generar_firma(), REQUEST_ID, ""),
    ],
)
def test_validar_firma_rechaza_datos_obligatorios_ausentes(
    data_id,
    firma,
    request_id,
    secreto,
):
    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=data_id,
        firma=firma,
        request_id=request_id,
        secreto=secreto,
    )

    assert resultado is False


@pytest.mark.parametrize(
    "firma",
    [
        "firma-invalida",
        "ts=1730000000",
        "v1=abcdef",
        "ts=1730000000,v1=incorrecta",
        "",
    ],
)
def test_validar_firma_rechaza_firmas_malformadas(firma):
    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma=firma,
        request_id=REQUEST_ID,
        secreto=SECRETO,
    )

    assert resultado is False


def test_validar_firma_rechaza_secreto_incorrecto():
    firma = generar_firma()

    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma=firma,
        request_id=REQUEST_ID,
        secreto="otro-secreto",
    )

    assert resultado is False


def test_validar_firma_rechaza_request_id_modificado():
    firma = generar_firma()

    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id=DATA_ID,
        firma=firma,
        request_id="request-diferente",
        secreto=SECRETO,
    )

    assert resultado is False


def test_validar_firma_rechaza_data_id_modificado():
    firma = generar_firma()

    resultado = ConfirmarPagoMercadoPago.validar_firma(
        data_id="987654321",
        firma=firma,
        request_id=REQUEST_ID,
        secreto=SECRETO,
    )

    assert resultado is False
