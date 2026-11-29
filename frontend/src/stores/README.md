# Pinia stores

Setup-style stores (`defineStore('id', () => { … })`). Types come from the generated
API client (`@/api/types`, see [`../api/API_TYPES.md`](../api/API_TYPES.md)); all
requests go through `api` from `@/api/client`.

| Store            | File             | Holds                                                                                                                                                                                                                     |
| ---------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `useAuthStore`   | `authStore.ts`   | current user, admin flag, PIN session (locked, auto-lock, idle timeout), login / logout / lock / unlock                                                                                                                   |
| `useRepairStore` | `repairStore.ts` | the repair list, auto-refresh, status actions                                                                                                                                                                             |
| `useUserStore`   | `userStore.ts`   | users for assignee selects (`userOptions`), loaded once                                                                                                                                                                   |
| `useConfigStore` | `configStore.ts` | feature flags (`labelPrinterEnabled`, `repairHandoverEnabled`) and dropdown values (`repairTypes`), loaded once via `loadFeatures()` / `loadDropdowns()`; cleared on lock / user change and after an admin saves settings |

Pure status rules (allowed transitions, detail values, colors) are not in a store but
in `@/domain/repairStatus.ts`. Per-repair detail data (logs, VDE tests, attachments) is
loaded by the `useRepairDetail(qrToken)` composable, not stored globally.

## authStore

- `currentUser`, `isAuthenticated`, `isAdmin`
- `isLocked`, `pinSessionEligible`, `pinUnlockAvailable` (false outside the workshop
  network), `autoLockEnabled`, `idleTimeoutSeconds`
- `fetchMe()`, `login()`, `logout()`, `lockSession()`, `unlock(pin)`,
  `recordActivity()`, `setAutoLock(enabled)`
- `markLocked()` / `markSessionEnded()` — called by the API client on 423 / 401
- `canDeleteOwnedBy(ownerId)` — the single ownership rule: admins, or the owner

Idle lock, heartbeats and cross-tab sync are driven by `usePinSession()` in `App.vue`.

## repairStore

The active repairs from `GET /api/list?active=true` (Offen, In Bearbeitung and, with
handover tracking, those waiting for pickup); every item carries its latest log entry
(`latest_log`). The full list (RepairsList page) is loaded by the page itself.

```ts
import { useRepairStore } from '@/stores/repairStore'

const repairStore = useRepairStore()

onMounted(async () => {
  await repairStore.fetchRepairs()
  repairStore.startAutoRefresh() // background refresh every 10 s
})
onUnmounted(() => repairStore.stopAutoRefresh())

await repairStore.transitionRepairStatus({
  repairId: repair.id,
  fromStatus: 'Offen',
  toStatus: 'In Bearbeitung',
  user_id: userId,
})
```

**State:** `repairs`, `loading` (only for fetches with `showLoading`), `error`.

**Computed:** `openRepairs` (sorted by ID), `inProgressRepairs`, `nextRepair` (open
repair with the lowest ID).

**Actions:**

| Action                                     | Does                                                                                                  |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| `fetchRepairs(showLoading = true)`         | load the list; responses of older fetches are ignored                                                 |
| `startAutoRefresh()` / `stopAutoRefresh()` | start / stop the 10 s background refresh (skipped while the tab is hidden, caught up when it returns) |
| `clear()`                                  | reset everything (logout, user change)                                                                |
| `transitionRepairStatus(input)`            | status change with client-side checks (allowed transition, assignee required)                         |
| `completeSuccessfulRepair(input)`          | → Repariert with description and duration                                                             |
| `completeFailedRepair(input)`              | → Nicht Repariert with detail and reason                                                              |

The status actions return the repair as the server stored it; use that instead of
patching the local copy. The backend checks the same rules again, applies the side
effects (back to Offen clears the assignee, reopening clears `closed_at` and the
handover) and writes the status / assignee log entries
itself.
