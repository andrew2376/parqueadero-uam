
import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_BASE_URL } from '../api.config';

export interface LiquidacionConsulta {
  estancia_id: string;
  liquidacion_id: string;
  sede_id: string;
  sede_nombre: string;
  placa: string;
  fecha_hora_entrada: string;
  fecha_hora_corte: string;
  valor_total: string | number;
  estado_liquidacion: string;
  requiere_pago: boolean;
  sin_cargo: boolean;
  pagado: boolean;
  pago_id: string | null;
  fecha_hora_pago: string | null;
  vehiculo_dentro: boolean;
}

export interface PagoEfectivoSolicitud {
  liquidacion_id: string;
  clave_idempotencia: string;
  valor: string | number;
}

export interface PagoRegistrado {
  id: string;
  cobro_id: string | null;
  liquidacion_id: string | null;
  medio_pago: string;
  valor: string | number;
  fecha_hora_pago: string;
  clave_idempotencia: string;
}

export interface OrdenMercadoPagoSolicitud {
  liquidacion_id: string;
  email: string;
  clave_idempotencia: string;
}

export interface OrdenMercadoPagoRespuesta {
  orden_id: string;
  cobro_id: string | null;
  liquidacion_id: string | null;
  estado: string;
  valor: string | number;
  moneda: string;
  checkout_url: string | null;
  external_reference: string;
}

@Injectable({
  providedIn: 'root'
})
export class CajaService {
  private readonly apiUrl = `${API_BASE_URL}/pagos`;

  constructor(private http: HttpClient) {}

  consultarLiquidacion(placa: string): Observable<LiquidacionConsulta> {
    const params = new HttpParams().set(
      'placa',
      placa.trim().toUpperCase()
    );

    return this.http.get<LiquidacionConsulta>(
      `${this.apiUrl}/liquidaciones/consulta`,
      { params, timeout: 15_000 }
    );
  }

  registrarPagoEfectivo(
    datos: PagoEfectivoSolicitud
  ): Observable<PagoRegistrado> {
    return this.http.post<PagoRegistrado>(
      `${this.apiUrl}/efectivo`,
      datos
    );
  }

  crearOrdenMercadoPago(
    datos: OrdenMercadoPagoSolicitud
  ): Observable<OrdenMercadoPagoRespuesta> {
    return this.http.post<OrdenMercadoPagoRespuesta>(
      `${this.apiUrl}/mercado-pago/ordenes`,
      datos
    );
  }
}
