/** Campos de `datos` distintos de `original`: un PATCH así no pisa lo que otra persona editó mientras tanto. */
export function diferencias<T extends object>(original: T, datos: T): Partial<T> {
  return Object.fromEntries(Object.entries(datos).filter(([k, v]) => original[k as keyof T] !== v)) as Partial<T>
}
