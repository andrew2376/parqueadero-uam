"""
Registro central de modelos SQLAlchemy.

Los modelos de infraestructura de cada módulo se importarán
aquí para que Alembic pueda detectarlos en las migraciones.
"""

from app.infraestructura.base_datos.conexion import Base  # noqa: F401
from app.modulos.auditoria.infraestructura.auditoria_modelo import AuditoriaModelo  # noqa: F401
from app.modulos.autenticacion.infraestructura.usuario_modelo import UsuarioModelo  # noqa: F401
from app.modulos.carriles.infraestructura.carril_modelo import CarrilModelo  # noqa: F401
from app.modulos.cobros.infraestructura.cobro_modelo import CobroModelo  # noqa: F401
from app.modulos.estancias.infraestructura.estancia_modelo import EstanciaModelo  # noqa: F401
from app.modulos.eventos_lectura.infraestructura.evento_lectura_modelo import EventoLecturaModelo  # noqa: F401
from app.modulos.liquidaciones.infraestructura.detalle_liquidacion_modelo import (  # noqa: F401
    DetalleLiquidacionModelo,
)
from app.modulos.liquidaciones.infraestructura.liquidacion_modelo import LiquidacionModelo  # noqa: F401
from app.modulos.pagos.infraestructura.orden_mercado_pago_modelo import (  # noqa: F401
    OrdenMercadoPagoModelo,
)
from app.modulos.pagos.infraestructura.pago_modelo import PagoModelo  # noqa: F401
from app.modulos.sedes.infraestructura.sede_modelo import SedeModelo  # noqa: F401
from app.modulos.tarifas.infraestructura.tarifa_modelo import TarifaModelo  # noqa: F401
