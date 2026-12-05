import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/api/client', () => ({
  api: {
    getAppConfig: vi.fn(),
    getFeatures: vi.fn(),
    getDropdownConfig: vi.fn(),
  },
}))

import { api } from '@/api/client'
import { useConfigStore } from './configStore'

const FEATURES = { label_printer: true, repair_handover: false }

beforeEach(() => {
  setActivePinia(createPinia())
  vi.mocked(api.getAppConfig).mockReset().mockResolvedValue({
    org_name: 'Repair Café Mitte',
    org_website: '',
    repair_handover_enabled: false,
    public_url: '',
  })
  vi.mocked(api.getFeatures).mockReset().mockResolvedValue(FEATURES)
  vi.mocked(api.getDropdownConfig)
    .mockReset()
    .mockResolvedValue({ repair_type: [{ id: 1, name: 'Elektro' }] })
})

describe('configStore', () => {
  it('loads and exposes the organization name', async () => {
    const store = useConfigStore()

    await Promise.all([store.loadAppConfig(), store.loadAppConfig()])

    expect(api.getAppConfig).toHaveBeenCalledTimes(1)
    expect(store.organizationName).toBe('Repair Café Mitte')
  })

  it('loads features once and shares the request', async () => {
    const store = useConfigStore()

    await Promise.all([store.loadFeatures(), store.loadFeatures()])
    await store.loadFeatures()

    expect(api.getFeatures).toHaveBeenCalledTimes(1)
    expect(store.labelPrinterEnabled).toBe(true)
    expect(store.repairHandoverEnabled).toBe(false)
  })

  it('does not cache a failed request', async () => {
    vi.mocked(api.getFeatures).mockRejectedValueOnce(new Error('offline'))
    const store = useConfigStore()

    await expect(store.loadFeatures()).rejects.toThrow('offline')
    await store.loadFeatures()

    expect(api.getFeatures).toHaveBeenCalledTimes(2)
    expect(store.labelPrinterEnabled).toBe(true)
  })

  it('loads again after clear()', async () => {
    const store = useConfigStore()
    await store.loadDropdowns()

    store.clear()
    expect(store.repairTypes).toEqual([])
    await store.loadDropdowns()

    expect(api.getDropdownConfig).toHaveBeenCalledTimes(2)
    expect(store.repairTypes).toEqual([{ id: 1, name: 'Elektro' }])
  })

  it('drops a response that arrives after clear()', async () => {
    let resolve!: (value: typeof FEATURES) => void
    vi.mocked(api.getFeatures).mockReturnValueOnce(new Promise((r) => (resolve = r)))
    const store = useConfigStore()

    const pending = store.loadFeatures()
    store.clear()
    resolve(FEATURES)
    await pending

    expect(store.features).toBeNull()
  })
})
