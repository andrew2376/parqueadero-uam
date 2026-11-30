import logging

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.configuracion import obtener_configuracion
from app.infraestructura.base_datos.conexion import obtener_sesion
from app.modulos.autenticacion.dominio.usuario import RolUsuario
from app.modulos.autenticacion.presentacion.dependencias_auth import requerir_rol
from app.modulos.estancias.infraestructura.estancia_modelo import EstanciaModelo
from app.modulos.liquidaciones.aplicacion.obtener_o_crear_liquidacion import (
    ObtenerOCrearLiquidacion,
)
from app.modulos.pagos.aplicacion.confirmar_pago_mercado_pago import (
    ConfirmarPagoMercadoPago,
)
from app.modulos.pagos.aplicacion.crear_orden_mercado_pago import (
    CrearOrdenMercadoPago,
)
from app.modulos.pagos.aplicacion.registrar_pago_efectivo import (
    RegistrarPagoEfectivo,
)
from app.modulos.pagos.infraestructura.mercado_pago_cliente import (
    MercadoPagoCliente,
    MercadoPagoError,
)
from app.modulos.pagos.infraestructura.pago_modelo import PagoModelo
from app.modulos.pagos.infraestructura.pago_repositorio_sqlalchemy import (
    PagoRepositorioSQLAlchemy,
)
from app.modulos.pagos.presentacion.esquemas_pago import (
    LiquidacionConsultaRespuesta,
    OrdenMercadoPagoCrear,
    OrdenMercadoPagoRespuesta,
    PagoEfectivoCrear,
    PagoRespuesta,
)
from app.modulos.sedes.infraestructura.sede_modelo import SedeModelo
from app.modulos.vehiculos.dominio.vehiculo import normalizar_placa

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/pagos",
    tags=["Pagos"],
)


@router.get(
    "/liquidaciones/consulta",
    response_model=LiquidacionConsultaRespuesta,
    dependencies=[Depends(requerir_rol(RolUsuario.OPERADOR))],
)
def consultar_liquidacion(
    placa: str = Query(..., min_length=5, max_length=10),
    sesion: Session = Depends(obtener_sesion),
):
    # 1. Normalizar la placa.
    try:
        placa_normalizada = normalizar_placa(placa)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    # 2. Buscar la estancia activa.
    estancia = sesion.scalars(
        select(EstanciaModelo)
        .where(
            EstanciaModelo.placa == placa_normalizada,
            EstanciaModelo.estado == "DENTRO",
            EstanciaModelo.fecha_hora_salida.is_(None),
        )
        .order_by(EstanciaModelo.fecha_hora_entrada.desc())
        .limit(1)
    ).first()

    if estancia is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(f"No se encontró una estancia activa para la placa {placa_normalizada}."),
        )

    # 3. Obtener la sede de la estancia.
    sede = sesion.get(SedeModelo, estancia.sede_id)

    if sede is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró la sede asociada a la estancia.",
        )

    # 4. Obtener o crear la liquidación congelada.
    caso_uso = ObtenerOCrearLiquidacion(sesion)

    try:
        liquidacion = caso_uso.ejecutar(estancia.id)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    # 5. Consultar el pago asociado a la liquidación.
    pago = sesion.scalars(
        select(PagoModelo)
        .where(
            PagoModelo.liquidacion_id == liquidacion.id,
        )
        .limit(1)
    ).first()

    # 6. Determinar el estado de la liquidación.
    pagado = liquidacion.estado == "PAGADA"
    sin_cargo = liquidacion.estado == "SIN_CARGO"
    requiere_pago = liquidacion.estado == "PENDIENTE"

    return LiquidacionConsultaRespuesta(
        estancia_id=estancia.id,
        liquidacion_id=liquidacion.id,
        sede_id=sede.id,
        sede_nombre=sede.nombre,
        placa=estancia.placa,
        fecha_hora_entrada=estancia.fecha_hora_entrada,
        fecha_hora_corte=liquidacion.fecha_hora_corte,
        valor_total=liquidacion.valor_total,
        estado_liquidacion=liquidacion.estado,
        requiere_pago=requiere_pago,
        sin_cargo=sin_cargo,
        pagado=pagado,
        pago_id=pago.id if pago else None,
        fecha_hora_pago=pago.fecha_hora_pago if pago else None,
        vehiculo_dentro=True,
    )


