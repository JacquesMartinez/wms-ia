import { ArrowDownToLine, ArrowLeftRight, ArrowUpFromLine, Undo2, type LucideIcon } from 'lucide-react'
import type { TipoMovimiento } from '../../api/dashboard'

export const ETIQUETA_TIPO: Record<TipoMovimiento, string> = { ENTRADA: 'Entrada', SALIDA: 'Salida', TRASLADO: 'Traslado', AJUSTE: 'Ajuste' }
export const ICONO_TIPO: Record<TipoMovimiento, LucideIcon> = { ENTRADA: ArrowDownToLine, SALIDA: ArrowUpFromLine, TRASLADO: ArrowLeftRight, AJUSTE: Undo2 }

/** El valor de la API va en mayúsculas; se lee mejor como palabra normal. */
export const COMO_PALABRA = 'inline-block lowercase first-letter:uppercase'
