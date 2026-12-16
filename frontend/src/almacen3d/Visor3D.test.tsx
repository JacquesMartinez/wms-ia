import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { LAYOUT_PRUEBA } from './fixtures'
import Visor3D from './Visor3D'

// jsdom no tiene WebGL: el Canvas se reemplaza por un marcador y la escena no se monta.
vi.mock('@react-three/fiber', async (importar) => ({
  ...(await importar<typeof import('@react-three/fiber')>()),
  Canvas: () => <div data-testid="canvas" />,
}))

describe('Visor3D', () => {
  it('monta el contenedor con el canvas y el botón para restablecer la vista', () => {
    render(<Visor3D layout={LAYOUT_PRUEBA} />)
    expect(screen.getByTestId('canvas')).toBeInTheDocument()
    expect(screen.getByRole('application', { name: /Almacén en 3D/ })).toHaveAttribute('tabindex', '0')
    expect(screen.getByRole('button', { name: 'Restablecer vista' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ver todo el almacén' })).not.toBeInTheDocument()
  })

  it('con niveles resaltados ofrece "Ver todo el almacén" y "Restablecer vista" vuelve al encuadre', () => {
    render(<Visor3D layout={LAYOUT_PRUEBA} resaltados={[6, 20]} />)
    const verTodo = screen.getByRole('button', { name: 'Ver todo el almacén' })
    fireEvent.click(verTodo)
    expect(screen.queryByRole('button', { name: 'Ver todo el almacén' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Restablecer vista' }))
    expect(screen.getByRole('button', { name: 'Ver todo el almacén' })).toBeInTheDocument()
  })

  it('si los niveles resaltados no existen en el layout no ofrece encuadrarlos', () => {
    render(<Visor3D layout={LAYOUT_PRUEBA} resaltados={[999]} />)
    expect(screen.queryByRole('button', { name: 'Ver todo el almacén' })).not.toBeInTheDocument()
  })

  it('con sugerencias de la IA ofrece "Ver todo el almacén" y acepta la ruta sin romper', () => {
    render(
      <Visor3D
        layout={LAYOUT_PRUEBA}
        sugeridos={[{ nivelId: 6, orden: 1 }, { nivelId: 20, orden: 2 }]}
        enfocado={20}
        ruta={[[0, 12], [5, 12], [5, 10]]}
      />,
    )
    expect(screen.getByTestId('canvas')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ver todo el almacén' })).toBeInTheDocument()
  })

  it('sugerencias que no existen en el layout no ofrecen encuadrarlas', () => {
    render(<Visor3D layout={LAYOUT_PRUEBA} sugeridos={[{ nivelId: 999, orden: 1 }]} />)
    expect(screen.queryByRole('button', { name: 'Ver todo el almacén' })).not.toBeInTheDocument()
  })
})
