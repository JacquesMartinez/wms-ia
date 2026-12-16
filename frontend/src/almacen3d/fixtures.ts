import type { Layout } from './types'

/** Layout de prueba: 2 estantes (uno girado 90°), 5 niveles, 2 zonas y 2 pasillos (uno vertical). */
export const LAYOUT_PRUEBA: Layout = {
  version: 3,
  almacen: { largo: 40, ancho: 25, alto: 8, entrada: { x: 0, z: 12 } },
  zonas: [
    { id: 1, codigo: 'A', x: 2, z: 8.5, largo: 12.5, ancho: 8 },
    { id: 2, codigo: 'B', x: 20, z: 2, largo: 4, ancho: 10 },
  ],
  pasillos: [
    { id: 1, zona_id: 1, x1: 2, z1: 11, x2: 14.5, z2: 11, ancho: 3 },
    { id: 2, zona_id: 2, x1: 22, z1: 3, x2: 22, z2: 11, ancho: 2 },
  ],
  estantes: [
    {
      id: 1, pasillo_id: 1, x: 4.25, z: 9, largo: 3.5, fondo: 1, rotacion: 0,
      niveles: [
        { nivel_id: 6, numero: 1, y: 0, alto: 1 },
        { nivel_id: 7, numero: 2, y: 1, alto: 1 },
        { nivel_id: 8, numero: 3, y: 2, alto: 1.5 },
      ],
    },
    {
      id: 2, pasillo_id: 2, x: 20, z: 5, largo: 3, fondo: 1, rotacion: 90,
      niveles: [
        { nivel_id: 20, numero: 1, y: 0, alto: 1.2 },
        { nivel_id: 21, numero: 2, y: 1.2, alto: 1.2 },
      ],
    },
  ],
}
