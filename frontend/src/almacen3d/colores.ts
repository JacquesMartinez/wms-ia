import type { ColorOcupacion } from './types'

/** RN-11 traducido a material. El color llega calculado del backend: aquí no se recalculan umbrales. */
export const COLOR_OCUPACION: Record<ColorOcupacion, string> = {
  verde: '#22a55b',
  amarillo: '#f2c230',
  rojo: '#dc3a2f',
}

export const COLOR_SIN_DATO = '#cbd5e1'
export const COLOR_RESALTADO = '#d946ef'
export const COLOR_SELECCION = '#2563eb'
export const COLOR_POSTE = '#1d4ed8'
export const COLOR_TABLA = '#475569'
export const COLOR_PISO = '#e8edf3'
export const COLOR_PASILLO = '#f8fafc'
export const COLOR_FONDO = '#eef2f7'
export const COLOR_ENTRADA = '#16a34a'

/** Pisos de zona, en tonos suaves para que no compitan con los colores de ocupación. */
export const COLORES_ZONA = ['#dbeafe', '#fef3c7', '#e0e7ff', '#fce7f3', '#dcfce7', '#ede9fe'] as const
