
import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectorRef, Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { finalize } from 'rxjs/operators';

import {
  CajaService,
  LiquidacionConsulta,
  PagoRegistrado,
  OrdenMercadoPagoRespuesta
} from '../../core/services/caja.service';

type MedioPago = 'EFECTIVO' | 'MERCADO_PAGO';

@Component({
  selector: 'app-caja',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './caja.html',
  styleUrls: ['./caja.css']
})
export class CajaComponent {
  placa = '';
  efectivoRecibido: number | null = null;
  correoMercadoPago = '';

  medioPagoSeleccionado: MedioPago = 'EFECTIVO';

  liquidacion: LiquidacionConsulta | null = null;
  pagoRegistrado: PagoRegistrado | null = null;
  ordenMercadoPago: OrdenMercadoPagoRespuesta | null = null;

  consultando = false;
  procesandoPago = false;
  verificandoPago = false;

  mensajeError = '';
  mensajeExito = '';

  private claveIdempotenciaEfectivo = '';
  private claveIdempotenciaMercadoPago = '';

  constructor(
    private readonly cajaService: CajaService,
    private readonly cambios: ChangeDetectorRef,
  ) {}

  get totalCobro(): number {
    return this.liquidacion
      ? Number(this.liquidacion.valor_total)
      : 0;
  }

  get cambio(): number {
    if (this.efectivoRecibido === null) {
      return 0;
    }

    return Math.max(0, this.efectivoRecibido - this.totalCobro);
  }

  get efectivoInsuficiente(): boolean {
    return (
      this.efectivoRecibido !== null &&
      this.efectivoRecibido < this.totalCobro
    );
  }

  get puedeConfirmarPago(): boolean {
    return (
      !!this.liquidacion &&
      this.liquidacion.requiere_pago &&
      !this.liquidacion.pagado &&
      !this.liquidacion.sin_cargo &&
      !this.procesandoPago &&
      this.efectivoRecibido !== null &&
      this.efectivoRecibido >= this.totalCobro &&
      this.efectivoRecibido > 0
    );
  }

  get puedeCrearOrdenMercadoPago(): boolean {
    return (
      !!this.liquidacion &&
      this.liquidacion.requiere_pago &&
      !this.liquidacion.pagado &&
      !this.liquidacion.sin_cargo &&
      !this.procesandoPago &&
      this.esCorreoValido(this.correoMercadoPago)
    );
  }

  consultarCobro(): void {
    if (this.consultando || this.procesandoPago || this.verificandoPago) return;

    const placaNormalizada = this.placa.trim().toUpperCase();

    if (!/^[A-Z0-9]{5,10}$/.test(placaNormalizada)) {
      this.limpiarMensajes();
      this.mensajeError =
        'Ingresa una placa válida de entre 5 y 10 caracteres.';
      return;
    }

    this.consultando = true;
    this.liquidacion = null;
    this.pagoRegistrado = null;
    this.ordenMercadoPago = null;
    this.efectivoRecibido = null;
    this.claveIdempotenciaEfectivo = '';
    this.claveIdempotenciaMercadoPago = '';
    this.limpiarMensajes();

    this.cajaService.consultarLiquidacion(placaNormalizada)
      .pipe(
        finalize(() => {
          this.consultando = false;
          this.cambios.markForCheck();
        })
      )
      .subscribe({
        next: (respuesta) => {
          this.procesarLiquidacionConsultada(respuesta);
        },
        error: (error) => {
          this.mensajeError = this.detalleConsulta(error);
        }
      });
  }

  confirmarPago(): void {
    if (!this.liquidacion || !this.puedeConfirmarPago) {
      return;
    }

    if (!this.claveIdempotenciaEfectivo) {
      this.claveIdempotenciaEfectivo = this.generarClaveIdempotencia();
    }

    this.procesandoPago = true;
    this.limpiarMensajes();

    this.cajaService.registrarPagoEfectivo({
      liquidacion_id: this.liquidacion.liquidacion_id,
      clave_idempotencia: this.claveIdempotenciaEfectivo,
      valor: this.liquidacion.valor_total
    })
      .pipe(
        finalize(() => {
          this.procesandoPago = false;
          this.cambios.markForCheck();
        })
      )
      .subscribe({
        next: (respuesta) => {
          this.pagoRegistrado = respuesta;

          if (this.liquidacion) {
            this.liquidacion = {
              ...this.liquidacion,
              pagado: true,
              requiere_pago: false,
              estado_liquidacion: 'PAGADA',
              pago_id: respuesta.id,
              fecha_hora_pago: respuesta.fecha_hora_pago
            };
          }

          this.mensajeExito = '¡Pago en efectivo registrado correctamente!';
        },
        error: (error) => {
          this.mensajeError =
            error.error?.detail ||
            'No fue posible registrar el pago. Puedes volver a intentarlo.';
        }
      });
  }

