import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, reactive, type EffectScope } from 'vue'
import { createPinia, setActivePinia } from 'pinia'

const router = { replace: vi.fn(async (_target: unknown) => undefined) }
const route = reactive<{ name: string; query: Record<string, string> }>({ name: 'Home', query: {} })

vi.mock('vue-router', () => ({
  useRouter: () => router,
  useRoute: () => route,
}))

vi.mock('@/api/client', () => ({
  api: {
    lockPinSession: vi.fn(async () => ({ reply: 'done' })),
    recordPinSessionActivity: vi.fn(async () => ({ reply: 'done' })),
    setPinAutoLock: vi.fn(async () => ({ reply: 'done' })),
    pinSessionStatus: vi.fn(),
  },
}))

/** In-memory stand-in for the BroadcastChannel shared by the tabs of a browser. */
class FakeChannel {
  static instances: FakeChannel[] = []
  sent: string[] = []
  private listeners: Array<(event: MessageEvent<string>) => void> = []
  constructor() {
    FakeChannel.instances.push(this)
  }
  postMessage(message: string) {
    this.sent.push(message)
  }
  addEventListener(_type: string, listener: (event: MessageEvent<string>) => void) {
    this.listeners.push(listener)
  }
  receive(data: string) {
    for (const listener of this.listeners) listener({ data } as MessageEvent<string>)
  }
  close() {}
}

import { api } from '@/api/client'
import { useAuthStore } from '@/stores/authStore'
import { useRepairStore } from '@/stores/repairStore'
import { useUserStore } from '@/stores/userStore'
import { usePinSession } from './usePinSession'

const IDLE_SECONDS = 60
let scope: EffectScope

function loggedIn(overrides: Partial<{ autoLock: boolean; inWorkshop: boolean }> = {}) {
  const auth = useAuthStore()
  auth.currentUser = { id: 1, username: 'hans', is_admin: false } as typeof auth.currentUser
  auth.pinSessionEligible = true
  auth.isLocked = false
  auth.pinUnlockAvailable = overrides.inWorkshop ?? true
  auth.autoLockEnabled = overrides.autoLock ?? true
  auth.idleTimeoutSeconds = IDLE_SECONDS
  return auth
}

function start() {
  scope = effectScope()
  return scope.run(() => usePinSession())!
}

function activity() {
  document.dispatchEvent(new Event('pointerdown'))
}

function wentToLockScreen() {
  return router.replace.mock.calls.some(
    ([target]) => (target as { name?: string }).name === 'PinLock'
  )
}

beforeEach(() => {
  vi.useFakeTimers()
  setActivePinia(createPinia())
  FakeChannel.instances = []
  vi.stubGlobal('BroadcastChannel', FakeChannel)
  route.name = 'Home'
  route.query = {}
  router.replace.mockClear()
  vi.mocked(api.lockPinSession).mockClear()
  vi.mocked(api.recordPinSessionActivity).mockClear()
  vi.mocked(api.setPinAutoLock).mockClear()
  localStorage.clear()
})

