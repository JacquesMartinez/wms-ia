import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useRetraso } from './useRetraso'

describe('useRetraso', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('solo entrega el último valor tras la pausa, un vacío pasa de inmediato y el setter lo adelanta', () => {
    const { result, rerender } = renderHook(({ v }) => useRetraso(v, 300), { initialProps: { v: '' } })
    rerender({ v: 'fi' })
    rerender({ v: 'filtro' })
    expect(result.current[0]).toBe('')
    act(() => void vi.advanceTimersByTime(299))
    expect(result.current[0]).toBe('')
    act(() => void vi.advanceTimersByTime(1))
    expect(result.current[0]).toBe('filtro')
    rerender({ v: '' })
    expect(result.current[0]).toBe('')
    rerender({ v: 'bujia' })
    act(() => result.current[1]('bujia'))
    expect(result.current[0]).toBe('bujia')
  })
})
