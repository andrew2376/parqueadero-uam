import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { API_BASE_URL } from '../../core/api.config';
import { CajaComponent } from './caja';

describe('Consulta de liquidaciones en Caja', () => {
  let fixture: ComponentFixture<CajaComponent>;
  let http: HttpTestingController;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      imports: [CajaComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(CajaComponent);
    await fixture.whenStable();
  });

  afterEach(() => http.verify());

  async function consultarPlaca() {
    const input: HTMLInputElement = fixture.nativeElement.querySelector('#placa');
    input.value = 'abc123';
    input.dispatchEvent(new Event('input'));
    const form: HTMLFormElement = fixture.nativeElement.querySelector('form');
    form.dispatchEvent(new Event('submit', { cancelable: true }));
    await fixture.whenStable();
    expect(form.textContent).toContain('Consultando...');
    return http.expectOne(request =>
      request.url === `${API_BASE_URL}/pagos/liquidaciones/consulta`
      && request.params.get('placa') === 'ABC123',
    );
  }

  it('muestra el resultado cuando la API devuelve la liquidación', async () => {
    (await consultarPlaca()).flush({
      estancia_id: 'estancia',
      liquidacion_id: 'liquidacion',
      sede_id: 'sede',
      sede_nombre: 'Sede UAM',
      placa: 'ABC123',
      fecha_hora_entrada: '2026-11-29T22:00:00Z',
      fecha_hora_corte: '2026-11-29T22:30:00Z',
      valor_total: 3000,
      estado_liquidacion: 'PENDIENTE',
      requiere_pago: true,
      sin_cargo: false,
      pagado: false,
      pago_id: null,
      fecha_hora_pago: null,
      vehiculo_dentro: true,
    });
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('Sede UAM');
    expect(fixture.nativeElement.textContent).not.toContain('Consultando...');
  });

  it('muestra el error del servidor y habilita otra consulta', async () => {
    const detalle = 'No se encontró una estancia activa para la placa ABC123.';
    (await consultarPlaca()).flush({ detail: detalle }, { status: 404, statusText: 'Not Found' });
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('[role="alert"]').textContent).toContain(detalle);
    expect(fixture.nativeElement.querySelector('button[type="submit"]').disabled).toBe(false);
  });
});
