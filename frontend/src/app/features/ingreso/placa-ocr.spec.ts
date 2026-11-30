import { compararLecturas, LecturaOCR } from './placa-ocr';

import { cambioRecuadro } from './placa-ocr';

function lecturas(original: string, nitida = '', umbral = ''): LecturaOCR[] {
  return [
    { variante: 'original', texto: original },
    { variante: 'contraste y nitidez', texto: nitida },
    { variante: 'umbral', texto: umbral },
  ];
}

describe('Comparación de lecturas OCR', () => {
  it('ignora cambios pequeños del recuadro y detecta un cambio de escena', () => {
    const anterior = new Uint8ClampedArray(32 * 16 * 4).fill(100);
    const estable = new Uint8ClampedArray(anterior.length).fill(108);
    const placaRetirada = anterior.slice();
    placaRetirada.fill(180, 0, 90 * 4);

    expect(cambioRecuadro(anterior, anterior)).toBe(false);
    expect(cambioRecuadro(anterior, estable)).toBe(false);
    expect(cambioRecuadro(anterior, placaRetirada)).toBe(true);
  });
  it('propone una placa de carro que solo se distingue en una variante', () => {
    expect(compararLecturas(lecturas('', 'abc-123\n', ''))).toEqual({
      estado: 'valida', placa: 'ABC123', confianza: 0,
    });
  });

  it('conserva la confianza menor para una candidata de moto repetida', () => {
    const variantes = lecturas('ABC12D', 'ABC12D');
    variantes[0].confianza = 95;
    variantes[1].confianza = 60;
    expect(compararLecturas(variantes)).toEqual({
      estado: 'valida', placa: 'ABC12D', confianza: 60,
    });
  });

  it('distingue ausencia de texto', () => {
    expect(compararLecturas(lecturas('\n', '\t', ' '))).toEqual({ estado: 'sin-texto' });
  });

  it('respalda dos lecturas altas coincidentes aunque la tercera sea débil', () => {
    const variantes = lecturas('ABC123', 'ABC123', 'ABC123');
    variantes[0].confianza = 90;
    variantes[1].confianza = 81;
    variantes[2].confianza = 55;
    expect(compararLecturas(variantes)).toEqual({
      estado: 'valida', placa: 'ABC123', confianza: 81,
    });
  });

  it('rechaza texto inválido sin convertir letras en números', () => {
    expect(compararLecturas(lecturas('ABCO23', 'XABC123X', 'AB1 123'))).toEqual({ estado: 'invalida' });
  });

  it('no sugiere una placa si las variantes discrepan, aunque dos coincidan', () => {
    expect(compararLecturas(lecturas('ABC123', 'ABC123', 'ABC12D'))).toEqual({ estado: 'ambigua' });
  });
});
