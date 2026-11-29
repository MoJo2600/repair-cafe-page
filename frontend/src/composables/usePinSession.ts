import { computed, onScopeDispose, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'
import { useRepairStore } from '@/stores/repairStore'
import { useUserStore } from '@/stores/userStore'
import { useConfigStore } from '@/stores/configStore'
import { redirectTarget } from '@/utils/redirect'

/** Minimum gap between activity heartbeats sent to the server. */
const ACTIVITY_REQUEST_INTERVAL_MS = 5_000
/** Minimum gap between activity messages to other tabs. */
const ACTIVITY_BROADCAST_INTERVAL_MS = 1_000

const ACTIVITY_EVENTS = ['pointerdown', 'pointermove', 'keydown', 'touchstart', 'scroll'] as const

/** Remember the explicit auto-lock choice for this device. */
const AUTO_LOCK_PREF_KEY = 'repaircafe.autoLock'

function deviceAutoLockPreference(): boolean | null {
  try {
    const preference = localStorage.getItem(AUTO_LOCK_PREF_KEY)
    if (preference === 'on') return true
    if (preference === 'off') return false
    return null
  } catch {
    return null
  }
}

function rememberAutoLockForDevice(enabled: boolean) {
  try {
    localStorage.setItem(AUTO_LOCK_PREF_KEY, enabled ? 'on' : 'off')
  } catch {
    // Storage unavailable (private mode): the switch then lasts for this login only
  }
}

/**
 * PIN session lifecycle for the shared workshop PC: idle auto-lock, activity
 * heartbeats, cross-tab sync and clearing user data on lock or user change.
 * Use once, in the root component.
 */
export function usePinSession() {
  const router = useRouter()
  const route = useRoute()
  const authStore = useAuthStore()
  const repairStore = useRepairStore()
  const userStore = useUserStore()
  const configStore = useConfigStore()

  const canUseApp = computed(() => authStore.isAuthenticated && !authStore.isLocked)
  /** The PC locks itself when idle: only in the workshop network and unless switched off. */
  const autoLockActive = computed(
    () => canUseApp.value && authStore.pinUnlockAvailable && authStore.autoLockEnabled
  )
  /** Seconds until the auto-lock, for the countdown; null while there is none. */
  const secondsUntilLock = shallowRef<number | null>(null)

  let idleTimer: number | null = null
  let countdownTimer: number | null = null
  let lockAt = 0
  let lastActivityRequest = 0
  let lastActivityBroadcast = 0
  const channel =
    typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('repaircafe-pin-session') : null

  function clearIdleTimer() {
    if (idleTimer !== null) {
      window.clearTimeout(idleTimer)
      idleTimer = null
    }
    if (countdownTimer !== null) {
      window.clearInterval(countdownTimer)
      countdownTimer = null
    }
    secondsUntilLock.value = null
  }

  function updateCountdown() {
    secondsUntilLock.value = Math.max(0, Math.ceil((lockAt - Date.now()) / 1000))
  }

  function scheduleIdleLock() {
    clearIdleTimer()
    // No idle lock outside the workshop (the PIN pad only works there) or when switched off
    if (!autoLockActive.value) return
    const timeoutMs = authStore.idleTimeoutSeconds * 1000
    lockAt = Date.now() + timeoutMs
    idleTimer = window.setTimeout(() => void lockNow(), timeoutMs)
    updateCountdown()
    countdownTimer = window.setInterval(updateCountdown, 1000)
  }

  /** Switch the auto-lock for this device; remembered for later logins. */
  async function setAutoLockForDevice(enabled: boolean): Promise<boolean> {
    const ok = await authStore.setAutoLock(enabled)
    if (ok) {
      rememberAutoLockForDevice(enabled)
      // Other tabs of this browser share the session; let them re-read it
      channel?.postMessage('session-changed')
    }
    return ok
  }

  // A fresh login starts with auto-lock off; restore an explicit device preference.
  watch(
    canUseApp,
    (active) => {
      const preference = deviceAutoLockPreference()
      if (
        active &&
        authStore.pinUnlockAvailable &&
        preference !== null &&
        authStore.autoLockEnabled !== preference
      ) {
        void authStore.setAutoLock(preference)
      }
    },
    { immediate: true }
  )

  watch(
    () => authStore.autoLockEnabled,
    () => scheduleIdleLock()
  )

  function handleUserActivity() {
    if (!canUseApp.value || document.visibilityState !== 'visible') return
    scheduleIdleLock()
    const now = Date.now()
    if (now - lastActivityBroadcast >= ACTIVITY_BROADCAST_INTERVAL_MS) {
      lastActivityBroadcast = now
      channel?.postMessage('activity')
    }
    if (now - lastActivityRequest < ACTIVITY_REQUEST_INTERVAL_MS) return
    lastActivityRequest = now
    // If the server reports the session as locked, recordActivity() sets
    // isLocked and the watcher below opens the lock screen
    void authStore.recordActivity()
  }

  /** The one place that sends the app to the lock screen after it locked. */
  async function openLockScreen() {
    if (authStore.pinSessionEligible && route.name !== 'PinLock') {
      await router.replace({ name: 'PinLock' })
    }
  }

  async function lockNow() {
    clearIdleTimer()
    if (!authStore.pinSessionEligible || authStore.isLocked || !authStore.pinUnlockAvailable) return
    // On success isLocked becomes true; the watcher below clears data, tells the
    // other tabs and opens the lock screen
    const locked = await authStore.lockSession()
    if (!locked) scheduleIdleLock()
  }

  async function revalidate() {
    if (document.visibilityState !== 'visible') return
    const eligible = await authStore.fetchMe()
    if (!eligible) {
      await router.replace({ name: 'Login' })
    } else if (authStore.isLocked) {
      // Also when isLocked did not change, so the watcher below does not fire
      await openLockScreen()
    } else {
      handleUserActivity()
      if (route.name === 'PinLock') {
        await router.replace(redirectTarget(route.query))
      }
    }
  }

  watch(
    () => authStore.isLocked,
    (locked) => {
      if (locked) {
        repairStore.clear()
        userStore.clear()
        configStore.clear()
        channel?.postMessage('session-changed')
        void openLockScreen()
      } else if (canUseApp.value) {
        scheduleIdleLock()
      }
    }
  )

  watch(canUseApp, (active) => {
    if (active) {
      scheduleIdleLock()
    } else {
      clearIdleTimer()
    }
  })

  watch(
    () => authStore.currentUser?.id,
    (nextId, previousId) => {
      if (nextId === previousId) return
      repairStore.clear()
      userStore.clear()
      configStore.clear()
      if (nextId && previousId) {
        void router.replace({ name: 'Home' })
      }
      if (nextId || previousId) {
        channel?.postMessage('session-changed')
      }
    }
  )

  channel?.addEventListener('message', (event: MessageEvent<string>) => {
    if (event.data === 'activity') {
      scheduleIdleLock()
      return
    }
    void revalidate()
  })

  for (const type of ACTIVITY_EVENTS) {
    document.addEventListener(type, handleUserActivity, { passive: true })
  }
  document.addEventListener('visibilitychange', revalidate)
  scheduleIdleLock()

  onScopeDispose(() => {
    clearIdleTimer()
    for (const type of ACTIVITY_EVENTS) {
      document.removeEventListener(type, handleUserActivity)
    }
    document.removeEventListener('visibilitychange', revalidate)
    channel?.close()
  })

  return { canUseApp, lockNow, autoLockActive, secondsUntilLock, setAutoLockForDevice }
}