@router.post(
    "/efectivo",
    response_model=PagoRespuesta,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(requerir_rol(RolUsuario.OPERADOR))],
)
def registrar_pago_efectivo(
    datos: PagoEfectivoCrear,
    sesion: Session = Depends(obtener_sesion),
):
    repositorio = PagoRepositorioSQLAlchemy(sesion)

    caso_uso = RegistrarPagoEfectivo(
        repositorio=repositorio,
        sesion=sesion,
    )

    try:
        pago = caso_uso.ejecutar(
            cobro_id=datos.cobro_id,
            liquidacion_id=datos.liquidacion_id,
            clave_idempotencia=datos.clave_idempotencia,
            valor=datos.valor,
        )

        return {
            "id": pago.id,
            "cobro_id": pago.cobro_id,
            "liquidacion_id": pago.liquidacion_id,
            "medio_pago": pago.medio_pago,
            "valor": pago.valor,
            "fecha_hora_pago": pago.fecha_hora_pago,
            "clave_idempotencia": pago.clave_idempotencia,
        }

    except ValueError as error:
        mensaje = str(error)

        if "no existe" in mensaje.lower():
            codigo = status.HTTP_404_NOT_FOUND
        elif "ya" in mensaje.lower() or "idempotencia" in mensaje.lower():
            codigo = status.HTTP_409_CONFLICT
        else:
            codigo = status.HTTP_422_UNPROCESSABLE_ENTITY

        raise HTTPException(
            status_code=codigo,
            detail=mensaje,
        ) from error


@router.post(
    "/mercado-pago/ordenes",
    response_model=OrdenMercadoPagoRespuesta,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(requerir_rol(RolUsuario.OPERADOR))],
)
def crear_orden_mercado_pago(
    datos: OrdenMercadoPagoCrear,
    sesion: Session = Depends(obtener_sesion),
):
    configuracion = obtener_configuracion()
    cliente = MercadoPagoCliente(configuracion)

    caso_uso = CrearOrdenMercadoPago(
        sesion=sesion,
        cliente=cliente,
    )

    try:
        return caso_uso.ejecutar(
            cobro_id=datos.cobro_id,
            liquidacion_id=datos.liquidacion_id,
            email=datos.email,
            clave_idempotencia=datos.clave_idempotencia,
        )

    except MercadoPagoError as error:
        logger.warning("No se pudo crear la orden de Mercado Pago: %s", error)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Mercado Pago no está disponible en este momento. "
                "Puedes registrar el pago en efectivo."
            ),
        ) from error

    except ValueError as error:
        mensaje = str(error)

        if "no existe" in mensaje.lower():
            codigo = status.HTTP_404_NOT_FOUND
        elif "ya" in mensaje.lower() or "idempotencia" in mensaje.lower():
            codigo = status.HTTP_409_CONFLICT
        else:
            codigo = status.HTTP_422_UNPROCESSABLE_ENTITY

        raise HTTPException(
            status_code=codigo,
            detail=mensaje,
        ) from error


@router.post(
    "/mercado-pago/webhook",
    status_code=status.HTTP_200_OK,
)
async def recibir_webhook_mercado_pago(
    request: Request,
    data_id: str = Query(..., alias="data.id"),
    tipo: str = Query(..., alias="type"),
    x_signature: str | None = Header(None, alias="x-signature"),
    x_request_id: str | None = Header(None, alias="x-request-id"),
    sesion: Session = Depends(obtener_sesion),
):
    configuracion = obtener_configuracion()
    secreto = configuracion.mercado_pago_webhook_secret

    if not secreto:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La firma secreta de Mercado Pago no está configurada.",
        )

    firma_valida = ConfirmarPagoMercadoPago.validar_firma(
        data_id=data_id,
        firma=x_signature,
        request_id=x_request_id,
        secreto=secreto,
    )

    if not firma_valida:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firma de notificación inválida.",
        )

    # Ignorar eventos distintos a las órdenes.
    if tipo != "order":
        return {
            "recibido": True,
            "procesado": False,
            "mensaje": "Evento ignorado.",
        }

    try:
        cuerpo = await request.json()
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El cuerpo de la notificación no es JSON válido.",
        ) from error

    datos_evento = cuerpo.get("data", {})

    if cuerpo.get("type") != "order" or str(datos_evento.get("id", "")).lower() != data_id.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Los datos del evento no coinciden con la notificación.",
        )

    cliente = MercadoPagoCliente(configuracion)

    try:
        # Nunca confiamos en el estado enviado por el webhook.
        # Consultamos directamente la orden al proveedor.
        orden_proveedor = cliente.consultar_orden(data_id)

        caso_uso = ConfirmarPagoMercadoPago(sesion)

        resultado = caso_uso.ejecutar(
            proveedor_order_id=data_id,
            datos_proveedor=orden_proveedor,
        )

        return {
            "recibido": True,
            **resultado,
        }

    except MercadoPagoError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