afterEach(() => {
  scope?.stop()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('idle auto-lock', () => {
  it('locks after the idle timeout and opens the lock screen', async () => {
    const auth = loggedIn()
    start()

    await vi.advanceTimersByTimeAsync((IDLE_SECONDS - 1) * 1000)
    expect(api.lockPinSession).not.toHaveBeenCalled()

    await vi.advanceTimersByTimeAsync(1000)
    expect(api.lockPinSession).toHaveBeenCalledTimes(1)
    expect(auth.isLocked).toBe(true)
    expect(wentToLockScreen()).toBe(true)
  })

  it('restarts the timeout on user activity', async () => {
    loggedIn()
    start()

    await vi.advanceTimersByTimeAsync(50_000)
    activity()
    await vi.advanceTimersByTimeAsync(50_000)
    expect(api.lockPinSession).not.toHaveBeenCalled()

    await vi.advanceTimersByTimeAsync(10_000)
    expect(api.lockPinSession).toHaveBeenCalledTimes(1)
  })

  it('counts down the seconds until the lock', async () => {
    loggedIn()
    const { secondsUntilLock } = start()

    expect(secondsUntilLock.value).toBe(IDLE_SECONDS)
    await vi.advanceTimersByTimeAsync(15_000)
    expect(secondsUntilLock.value).toBe(IDLE_SECONDS - 15)
  })

  it('does not lock when auto-lock is switched off', async () => {
    loggedIn({ autoLock: false })
    const { secondsUntilLock, autoLockActive } = start()

    expect(autoLockActive.value).toBe(false)
    expect(secondsUntilLock.value).toBeNull()
    await vi.advanceTimersByTimeAsync(5 * IDLE_SECONDS * 1000)
    expect(api.lockPinSession).not.toHaveBeenCalled()
  })

  it('does not lock outside the workshop network', async () => {
    loggedIn({ inWorkshop: false })
    start()

    await vi.advanceTimersByTimeAsync(5 * IDLE_SECONDS * 1000)
    expect(api.lockPinSession).not.toHaveBeenCalled()
  })

  it('stops the timer when auto-lock is switched off later', async () => {
    const auth = loggedIn()
    start()

    await vi.advanceTimersByTimeAsync(30_000)
    auth.autoLockEnabled = false
    await nextTick()
    await vi.advanceTimersByTimeAsync(5 * IDLE_SECONDS * 1000)
    expect(api.lockPinSession).not.toHaveBeenCalled()
  })

  it('activity in another tab restarts the timeout', async () => {
    loggedIn()
    start()
    const [channel] = FakeChannel.instances

    await vi.advanceTimersByTimeAsync(50_000)
    channel.receive('activity')
    await vi.advanceTimersByTimeAsync(50_000)
    expect(api.lockPinSession).not.toHaveBeenCalled()
  })
})

describe('activity heartbeat', () => {
  it('reports activity to the server at most every 5 seconds', async () => {
    loggedIn()
    start()

    activity()
    activity()
    await vi.advanceTimersByTimeAsync(4_000)
    activity()
    expect(api.recordPinSessionActivity).toHaveBeenCalledTimes(1)

    await vi.advanceTimersByTimeAsync(1_000)
    activity()
    expect(api.recordPinSessionActivity).toHaveBeenCalledTimes(2)
  })
})

describe('clearing user data', () => {
  it('clears repairs and users when the session is locked', async () => {
    const auth = loggedIn()
    start()
    const repairClear = vi.spyOn(useRepairStore(), 'clear')
    const userClear = vi.spyOn(useUserStore(), 'clear')

    auth.markLocked()
    await nextTick()

    expect(repairClear).toHaveBeenCalled()
    expect(userClear).toHaveBeenCalled()
    expect(wentToLockScreen()).toBe(true)
    expect(FakeChannel.instances[0].sent).toContain('session-changed')
  })

  it('clears data and returns home when another helper unlocks', async () => {
    const auth = loggedIn()
    start()
    const repairClear = vi.spyOn(useRepairStore(), 'clear')

    auth.currentUser = { id: 2, username: 'erika', is_admin: false } as typeof auth.currentUser
    await nextTick()

    expect(repairClear).toHaveBeenCalled()
    expect(router.replace).toHaveBeenCalledWith({ name: 'Home' })
  })
})

describe('device auto-lock preference', () => {
  it('restores a remembered choice after login', async () => {
    localStorage.setItem('repaircafe.autoLock', 'off')
    loggedIn({ autoLock: true })
    start()
    await nextTick()

    expect(api.setPinAutoLock).toHaveBeenCalledWith({ enabled: false })
  })

  it('remembers the choice made on this device', async () => {
    loggedIn({ autoLock: false })
    const { setAutoLockForDevice } = start()

    await setAutoLockForDevice(true)

    expect(localStorage.getItem('repaircafe.autoLock')).toBe('on')
    expect(FakeChannel.instances[0].sent).toContain('session-changed')
  })
})

describe('lock screen redirect', () => {
  it('opens the lock screen once when the server reports the session as locked', async () => {
    const auth = loggedIn()
    start()

    auth.markLocked()
    await nextTick()
    await vi.advanceTimersByTimeAsync(0)

    const lockRedirects = router.replace.mock.calls.filter(
      ([target]) => (target as { name?: string }).name === 'PinLock'
    )
    expect(lockRedirects).toHaveLength(1)
  })

  it('stays on the lock screen when already there', async () => {
    const auth = loggedIn()
    route.name = 'PinLock'
    start()

    auth.markLocked()
    await nextTick()

    expect(wentToLockScreen()).toBe(false)
  })

  it('an idle lock redirects once and notifies other tabs', async () => {
    loggedIn()
    start()

    await vi.advanceTimersByTimeAsync(IDLE_SECONDS * 1000)

    const lockRedirects = router.replace.mock.calls.filter(
      ([target]) => (target as { name?: string }).name === 'PinLock'
    )
    expect(lockRedirects).toHaveLength(1)
    expect(FakeChannel.instances[0].sent).toContain('session-changed')
  })
})
