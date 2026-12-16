/** Clases compartidas. Los controles miden 48 px de alto: se usan de pie y con tablet (specs/ux-ui.md). */
const control = 'min-h-12 rounded-control text-base transition-colors'

/** Sin margen: para un campo dentro de una fila. */
export const campoEnFila = `${control} w-full border border-borde bg-white px-3.5 text-tinta placeholder:text-tinta-tenue hover:border-tinta-tenue focus:border-marca-500 focus:ring-3 focus:ring-marca-100 focus:outline-none`
export const campo = `${campoEnFila} mt-1.5`
export const areaTexto = `${campo} py-3`
export const etiqueta = 'block text-sm font-medium text-tinta-suave'

const boton = `${control} inline-flex shrink-0 items-center justify-center gap-2 px-4 text-[0.9375rem] font-medium disabled:opacity-50`
export const botonPrimario = `${boton} bg-marca-600 text-white enabled:hover:bg-marca-700`
export const botonSecundario = `${boton} border border-borde bg-white text-tinta enabled:hover:bg-lienzo`
export const botonPeligro = `${boton} bg-red-700 text-white enabled:hover:bg-red-800`
/** Solo ícono: siempre con aria-label y title. */
export const botonIcono = 'flex size-12 shrink-0 items-center justify-center rounded-control text-tinta-tenue transition-colors hover:bg-lienzo hover:text-tinta'
/** Enlaces con aspecto de botón (no tienen :enabled). */
export const enlacePrimario = `${boton} bg-marca-600 text-white hover:bg-marca-700`
export const enlaceSecundario = `${boton} border border-borde bg-white text-tinta hover:bg-lienzo`

export const panel = 'rounded-panel border border-linea bg-white shadow-panel'
export const tituloPanel = 'font-semibold text-tinta'
/** Códigos que se comparan letra a letra: SKU, usuario. */
export const codigo = 'font-mono text-[0.8125rem] text-tinta-tenue'
