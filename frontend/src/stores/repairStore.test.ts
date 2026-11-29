import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/api/client', () => ({
  api: {
    listRepairs: vi.fn(async () => ({ data: [] })),
    updateRepair: vi.fn(async (_params: unknown, updates: object) => ({
      reply: 'done',
      data: { id: 7, ...updates },
    })),
  },
}))

import { api } from '@/api/client'
import { useRepairStore } from './repairStore'

beforeEach(() => {
  setActivePinia(createPinia())
  vi.mocked(api.updateRepair).mockClear()
  vi.mocked(api.listRepairs).mockClear()
})

describe('transitionRepairStatus', () => {
  it('starts work with the chosen repairer and refreshes the list', async () => {
    const store = useRepairStore()

    const saved = await store.transitionRepairStatus({
      repairId: 7,
      fromStatus: 'Offen',
      toStatus: 'In Bearbeitung',
      user_id: 3,
    })

    expect(api.updateRepair).toHaveBeenCalledWith(
      { id: 7 },
      { status: 'In Bearbeitung', status_detail: undefined, user_id: 3 }
    )
    expect(api.listRepairs).toHaveBeenCalled()
    // The caller gets the repair as the server stored it
    expect(saved).toMatchObject({ id: 7, status: 'In Bearbeitung' })
  })

  it('refuses to start work without a repairer', async () => {
    await expect(
      useRepairStore().transitionRepairStatus({
        repairId: 7,
        fromStatus: 'Offen',
        toStatus: 'In Bearbeitung',
      })
    ).rejects.toThrow('Reparateur')
    expect(api.updateRepair).not.toHaveBeenCalled()
  })

  it('refuses transitions the backend does not allow', async () => {
    await expect(
      useRepairStore().transitionRepairStatus({
        repairId: 7,
        fromStatus: 'Offen',
        toStatus: 'Repariert',
      })
    ).rejects.toThrow('not allowed')
    expect(api.updateRepair).not.toHaveBeenCalled()
  })
})

describe('completing a repair', () => {
  it('sends description and duration when repaired', async () => {
    await useRepairStore().completeSuccessfulRepair({
      repairId: 7,
      fromStatus: 'In Bearbeitung',
      user_id: 3,
      repairDescription: '  Sicherung getauscht  ',
      repairDuration: 30,
    })

    expect(api.updateRepair).toHaveBeenCalledWith(
      { id: 7 },
      {
        status: 'Repariert',
        status_detail: undefined,
        user_id: 3,
        reparatur_besch: 'Sicherung getauscht',
        reparatur_dauer: 30,
      }
    )
  })

  it('needs a description to close', async () => {
    const store = useRepairStore()
    await expect(
      store.completeSuccessfulRepair({
        repairId: 7,
        fromStatus: 'In Bearbeitung',
        repairDescription: '   ',
        repairDuration: 30,
      })
    ).rejects.toThrow('Reparaturbeschreibung')
    await expect(
      store.completeFailedRepair({
        repairId: 7,
        fromStatus: 'In Bearbeitung',
        statusDetail: 'Abbruch',
        repairDescription: '',
      })
    ).rejects.toThrow('Begründung')
    expect(api.updateRepair).not.toHaveBeenCalled()
  })

  it('rejects a negative duration', async () => {
    await expect(
      useRepairStore().completeSuccessfulRepair({
        repairId: 7,
        fromStatus: 'In Bearbeitung',
        repairDescription: 'ok',
        repairDuration: -1,
      })
    ).rejects.toThrow('Reparaturdauer')
  })

  it('sends the detail when not repaired', async () => {
    await useRepairStore().completeFailedRepair({
      repairId: 7,
      fromStatus: 'In Bearbeitung',
      statusDetail: 'Abbruch',
      user_id: 3,
      repairDescription: 'Kunde hat abgebrochen',
    })

    expect(api.updateRepair).toHaveBeenCalledWith(
      { id: 7 },
      expect.objectContaining({ status: 'Nicht Repariert', status_detail: 'Abbruch' })
    )
  })
})

describe('list', () => {
  it('ignores a response that arrives after clear()', async () => {
    type ListResponse = Awaited<ReturnType<typeof api.listRepairs>>
    let resolve!: (value: ListResponse) => void
    vi.mocked(api.listRepairs).mockReturnValueOnce(new Promise<ListResponse>((r) => (resolve = r)))
    const store = useRepairStore()

    const pending = store.fetchRepairs()
    store.clear()
    resolve({ reply: 'done', count: 1, data: [{ id: 1, status: 'Offen' }] } as ListResponse)
    await pending

    expect(store.repairs).toEqual([])
  })

  it('next repair is the open one with the lowest number', () => {
    const store = useRepairStore()
    store.repairs = [
      { id: 9, status: 'Offen' },
      { id: 4, status: 'In Bearbeitung' },
      { id: 5, status: 'Offen' },
    ] as typeof store.repairs

    expect(store.nextRepair?.id).toBe(5)
    expect(store.inProgressRepairs.map((r) => r.id)).toEqual([4])
  })
})

describe('auto refresh', () => {
  it('polls only the active repairs, and only while the tab is visible', async () => {
    vi.useFakeTimers()
    const store = useRepairStore()
    let visibility: DocumentVisibilityState = 'visible'
    vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => visibility)

    store.startAutoRefresh()
    await vi.advanceTimersByTimeAsync(10_000)
    expect(api.listRepairs).toHaveBeenCalledTimes(1)
    expect(api.listRepairs).toHaveBeenCalledWith({ active: true })

    visibility = 'hidden'
    await vi.advanceTimersByTimeAsync(30_000)
    expect(api.listRepairs).toHaveBeenCalledTimes(1)

    // Coming back catches up at once
    visibility = 'visible'
    document.dispatchEvent(new Event('visibilitychange'))
    expect(api.listRepairs).toHaveBeenCalledTimes(2)

    store.stopAutoRefresh()
    vi.useRealTimers()
  })
})
