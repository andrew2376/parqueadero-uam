
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.modulos.cobros.infraestructura.cobro_modelo import CobroModelo
from app.modulos.estancias.infraestructura.estancia_modelo import EstanciaModelo
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import (
    LiquidacionModelo,
)
from app.modulos.pagos.infraestructura.mercado_pago_cliente import (
    MercadoPagoCliente,
)
from app.modulos.pagos.infraestructura.orden_mercado_pago_modelo import (
    OrdenMercadoPagoModelo,
)
from app.modulos.pagos.infraestructura.pago_modelo import PagoModelo


class CrearOrdenMercadoPago:
    def __init__(
        self,
        sesion: Session,
        cliente: MercadoPagoCliente,
    ):
        self.sesion = sesion
        self.cliente = cliente

    def ejecutar(
        self,
        cobro_id: UUID | None,
        email: str,
        clave_idempotencia: str,
        *,
        liquidacion_id: UUID | None = None,
    ) -> dict:
        email = email.strip().lower()
        clave_idempotencia = clave_idempotencia.strip()

        if not email:
            raise ValueError("El correo electrónico es obligatorio.")

        if not clave_idempotencia:
            raise ValueError("La clave de idempotencia es obligatoria.")

        if len(clave_idempotencia) > 100:
            raise ValueError(
                "La clave de idempotencia no puede superar 100 caracteres."
            )

        if (cobro_id is None) == (liquidacion_id is None):
            raise ValueError(
                "Debe indicar exactamente un cobro o una liquidación."
            )

        # Primero se busca una solicitud anterior para respetar
        # la idempotencia incluso si el pago ya fue confirmado.
        orden = (
            self.sesion.query(OrdenMercadoPagoModelo)
            .filter(
                OrdenMercadoPagoModelo.clave_idempotencia
                == clave_idempotencia
            )
            .first()
        )

        if orden is not None:
            if (
                orden.cobro_id != cobro_id
                or orden.liquidacion_id != liquidacion_id
            ):
                raise ValueError(
                    "La clave de idempotencia ya fue utilizada "
                    "para otra operación."
                )

            if orden.checkout_url:
                return self._respuesta(orden)

        # Obtener el importe y la placa desde el origen correspondiente.
        if liquidacion_id is not None:
            liquidacion = (
                self.sesion.query(LiquidacionModelo)
                .filter(LiquidacionModelo.id == liquidacion_id)
                .with_for_update()
                .first()
            )

            if liquidacion is None:
                raise ValueError("La liquidación no existe.")

            if liquidacion.estado == "SIN_CARGO":
                raise ValueError(
                    "Esta liquidación no requiere pago."
                )

            if liquidacion.estado != "PENDIENTE":
                raise ValueError(
                    "La liquidación no está pendiente de pago."
                )

            pago_existente = (
                self.sesion.query(PagoModelo)
                .filter(
                    PagoModelo.liquidacion_id == liquidacion_id
                )
                .first()
            )

            if pago_existente is not None:
                raise ValueError(
                    "Esta liquidación ya se encuentra pagada."
                )

            estancia = self.sesion.get(
                EstanciaModelo,
                liquidacion.estancia_id,
            )

            if estancia is None:
                raise ValueError(
                    "No se encontró la estancia de la liquidación."
                )

            placa = estancia.placa
            valor = Decimal(str(liquidacion.valor_total))

        else:
            cobro = (
                self.sesion.query(CobroModelo)
                .filter(CobroModelo.id == cobro_id)
                .first()
            )

            if cobro is None:
                raise ValueError("El cobro no existe.")

            pago_existente = (
                self.sesion.query(PagoModelo)
                .filter(PagoModelo.cobro_id == cobro_id)
                .first()
            )

            if pago_existente is not None:
                raise ValueError("Este cobro ya se encuentra pagado.")

            placa = cobro.placa
            valor = Decimal(str(cobro.valor_tarifa))

        if valor <= 0:
            raise ValueError(
                "El valor de la operación debe ser mayor que cero."
            )

        # Crear y guardar la orden interna antes de llamar al proveedor.
        if orden is None:
            orden_id = uuid4()
            external_reference = str(orden_id)

            orden = OrdenMercadoPagoModelo(
                id=orden_id,
                cobro_id=cobro_id,
                liquidacion_id=liquidacion_id,
                external_reference=external_reference,
                estado="CREATING",
                valor=valor,
                moneda="COP",
                clave_idempotencia=clave_idempotencia,
            )

            try:
                self.sesion.add(orden)
                self.sesion.commit()
                self.sesion.refresh(orden)

            except Exception:
                self.sesion.rollback()
                raise

        else:
            # En un reintento se conserva el importe y la referencia
            # originales de la orden.
            if orden.valor != valor:
                raise ValueError(
                    "El valor de la operación cambió respecto "
                    "a la orden original."
                )

            external_reference = orden.external_reference
            valor = Decimal(str(orden.valor))

        datos_orden = {
            "type": "online",
            "processing_mode": "manual",
            "total_amount": f"{valor:.2f}",
            "external_reference": external_reference,
            "description": f"Pago de parqueadero - Placa {placa}",
            "payer": {
                "email": email,
            },
            "items": [
                {
                    "title": f"Servicio de parqueadero - {placa}",
                    "quantity": 1,
                    "unit_price": f"{valor:.2f}",
                }
            ],
        }

        # Se conserva la misma clave de idempotencia en cada reintento.
        respuesta = self.cliente.crear_orden(
            datos=datos_orden,
            clave_idempotencia=clave_idempotencia,
        )

        proveedor_order_id = respuesta.get("id")
        checkout_url = respuesta.get("checkout_url")

        if not proveedor_order_id or not checkout_url:
            raise ValueError(
                "Mercado Pago no devolvió el identificador "
                "o el enlace de checkout."
            )

        orden.proveedor_order_id = str(proveedor_order_id)
        orden.checkout_url = checkout_url
        orden.estado = respuesta.get("status", "CREATED")
        orden.estado_detalle = respuesta.get("status_detail")

        try:
            self.sesion.commit()
            self.sesion.refresh(orden)

        except Exception:
            self.sesion.rollback()
            raise

        return self._respuesta(orden)

    @staticmethod
    def _respuesta(orden: OrdenMercadoPagoModelo) -> dict:
        return {
            "orden_id": orden.id,
            "cobro_id": orden.cobro_id,
            "liquidacion_id": orden.liquidacion_id,
            "estado": orden.estado,
            "valor": orden.valor,
            "moneda": orden.moneda,
            "checkout_url": orden.checkout_url,
            "external_reference": orden.external_reference,
        }
