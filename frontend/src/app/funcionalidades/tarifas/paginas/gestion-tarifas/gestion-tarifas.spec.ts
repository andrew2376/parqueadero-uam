import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { API_BASE_URL } from '../../../../core/api.config';
import { GestionTarifas } from './gestion-tarifas';

describe('Sede en Gestión de tarifas', () => {
  it('consulta y prepara nuevas versiones para la sede que devuelve el panel', async () => {
    TestBed.configureTestingModule({
      imports: [GestionTarifas],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(GestionTarifas);
    await fixture.whenStable();
    const pantalla = fixture.componentInstance;
    expect(fixture.nativeElement.querySelector('.encabezado button').disabled).toBe(true);

    http.expectOne(`${API_BASE_URL}/panel/resumen`).flush({
      sede_id: 'sede-del-servidor',
      sede_nombre: 'Parqueadero UAM',
    });
    http.expectOne(`${API_BASE_URL}/tarifas/sede/sede-del-servidor`).flush([]);
    await fixture.whenStable();

    expect(fixture.nativeElement.querySelector('.encabezado').textContent).toContain('Parqueadero UAM');
    pantalla.abrirFormulario();
    expect(pantalla.formulario.sede_id).toBe('sede-del-servidor');
    http.verify();
  });
});
