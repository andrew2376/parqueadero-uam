
import hashlib
import hmac
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modulos.cobros.infraestructura.cobro_modelo import CobroModelo
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import (
    LiquidacionModelo,
)
from app.modulos.pagos.infraestructura.orden_mercado_pago_modelo import (
    OrdenMercadoPagoModelo,
)
from app.modulos.pagos.infraestructura.pago_modelo import PagoModelo


class ConfirmarPagoMercadoPago:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    @staticmethod
    def validar_firma(
        data_id: str,
        firma: str | None,
        request_id: str | None,
        secreto: str | None,
    ) -> bool:
        if not all((data_id, firma, request_id, secreto)):
            return False

        partes = {}
        for elemento in firma.split(","):
            clave, separador, valor = elemento.strip().partition("=")
            if separador:
                partes[clave] = valor

        timestamp = partes.get("ts")
        firma_recibida = partes.get("v1")

        if not timestamp or not firma_recibida:
            return False

        manifest = (
            f"id:{data_id.lower()};"
            f"request-id:{request_id};"
            f"ts:{timestamp};"
        )

        firma_esperada = hmac.new(
            secreto.encode("utf-8"),
            manifest.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(firma_esperada, firma_recibida)

    def ejecutar(
        self,
        proveedor_order_id: str,
        datos_proveedor: dict,
    ) -> dict:
        try:
            orden = (
                self.sesion.query(OrdenMercadoPagoModelo)
                .filter(
                    OrdenMercadoPagoModelo.proveedor_order_id
                    == proveedor_order_id
                )
                .with_for_update()
                .first()
            )

            if orden is None:
                raise ValueError("No existe una orden interna para esta orden.")

            if str(datos_proveedor.get("id")) != proveedor_order_id:
                raise ValueError("El identificador de la orden no coincide.")

            if (
                datos_proveedor.get("external_reference")
                != orden.external_reference
            ):
                raise ValueError("La referencia externa no coincide.")

            valor_orden = Decimal(str(datos_proveedor.get("total_amount", "0")))
            valor_pagado = Decimal(
                str(datos_proveedor.get("total_paid_amount", "0"))
            )

            if valor_orden != Decimal(str(orden.valor)):
                raise ValueError("El importe de la orden no coincide.")

            if datos_proveedor.get("currency_id") != orden.moneda:
                raise ValueError("La moneda de la orden no coincide.")

            pagos_proveedor = (
                datos_proveedor.get("transactions", {}).get("payments", [])
            )

            pago_acreditado = (
                datos_proveedor.get("status") == "processed"
                and datos_proveedor.get("status_detail") == "accredited"
                and bool(pagos_proveedor)
                and all(
                    pago.get("status") == "processed"
                    and pago.get("status_detail") == "accredited"
                    for pago in pagos_proveedor
                )
                and sum(
                    (
                        Decimal(str(pago.get("paid_amount", "0")))
                        for pago in pagos_proveedor
                    ),
                    Decimal("0"),
                ) == valor_pagado
                and valor_pagado == Decimal(str(orden.valor))
            )

            orden.estado = str(datos_proveedor.get("status", "UNKNOWN"))
            orden.estado_detalle = datos_proveedor.get("status_detail")

            if not pago_acreditado:
                self.sesion.commit()
                return {
                    "confirmado": False,
                    "estado": orden.estado,
                    "mensaje": "La orden todavía no tiene un pago acreditado.",
                }

            clave_pago = f"mercado-pago-order:{proveedor_order_id}"

            pago_existente = (
                self.sesion.query(PagoModelo)
                .filter(
                    PagoModelo.clave_idempotencia == clave_pago
                )
                .first()
            )

            if pago_existente is not None:
                self.sesion.commit()
                return {
                    "confirmado": True,
                    "pago_id": str(pago_existente.id),
                    "mensaje": "El pago ya había sido registrado.",
                }

            if orden.liquidacion_id is not None:
                liquidacion = (
                    self.sesion.query(LiquidacionModelo)
                    .filter(
                        LiquidacionModelo.id == orden.liquidacion_id
                    )
                    .with_for_update()
                    .first()
                )

                if liquidacion is None:
                    raise ValueError("No existe la liquidación asociada.")

                if Decimal(str(liquidacion.valor_total)) != valor_pagado:
                    raise ValueError(
                        "El pago no coincide con el valor congelado."
                    )

                if liquidacion.estado == "PAGADA":
                    raise ValueError(
                        "La liquidación ya fue pagada mediante otra operación."
                    )

                if liquidacion.estado != "PENDIENTE":
                    raise ValueError(
                        "La liquidación ya no está pendiente de pago."
                    )

                pago = PagoModelo(
                    id=uuid4(),
                    cobro_id=None,
                    liquidacion_id=liquidacion.id,
                    medio_pago="MERCADO_PAGO",
                    valor=valor_pagado,
                    fecha_hora_pago=datetime.now().astimezone(),
                    clave_idempotencia=clave_pago,
                )

                liquidacion.estado = "PAGADA"

            else:
                cobro = self.sesion.get(CobroModelo, orden.cobro_id)

                if cobro is None:
                    raise ValueError("No existe el cobro asociado.")

                if Decimal(str(cobro.valor_tarifa)) != valor_pagado:
                    raise ValueError("El pago no coincide con el valor del cobro.")

                pago = PagoModelo(
                    id=uuid4(),
                    cobro_id=cobro.id,
                    liquidacion_id=None,
                    medio_pago="MERCADO_PAGO",
                    valor=valor_pagado,
                    fecha_hora_pago=datetime.now().astimezone(),
                    clave_idempotencia=clave_pago,
                )

            self.sesion.add(pago)
            self.sesion.commit()

            return {
                "confirmado": True,
                "pago_id": str(pago.id),
                "mensaje": "Pago acreditado y registrado correctamente.",
            }

        except IntegrityError:
            self.sesion.rollback()
            pago_existente = (
                self.sesion.query(PagoModelo)
                .filter(
                    PagoModelo.clave_idempotencia
                    == f"mercado-pago-order:{proveedor_order_id}"
                )
                .first()
            )

            if pago_existente is not None:
                return {
                    "confirmado": True,
                    "pago_id": str(pago_existente.id),
                    "mensaje": "El pago ya había sido registrado.",
                }

            raise

        except Exception:
            self.sesion.rollback()
            raise
