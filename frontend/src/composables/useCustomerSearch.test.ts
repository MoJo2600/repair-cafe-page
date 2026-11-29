import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, type EffectScope } from 'vue'

vi.mock('@/api/client', () => ({
  api: {
    listCustomers: vi.fn(),
    searchCustomers: vi.fn(),
  },
}))

import { api } from '@/api/client'
import { useCustomerSearch } from './useCustomerSearch'

const ANNA = { id: 1, vorname: 'Anna', nachname: 'Muster', telefon: '0123', email: null }
let scope: EffectScope

function start() {
  scope = effectScope()
  return scope.run(() => useCustomerSearch())!
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.mocked(api.searchCustomers)
    .mockReset()
    .mockResolvedValue({ data: [ANNA] } as never)
  vi.mocked(api.listCustomers)
    .mockReset()
    .mockResolvedValue({ data: [ANNA] } as never)
})

afterEach(() => {
  scope.stop()
  vi.useRealTimers()
})

describe('useCustomerSearch', () => {
  it('searches once, 300 ms after the last keystroke', async () => {
    const search = start()

    search.onSearchInput('An')
    search.onSearchInput('Ann')
    await vi.advanceTimersByTimeAsync(299)
    expect(api.searchCustomers).not.toHaveBeenCalled()

    await vi.advanceTimersByTimeAsync(1)
    expect(api.searchCustomers).toHaveBeenCalledTimes(1)
    expect(api.searchCustomers).toHaveBeenCalledWith({ q: 'Ann' })
    expect(search.results.value).toEqual([ANNA])
  })

  it('does not search for a single character', async () => {
    const search = start()

    search.onSearchInput('A')
    await vi.advanceTimersByTimeAsync(1000)

    expect(api.searchCustomers).not.toHaveBeenCalled()
    expect(search.results.value).toEqual([])
  })

  it('ignores a result that arrives after the input changed', async () => {
    let resolve!: (value: { data: (typeof ANNA)[] }) => void
    vi.mocked(api.searchCustomers).mockReturnValueOnce(new Promise((r) => (resolve = r)) as never)
    const search = start()

    search.onSearchInput('Ann')
    await vi.advanceTimersByTimeAsync(300)
    search.onSearchInput('Z')
    resolve({ data: [ANNA] })
    await vi.advanceTimersByTimeAsync(0)

    expect(search.results.value).toEqual([])
  })

  it('reset cancels a pending search', async () => {
    const search = start()

    search.onSearchInput('Ann')
    search.reset()
    await vi.advanceTimersByTimeAsync(1000)

    expect(api.searchCustomers).not.toHaveBeenCalled()
    expect(search.query.value).toBe('')
  })

  it('shows name, phone and e-mail in the list', () => {
    const search = start()
    expect(search.itemProps(ANNA as never)).toMatchObject({
      title: 'Anna Muster',
      subtitle: '0123',
    })
  })
})