  crearOrdenMercadoPago(): void {
    if (!this.liquidacion || !this.puedeCrearOrdenMercadoPago) {
      return;
    }

    if (!this.claveIdempotenciaMercadoPago) {
      this.claveIdempotenciaMercadoPago = this.generarClaveIdempotencia();
    }

    this.procesandoPago = true;
    this.limpiarMensajes();

    this.cajaService.crearOrdenMercadoPago({
      liquidacion_id: this.liquidacion.liquidacion_id,
      email: this.correoMercadoPago.trim().toLowerCase(),
      clave_idempotencia: this.claveIdempotenciaMercadoPago
    })
      .pipe(
        finalize(() => {
          this.procesandoPago = false;
          this.cambios.markForCheck();
        })
      )
      .subscribe({
        next: (respuesta) => {
          this.ordenMercadoPago = respuesta;

          if (!respuesta.checkout_url) {
            this.mensajeError =
              'La orden fue creada, pero el backend no devolvió un enlace de pago.';
            return;
          }

          this.mensajeExito =
            'Orden creada correctamente. Te estamos dirigiendo a Mercado Pago.';

          window.location.assign(respuesta.checkout_url);
        },
        error: (error) => {
          this.mensajeError = error.status === 502
            ? 'Mercado Pago no está disponible en este momento. Puedes registrar el pago en efectivo.'
            : error.error?.detail || 'No fue posible crear la orden de Mercado Pago. Intenta nuevamente.';
        }
      });
  }

  verificarEstadoPago(): void {
    if (!this.liquidacion || this.verificandoPago) {
      return;
    }

    this.verificandoPago = true;
    this.limpiarMensajes();

    this.cajaService.consultarLiquidacion(this.liquidacion.placa)
      .pipe(
        finalize(() => {
          this.verificandoPago = false;
          this.cambios.markForCheck();
        })
      )
      .subscribe({
        next: (respuesta) => {
          this.procesarLiquidacionConsultada(respuesta);

          if (respuesta.pagado) {
            this.mensajeExito =
              '¡El backend confirmó que la liquidación está pagada!';
          } else {
            this.mensajeExito =
              'El pago todavía no aparece confirmado. Puedes verificar nuevamente en unos momentos.';
          }
        },
        error: (error) => {
          this.mensajeError =
            error.error?.detail ||
            'No fue posible verificar el estado del pago.';
        }
      });
  }

  seleccionarMedioPago(medio: MedioPago): void {
    this.medioPagoSeleccionado = medio;
    this.limpiarMensajes();
  }

  nuevaConsulta(): void {
    this.placa = '';
    this.liquidacion = null;
    this.pagoRegistrado = null;
    this.ordenMercadoPago = null;
    this.efectivoRecibido = null;
    this.correoMercadoPago = '';
    this.medioPagoSeleccionado = 'EFECTIVO';
    this.claveIdempotenciaEfectivo = '';
    this.claveIdempotenciaMercadoPago = '';
    this.limpiarMensajes();
  }

  formatearMoneda(valor: number | string): string {
    return new Intl.NumberFormat('es-CO', {
      style: 'currency',
      currency: 'COP',
      maximumFractionDigits: 0
    }).format(Number(valor));
  }

  formatearFecha(fecha: string | null): string {
    if (!fecha) {
      return 'No registrada';
    }

    return new Date(fecha).toLocaleString('es-CO');
  }

  private procesarLiquidacionConsultada(
    respuesta: LiquidacionConsulta
  ): void {
    this.liquidacion = respuesta;
    this.placa = respuesta.placa;

    if (respuesta.pagado) {
      this.mensajeExito =
        'Esta liquidación ya se encuentra pagada.';
    } else if (respuesta.sin_cargo) {
      this.mensajeExito =
        'Esta estancia no tiene ningún valor pendiente. Es SIN CARGO.';
    } else {
      this.mensajeExito =
        'Liquidación consultada correctamente. El valor quedó congelado.';
    }
  }

  private esCorreoValido(correo: string): boolean {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo.trim());
  }

  private generarClaveIdempotencia(): string {
    return crypto.randomUUID();
  }

  private limpiarMensajes(): void {
    this.mensajeError = '';
    this.mensajeExito = '';
  }

  private detalleConsulta(error: unknown): string {
    if (error instanceof HttpErrorResponse) {
      if (error.status === 0) return 'La API no respondió. Comprueba la conexión y vuelve a consultar.';
      if (error.status === 401) return 'La sesión expiró. Vuelve a iniciar sesión.';
      if (error.status === 403) return 'Tu cuenta no tiene permiso para consultar liquidaciones.';
      const detalle = error.error?.detail;
      if (typeof detalle === 'string' && detalle.trim()) return detalle;
    }
    return 'No fue posible consultar la liquidación. Verifica la placa e intenta nuevamente.';
  }
}
