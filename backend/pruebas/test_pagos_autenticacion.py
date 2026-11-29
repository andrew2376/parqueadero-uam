
from secrets import token_hex
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.infraestructura.base_datos.conexion import obtener_sesion
from app.modulos.autenticacion.dominio.usuario import RolUsuario, Usuario
from app.modulos.autenticacion.infraestructura.tokens_jwt import TokensJWT
from app.modulos.autenticacion.presentacion.dependencias_auth import (
    obtener_repositorio_usuario,
    obtener_tokens_jwt,
)
from app.modulos.pagos.presentacion.pago_router import router


@pytest.fixture
def pagos_http():
    sesion = MagicMock()
    sesion.scalars.return_value.first.return_value = None

    usuarios = MagicMock()
    tokens = TokensJWT(token_hex(32), "HS256")

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    app.dependency_overrides[obtener_sesion] = lambda: sesion
    app.dependency_overrides[obtener_repositorio_usuario] = lambda: usuarios
    app.dependency_overrides[obtener_tokens_jwt] = lambda: tokens

    with TestClient(app) as cliente:
        yield SimpleNamespace(
            cliente=cliente,
            sesion=sesion,
            usuarios=usuarios,
            tokens=tokens,
        )

    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("metodo", "ruta", "datos"),
    [
        (
            "get",
            "/api/v1/pagos/liquidaciones/consulta?placa=ABC123",
            None,
        ),
        (
            "post",
            "/api/v1/pagos/efectivo",
            {
                "cobro_id": str(uuid4()),
                "clave_idempotencia": "prueba-pago-efectivo-001",
                "valor": "5000.00",
            },
        ),
        (
            "post",
            "/api/v1/pagos/mercado-pago/ordenes",
            {
                "cobro_id": str(uuid4()),
                "email": "prueba@correo.com",
                "clave_idempotencia": "prueba-orden-mercado-pago-001",
            },
        ),
    ],
)
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer token-invalido"},
    ],
)
def test_endpoints_pagos_rechazan_solicitudes_sin_token_valido(
    pagos_http,
    metodo,
    ruta,
    datos,
    headers,
):
    solicitud = getattr(pagos_http.cliente, metodo)

    if metodo == "get":
        respuesta = solicitud(ruta, headers=headers)
    else:
        respuesta = solicitud(ruta, json=datos, headers=headers)

    assert respuesta.status_code == 401


@pytest.mark.parametrize(
    "rol",
    [
        RolUsuario.OPERADOR,
        RolUsuario.ADMINISTRADOR,
    ],
)
def test_consulta_liquidacion_permite_roles_autorizados(pagos_http, rol):
    usuario = Usuario(
        username="usuario-prueba",
        password_hash="irrelevante-para-esta-prueba",
        nombre_completo="Usuario de prueba",
        rol=rol,
    )

    pagos_http.usuarios.buscar_por_username.return_value = usuario

    token = pagos_http.tokens.emitir(usuario)

    respuesta = pagos_http.cliente.get(
        "/api/v1/pagos/liquidaciones/consulta",
        params={"placa": "ABC123"},
        headers={"Authorization": f"Bearer {token}"},
    )

    # La autorización debe permitir continuar hasta la consulta.
    # El 404 es esperado porque la sesión simulada no contiene una estancia.
    assert respuesta.status_code == 404
    assert "estancia activa" in respuesta.json()["detail"].lower()
