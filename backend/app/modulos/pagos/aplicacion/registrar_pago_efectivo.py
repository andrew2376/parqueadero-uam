
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modulos.cobros.infraestructura.cobro_modelo import CobroModelo
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import (
    LiquidacionModelo,
)
from app.modulos.pagos.dominio.pago import Pago
from app.modulos.pagos.dominio.pago_repositorio import PagoRepositorio


class RegistrarPagoEfectivo:
    def __init__(
        self,
        repositorio: PagoRepositorio,
        sesion: Session,
    ):
        self.repositorio = repositorio
        self.sesion = sesion

    def ejecutar(
        self,
        cobro_id: UUID | None,
        clave_idempotencia: str,
        valor: Decimal,
        *,
        liquidacion_id: UUID | None = None,
    ) -> Pago:
        clave_idempotencia = clave_idempotencia.strip()

        if not clave_idempotencia:
            raise ValueError("La clave de idempotencia es obligatoria.")

        if valor <= 0:
            raise ValueError("El valor del pago debe ser mayor que cero.")

        if (cobro_id is None) == (liquidacion_id is None):
            raise ValueError(
                "El pago debe estar asociado a un cobro o a una liquidación."
            )

        try:
            pago_existente = (
                self.repositorio.buscar_por_clave_idempotencia(
                    clave_idempotencia
                )
            )

            if pago_existente is not None:
                self._validar_reintento(
                    pago_existente,
                    cobro_id,
                    liquidacion_id,
                    valor,
                )
                return pago_existente

            if liquidacion_id is not None:
                return self._registrar_pago_liquidacion(
                    liquidacion_id,
                    clave_idempotencia,
                    valor,
                )

            return self._registrar_pago_cobro(
                cobro_id,
                clave_idempotencia,
                valor,
            )

        except IntegrityError:
            self.sesion.rollback()

            pago_existente = (
                self.repositorio.buscar_por_clave_idempotencia(
                    clave_idempotencia
                )
            )

            if pago_existente is not None:
                self._validar_reintento(
                    pago_existente,
                    cobro_id,
                    liquidacion_id,
                    valor,
                )
                return pago_existente

            if liquidacion_id is not None:
                pago_existente = (
                    self.repositorio.buscar_por_liquidacion(
                        liquidacion_id
                    )
                )
            else:
                pago_existente = self.repositorio.buscar_por_cobro(
                    cobro_id
                )

            if pago_existente is not None:
                raise ValueError(
                    "Esta liquidación o cobro ya se encuentra pagado."
                ) from None

            raise

        except Exception:
            self.sesion.rollback()
            raise

    def _registrar_pago_liquidacion(
        self,
        liquidacion_id: UUID,
        clave_idempotencia: str,
        valor: Decimal,
    ) -> Pago:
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

        pago_previo = self.repositorio.buscar_por_liquidacion(
            liquidacion_id
        )

        if pago_previo is not None:
            raise ValueError(
                "Esta liquidación ya se encuentra pagada."
            )

        valor_liquidacion = Decimal(str(liquidacion.valor_total))

        if valor != valor_liquidacion:
            raise ValueError(
                "El valor del pago no coincide con el valor congelado "
                "de la liquidación."
            )

        pago = Pago(
            id=uuid4(),
            cobro_id=None,
            liquidacion_id=liquidacion_id,
            medio_pago="EFECTIVO",
            valor=valor,
            fecha_hora_pago=datetime.now().astimezone(),
            clave_idempotencia=clave_idempotencia,
        )

        self.repositorio.guardar(pago)

        liquidacion.estado = "PAGADA"

        self.sesion.commit()

        return pago

    def _registrar_pago_cobro(
        self,
        cobro_id: UUID,
        clave_idempotencia: str,
        valor: Decimal,
    ) -> Pago:
        cobro = (
            self.sesion.query(CobroModelo)
            .filter(CobroModelo.id == cobro_id)
            .first()
        )

        if cobro is None:
            raise ValueError("El cobro no existe.")

        pago_previo = self.repositorio.buscar_por_cobro(cobro_id)

        if pago_previo is not None:
            raise ValueError("Este cobro ya se encuentra pagado.")

        valor_cobro = Decimal(str(cobro.valor_tarifa))

        if valor != valor_cobro:
            raise ValueError(
                "El valor del pago no coincide con el valor del cobro."
            )

        pago = Pago(
            id=uuid4(),
            cobro_id=cobro_id,
            liquidacion_id=None,
            medio_pago="EFECTIVO",
            valor=valor,
            fecha_hora_pago=datetime.now().astimezone(),
            clave_idempotencia=clave_idempotencia,
        )

        self.repositorio.guardar(pago)
        self.sesion.commit()

        return pago

    @staticmethod
    def _validar_reintento(
        pago: Pago,
        cobro_id: UUID | None,
        liquidacion_id: UUID | None,
        valor: Decimal,
    ) -> None:
        if (
            pago.cobro_id != cobro_id
            or pago.liquidacion_id != liquidacion_id
            or pago.valor != valor
        ):
            raise ValueError(
                "La clave de idempotencia ya fue utilizada "
                "con otra operación o valor."
            )
