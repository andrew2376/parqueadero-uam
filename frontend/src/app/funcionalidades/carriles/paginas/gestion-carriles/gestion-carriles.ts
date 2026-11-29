
import {
  Component,
  OnInit,
  inject,
  ChangeDetectorRef
} from '@angular/core';

import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';

import { CarrilService } from '../../servicios/carril.service';

import {
  Carril,
  CrearCarril
} from '../../modelos/carril.model';

@Component({
  selector: 'app-gestion-carriles',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './gestion-carriles.html',
  styleUrl: './gestion-carriles.css'
})
export class GestionCarriles implements OnInit {

  private readonly carrilService = inject(CarrilService);
  private readonly cdr = inject(ChangeDetectorRef);

  readonly sedeId = '03793b27-4b34-42ea-9bb0-28f8bc5b330d';

  carriles: Carril[] = [];

  cargando = true;
  guardando = false;
  error = '';

  mostrarFormulario = false;
  carrilEditando: string | null = null;

  formulario: CrearCarril = this.nuevoFormulario();

  // Inicialización del componente

  ngOnInit(): void {
    this.listarCarriles();
  }

  // Consultar carriles de la sede

  listarCarriles(): void {
    this.cargando = true;
    this.error = '';

    this.cdr.markForCheck();

    this.carrilService.listarPorSede(this.sedeId).subscribe({
      next: (respuesta) => {
        this.carriles = respuesta;
        this.cargando = false;
        this.error = '';

        console.log('Carriles cargados:', this.carriles);

        this.cdr.markForCheck();
      },
      error: (error) => {
        console.error('Error al cargar carriles:', error);

        this.carriles = [];
        this.cargando = false;
        this.error = 'No fue posible cargar los carriles.';

        this.cdr.markForCheck();
      }
    });
  }

  // Formulario

  nuevoFormulario(): CrearCarril {
    return {
      sede_id: this.sedeId,
      nombre: '',
      tipo: 'ENTRADA'
    };
  }

  abrirFormulario(): void {
    this.carrilEditando = null;
    this.formulario = this.nuevoFormulario();
    this.mostrarFormulario = true;

    this.cdr.markForCheck();
  }

  editarCarril(carril: Carril): void {
    this.carrilEditando = carril.id;

    this.formulario = {
      sede_id: carril.sede_id,
      nombre: carril.nombre,
      tipo: carril.tipo
    };

    this.mostrarFormulario = true;

    this.cdr.markForCheck();
  }

  // Crear o actualizar carril

  guardarCarril(): void {
    if (!this.formulario.nombre.trim()) {
      this.error = 'El nombre del carril es obligatorio.';
      this.cdr.markForCheck();
      return;
    }

    this.guardando = true;
    this.error = '';

    this.cdr.markForCheck();

    const operacion = this.carrilEditando
      ? this.carrilService.actualizar(
          this.carrilEditando,
          this.formulario
        )
      : this.carrilService.crear(this.formulario);

    operacion.subscribe({
      next: () => {
        this.guardando = false;
        this.mostrarFormulario = false;

        this.cdr.markForCheck();

        this.listarCarriles();
      },
      error: (error) => {
        console.error('Error al guardar carril:', error);

        this.guardando = false;
        this.error = 'No fue posible guardar el carril.';

        this.cdr.markForCheck();
      }
    });
  }

  // Cambiar estado del carril

  cambiarEstado(carril: Carril): void {
    this.carrilService
      .cambiarEstado(carril.id, !carril.activo)
      .subscribe({
        next: () => {
          this.cdr.markForCheck();
          this.listarCarriles();
        },
        error: (error) => {
          console.error('Error al cambiar estado:', error);

          this.error = 'No fue posible cambiar el estado del carril.';

          this.cdr.markForCheck();
        }
      });
  }

  // Cancelar formulario

  cancelarFormulario(): void {
    this.mostrarFormulario = false;
    this.carrilEditando = null;
    this.formulario = this.nuevoFormulario();
    this.error = '';

    this.cdr.markForCheck();
  }
}
