import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { Modal } from './Modal'

describe('Modal', () => {
  it('enfoca al abrir, encierra el Tab y devuelve el foco al cerrar', () => {
    render(<button type="button">Fuera</button>)
    const fuera = screen.getByRole('button', { name: 'Fuera' })
    fuera.focus()
    const { unmount } = render(
      <Modal titulo="Prueba" onCerrar={() => undefined}>
        <button type="button">Uno</button>
        <button type="button">Dos</button>
      </Modal>,
    )
    const [uno, dos] = [screen.getByRole('button', { name: 'Uno' }), screen.getByRole('button', { name: 'Dos' })]
    expect(screen.getByRole('dialog', { name: 'Prueba' })).toBeInTheDocument()
    expect(uno).toHaveFocus()
    fireEvent.keyDown(uno, { key: 'Tab', shiftKey: true })
    expect(dos).toHaveFocus()
    fireEvent.keyDown(dos, { key: 'Tab' })
    expect(uno).toHaveFocus()
    unmount()
    expect(fuera).toHaveFocus()
  })

  it('Escape cierra, salvo que no se pueda cerrar (guardando)', () => {
    const cerrar = vi.fn()
    const { rerender } = render(<Modal titulo="Prueba" onCerrar={cerrar}><button type="button">Uno</button></Modal>)
    fireEvent.keyDown(screen.getByRole('button'), { key: 'Escape' })
    expect(cerrar).toHaveBeenCalledTimes(1)
    rerender(<Modal titulo="Prueba"><button type="button">Uno</button></Modal>)
    fireEvent.keyDown(screen.getByRole('button'), { key: 'Escape' })
    expect(cerrar).toHaveBeenCalledTimes(1)
  })

  it('con autoFocus en el contenido, el foco también vuelve a quien abrió', () => {
    render(<button type="button">Fuera</button>)
    const fuera = screen.getByRole('button', { name: 'Fuera' })
    fuera.focus()
    const { unmount } = render(<Modal titulo="Prueba"><button type="button">Uno</button><input aria-label="Motivo" autoFocus /></Modal>)
    expect(screen.getByLabelText('Motivo')).toHaveFocus()
    unmount()
    expect(fuera).toHaveFocus()
  })

  it('si el control enfocado desaparece, Escape y Tab siguen funcionando', () => {
    const cerrar = vi.fn()
    const { rerender } = render(<Modal titulo="Prueba" onCerrar={cerrar}><button key="a" type="button">Guardar</button></Modal>)
    rerender(<Modal titulo="Prueba" onCerrar={cerrar}><button key="b" type="button">Listo</button></Modal>)
    expect(document.body).toHaveFocus()
    fireEvent.keyDown(document.body, { key: 'Tab' })
    expect(screen.getByRole('button', { name: 'Listo' })).toHaveFocus()
    screen.getByRole('button').blur()
    fireEvent.keyDown(document.body, { key: 'Escape' })
    expect(cerrar).toHaveBeenCalledTimes(1)
  })
})
