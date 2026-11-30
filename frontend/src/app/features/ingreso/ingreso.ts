import { HttpErrorResponse } from '@angular/common/http';
import {
  Component, DestroyRef, ElementRef, OnInit, afterNextRender, computed, inject, signal, viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { EMPTY, Subscription, catchError, finalize, switchMap } from 'rxjs';
import type { Worker } from 'tesseract.js';
import { clasificarPlaca, normalizarPlaca } from '../../core/models/vehiculo.model';
import { CarrilActivo, Cupo, Direccion, IngresoService } from '../../core/services/ingreso.service';
import {
  cambioRecuadro, compararLecturas, LecturaOCR, muestraRecuadro, prepararVariantes,
  umbralConfianzaOCR, zonaLectura,
} from './placa-ocr';

const mensajesOCR = {
  'sin-texto': 'No se detectó texto en el recuadro. Acerca la placa o mejora la iluminación.',
  invalida: 'El texto detectado no corresponde a una placa válida. Alinea la placa o escríbela.',
  ambigua: 'Se encontraron placas distintas. Verifica y escribe la placa correcta.',
};

@Component({
  selector: 'app-control-ingreso',
  standalone: true,
  templateUrl: './ingreso.html',
  styleUrl: './ingreso.css',
})
export class ControlIngresoComponent implements OnInit {
  private readonly servicio = inject(IngresoService);
  private readonly destruccion = inject(DestroyRef);
  private readonly video = viewChild.required<ElementRef<HTMLVideoElement>>('video');
  private readonly carriles = signal<CarrilActivo[]>([]);
  private consultaCupos?: Subscription;
  private flujo?: MediaStream;
  private ocr?: Worker;
  private rechazarOCR?: (error: unknown) => void;
  private siguienteLectura?: ReturnType<typeof setTimeout>;
  private lecturaAutomatica = false;
  private ultimaPlacaRegistrada = '';
  private ultimoRecuadro?: Uint8ClampedArray;
  private revisionCamara = 0;
  private revisionPlaca = 0;
  private readonly requiereDigitacion = signal(false);
  private intervencionManual = true;

  readonly direccion = signal<Direccion>('ENTRADA');
  readonly sedeId = signal('');
  readonly carrilId = signal('');
  readonly placa = signal('');
  readonly registrando = signal(false);
  readonly capturando = signal(false);
  readonly zonaLectura = zonaLectura;
  readonly diagnosticoOCR = signal<readonly LecturaOCR[]>([]);
  readonly camara = signal<'apagada' | 'conectando' | 'conectada'>('apagada');
  readonly errorCamara = signal('');
  readonly errorCarriles = signal('');
  readonly errorCupos = signal('');
  readonly mensaje = signal('');
  readonly barreraAbierta = signal(false);
  readonly cupos = signal<Cupo[]>([]);
  readonly sedes = computed(() => Array.from(
    new Map(this.carriles().map(carril => [carril.sede_id, carril.nombre_sede])),
    ([id, nombre]) => ({ id, nombre }),
  ));
  readonly carrilesDisponibles = computed(() => this.carriles().filter(carril =>
    carril.sede_id === this.sedeId() && carril.activo &&
    (carril.tipo === 'MIXTO' || carril.tipo === this.direccion()),
  ));
  readonly carril = computed(() => this.carrilesDisponibles().find(c => c.id === this.carrilId()));
  readonly tipo = computed(() => clasificarPlaca(this.placa()));
  readonly puedeRegistrar = computed(() =>
    !!this.carril() && !!this.tipo() && !this.requiereDigitacion()
    && !this.registrando() && !this.capturando(),
  );

  constructor() {
    afterNextRender(() => { void this.activarCamara(); });
    this.destruccion.onDestroy(() => {
      this.apagarCamara();
    });
  }

  ngOnInit(): void {
    this.servicio.listarCarriles().pipe(takeUntilDestroyed(this.destruccion)).subscribe({
      next: carriles => {
        this.carriles.set(carriles);
        if (this.sedes().length === 1) this.seleccionarSede(this.sedes()[0].id);
        if (!carriles.length) this.errorCarriles.set('No hay carriles activos disponibles.');
      },
      error: error => this.errorCarriles.set(this.detalle(error, 'No se pudieron consultar los carriles.')),
    });
  }

  seleccionarDireccion(direccion: Direccion): void {
    if (this.registrando() || this.direccion() === direccion) return;
    const dispositivoAnterior = this.dispositivo();
    const camaraActiva = this.camara() !== 'apagada';
    this.direccion.set(direccion);
    this.ultimaPlacaRegistrada = '';
    this.ultimoRecuadro = undefined;
    this.elegirCarrilUnico();
    this.reiniciarResultado();
    this.errorCamara.set('');
    if (camaraActiva && (this.camara() === 'conectando' || dispositivoAnterior !== this.dispositivo())) {
      void this.activarCamara();
    }
  }

  seleccionarSede(id: string): void {
    if (this.registrando() || this.sedeId() === id) return;
    this.sedeId.set(id);
    this.elegirCarrilUnico();
    this.reiniciarResultado();
    this.cargarCupos();
  }

  seleccionarCarril(id: string): void {
    if (this.registrando() || this.carrilId() === id) return;
    this.carrilId.set(id);
    this.reiniciarResultado();
  }

  editarPlaca(placa: string): void {
    if (this.registrando()) return;
    this.detenerLecturaAutomatica();
    this.intervencionManual = true;
    if (this.requiereDigitacion() && clasificarPlaca(placa)) {
      this.requiereDigitacion.set(false);
      this.errorCamara.set('');
    }
    this.placa.set(placa);
    this.reiniciarResultado();
    if (!placa.trim()) this.iniciarLecturaAutomatica();
  }

  registrar(): void {
    const carril = this.carril();
    if (!carril || !this.puedeRegistrar()) return;
    this.detenerLecturaAutomatica();
    const direccion = this.direccion();
    const placa = normalizarPlaca(this.placa());
    const guardarEvidencia = direccion === 'ENTRADA' && this.intervencionManual;
    this.registrando.set(true);
    this.reiniciarResultado();
    let autorizado = false;
    this.servicio.registrar(direccion, carril, placa).pipe(
      switchMap(resultado => {
        this.barreraAbierta.set(resultado.abierta);
        this.mensaje.set(resultado.mensaje);
        if (!resultado.abierta) return EMPTY;
        autorizado = true;
        this.cargarCupos();
        if (!guardarEvidencia) return EMPTY;
        return this.servicio.guardarLecturaManual(carril, placa).pipe(catchError(() => {
          this.mensaje.set(`${resultado.mensaje} No se pudo confirmar la evidencia manual del ingreso.`);
          return EMPTY;
        }));
      }),
      takeUntilDestroyed(this.destruccion),
      finalize(() => {
        this.registrando.set(false);
        if (!autorizado || this.destruccion.destroyed || this.camara() !== 'conectada') return;
        this.ultimaPlacaRegistrada = placa;
        this.placa.set('');
        this.iniciarLecturaAutomatica();
      }),
    ).subscribe({
      error: error => this.mensaje.set(this.detalle(error, 'No se pudo confirmar el registro con el servidor.')),
    });
  }

  aplicarLecturaOCR(lecturas: readonly LecturaOCR[]): boolean {
    const resultado = compararLecturas(lecturas);
    if (resultado.estado === 'sin-texto') this.ultimaPlacaRegistrada = '';
    if (resultado.estado === 'valida' && resultado.placa === this.ultimaPlacaRegistrada) return false;
    const valida = resultado.estado === 'valida';
    const bajaConfianza = valida && resultado.confianza < umbralConfianzaOCR;
    this.intervencionManual = false;
    this.requiereDigitacion.set(!valida || bajaConfianza);
    this.placa.set(valida ? resultado.placa : '');
    this.errorCamara.set(!valida ? mensajesOCR[resultado.estado] : bajaConfianza
      ? 'Lectura de baja confianza. Digita la placa que verificaste antes de registrar.'
      : '');
    return valida;
  }

  private iniciarLecturaAutomatica(): void {
    if (this.camara() !== 'conectada' || this.registrando()) return;
    this.lecturaAutomatica = true;
    this.programarLectura(0);
  }

  private programarLectura(demora: number): void {
    clearTimeout(this.siguienteLectura);
    if (!this.lecturaAutomatica) return;
    this.siguienteLectura = setTimeout(() => {
      this.siguienteLectura = undefined;
      void this.capturar();
    }, demora);
  }

  private detenerLecturaAutomatica(): void {
    this.lecturaAutomatica = false;
    clearTimeout(this.siguienteLectura);
    this.siguienteLectura = undefined;
  }

  async capturar(): Promise<void> {
    if (this.camara() !== 'conectada' || this.capturando() || this.registrando()) return;
    const video = this.video().nativeElement;
    if (!video.videoWidth || !video.videoHeight) {
      this.programarLectura(250);
      return;
    }
    const revision = this.revisionCamara;
    const revisionPlaca = this.revisionPlaca;
    const capturaVigente = () => revision === this.revisionCamara && revisionPlaca === this.revisionPlaca;
    let reintentar = false;
    let etapa: 'captura' | 'inicio' | 'lectura' = 'captura';
    try {
      const recuadro = muestraRecuadro(video);
      if (this.ultimaPlacaRegistrada && this.ultimoRecuadro
        && !cambioRecuadro(this.ultimoRecuadro, recuadro)) {
        reintentar = true;
        return;
      }
      this.diagnosticoOCR.set([]);
      this.requiereDigitacion.set(true);
      this.capturando.set(true);
      this.errorCamara.set('');
      const variantes = prepararVariantes(video);
      etapa = 'inicio';
      const { createWorker, PSM } = await import('tesseract.js');
      if (!capturaVigente()) return;
      const falloOCR = new Promise<never>((_, reject) => { this.rechazarOCR = reject; });
      const espera = setTimeout(() => this.rechazarOCR?.(new Error('Tiempo de OCR agotado')), 45_000);
      try {
        if (!this.ocr) {
          const recursos = new URL('ocr/', document.baseURI);
          const inicio = createWorker('eng', undefined, {
            workerPath: new URL('worker.min.js', recursos).href,
            workerBlobURL: false,
            corePath: recursos.href,
            langPath: recursos.href,
            errorHandler: error => this.rechazarOCR?.(error),
          });
          try {
            this.ocr = await Promise.race([inicio, falloOCR]);
          } catch (error) {
            void inicio.then(motor => motor.terminate()).catch(() => undefined);
            throw error;
          }
          await Promise.race([this.ocr.setParameters({
            tessedit_char_whitelist: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
            tessedit_pageseg_mode: PSM.SINGLE_LINE,
          }), falloOCR]);
        }
        if (!capturaVigente()) return;
        const motor = this.ocr;
        etapa = 'lectura';
        const lecturas: LecturaOCR[] = [];
        for (const { variante, imagen } of variantes) {
          const lectura = async () => {
            const archivo = await new Promise<Blob>((resolve, reject) => {
              imagen.toBlob(blob => {
                if (blob) resolve(blob);
                else reject(new Error('La cámara no produjo una imagen válida.'));
              }, 'image/png');
            });
            const bytes = new Uint8Array(await archivo.arrayBuffer());
            if (!capturaVigente()) return undefined;
            return motor.recognize(bytes);
          };
          const resultado = await Promise.race([lectura(), falloOCR]);
          if (!capturaVigente()) return;
          if (!resultado) return;
          const { data } = resultado;
          lecturas.push({ variante, texto: data.text, confianza: data.confidence });
          this.diagnosticoOCR.set([...lecturas]);
        }
        const detectada = this.aplicarLecturaOCR(lecturas);
        this.ultimoRecuadro = recuadro;
        if (this.placa() && !this.requiereDigitacion()) {
          this.barreraAbierta.set(false);
          this.mensaje.set('');
        }
        reintentar = !detectada;
      } finally {
        clearTimeout(espera);
        this.rechazarOCR = undefined;
      }
    } catch (error) {
      if (!capturaVigente()) return;
      this.detenerLecturaAutomatica();
      this.cerrarMotor();
      console.warn(`Error de OCR en la etapa de ${etapa}.`, error);
      const mensaje = {
        captura: 'No se pudo preparar la captura de la cámara.',
        inicio: 'No se pudo iniciar el motor OCR.',
        lectura: 'No se pudo procesar la imagen de la placa.',
      }[etapa];
      this.errorCamara.set(`${mensaje} Puedes digitar la placa.`);
    } finally {
      if (!this.destruccion.destroyed) {
        this.capturando.set(false);
        if (reintentar || !capturaVigente()) this.programarLectura(700);
      }
    }
  }

  private dispositivo(): string | null {
    try {
      return localStorage.getItem(`uam.camara.${this.direccion().toLowerCase()}`);
    } catch {
      return null;
    }
  }

  private async activarCamara(): Promise<void> {
    this.apagarCamara();
    this.errorCamara.set('');
    if (!navigator.mediaDevices?.getUserMedia) {
      this.errorCamara.set('La cámara requiere un navegador compatible y una conexión segura.');
      return;
    }
    const revision = this.revisionCamara;
    const dispositivo = this.dispositivo();
    this.camara.set('conectando');
    try {
      const flujo = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: dispositivo ? { deviceId: { exact: dispositivo } } : { facingMode: 'environment' },
      });
      if (revision !== this.revisionCamara) {
        flujo.getTracks().forEach(pista => pista.stop());
        return;
      }
      this.flujo = flujo;
      for (const pista of flujo.getVideoTracks()) {
        pista.addEventListener('ended', () => {
          if (this.flujo !== flujo) return;
          this.apagarCamara();
          this.errorCamara.set('Se perdió la conexión con la cámara.');
        }, { once: true });
      }
      const video = this.video().nativeElement;
      video.srcObject = flujo;
      await video.play();
      if (revision === this.revisionCamara) {
        this.camara.set('conectada');
        this.iniciarLecturaAutomatica();
      }
    } catch (error) {
      if (revision !== this.revisionCamara) return;
      this.apagarCamara();
      this.errorCamara.set(error instanceof DOMException && error.name === 'NotAllowedError'
        ? 'Permite el acceso a la cámara en el navegador.'
        : 'No se pudo conectar la cámara. Comprueba que esté disponible.');
    }
  }

  private apagarCamara(): void {
    this.revisionCamara++;
    this.ultimoRecuadro = undefined;
    this.detenerLecturaAutomatica();
    this.rechazarOCR?.(new Error('La cámara se cerró.'));
    this.cerrarMotor();
    this.flujo?.getTracks().forEach(pista => pista.stop());
    this.flujo = undefined;
    this.camara.set('apagada');
    if (!this.destruccion.destroyed) this.video().nativeElement.srcObject = null;
  }

  private cerrarMotor(): void {
    void this.ocr?.terminate().catch(() => undefined);
    this.ocr = undefined;
  }

  private elegirCarrilUnico(): void {
    const carriles = this.carrilesDisponibles();
    this.carrilId.set(carriles.length === 1 ? carriles[0].id : '');
  }

  private reiniciarResultado(): void {
    this.revisionPlaca++;
    this.barreraAbierta.set(false);
    this.mensaje.set('');
  }

  private cargarCupos(): void {
    this.consultaCupos?.unsubscribe();
    this.cupos.set([]);
    this.errorCupos.set('');
    if (!this.sedeId()) return;
    this.consultaCupos = this.servicio.consultarCupos(this.sedeId()).pipe(
      takeUntilDestroyed(this.destruccion),
    ).subscribe({
      next: cupos => this.cupos.set(cupos),
      error: error => this.errorCupos.set(this.detalle(error, 'No se pudieron consultar los cupos.')),
    });
  }

  private detalle(error: unknown, alternativa: string): string {
    if (error instanceof HttpErrorResponse) {
      return typeof error.error?.detail === 'string' ? error.error.detail : alternativa;
    }
    return error instanceof Error ? error.message : alternativa;
  }
}
