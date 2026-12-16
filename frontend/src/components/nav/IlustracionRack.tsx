// Vista frontal de una estantería. Es solo dibujo: no representa ubicaciones reales.
const POSTES = [20, 200, 380, 560]
const VIGAS = [150, 290, 430, 570]
// [x, ancho, alto] de las cajas de cada viga, de arriba hacia abajo.
const CAJAS: [number, number, number][][] = [
  [[44, 56, 60], [108, 72, 42], [226, 92, 70], [404, 60, 48], [472, 70, 78]],
  [[40, 80, 74], [128, 54, 52], [222, 58, 58], [288, 72, 84], [470, 64, 54]],
  [[46, 130, 66], [224, 66, 46], [402, 86, 80], [496, 46, 50]],
  [[42, 64, 82], [114, 68, 60], [220, 140, 72], [404, 136, 88]],
]
/** La caja que se busca: la única clara. */
const ELEGIDA = { viga: 1, caja: 3 }

export function IlustracionRack({ className = '' }: { className?: string }) {
  return (
    <svg viewBox="0 0 580 640" aria-hidden="true" className={className} preserveAspectRatio="xMidYMax meet">
      {CAJAS.map((fila, v) =>
        fila.map(([x, w, h], c) => {
          const elegida = v === ELEGIDA.viga && c === ELEGIDA.caja
          return (
            <g key={x} className="animate-estibar" style={{ animationDelay: `${(CAJAS.length - v) * 90 + c * 45}ms` }}>
              <rect x={x} y={VIGAS[v] - h} width={w} height={h} rx="3" className={elegida ? 'fill-white' : (v + c) % 3 === 0 ? 'fill-marca-700' : 'fill-noche-alta'} />
              <rect x={x + w / 2 - 5} y={VIGAS[v] - h} width="10" height={h} className={elegida ? 'fill-marca-200' : 'fill-noche/35'} />
            </g>
          )
        }),
      )}
      {VIGAS.map((y) => <rect key={y} x="20" y={y} width="548" height="12" className="fill-viga" />)}
      {POSTES.map((x) => (
        <g key={x}>
          <rect x={x} y="40" width="12" height="600" className="fill-marca-500" />
          {Array.from({ length: 23 }, (_, i) => <rect key={i} x={x + 4} y={56 + i * 25} width="4" height="9" rx="2" className="fill-noche" />)}
        </g>
      ))}
    </svg>
  )
}
