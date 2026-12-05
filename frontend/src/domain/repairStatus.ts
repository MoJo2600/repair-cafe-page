/*
 * Repair status rules (pure, no state). The backend has the same rules in
 * app/domain/repair_status.py and enforces them in PUT /api/repairs/{id};
 * repairStatus.test.ts and app/tests/test_repair_status_rules.py check both
 * against the same table.
 */
import type { Repair, RepairLog } from '@/api/types'

/** The status values, generated from the API schema. */
export type RepairStatus = NonNullable<Repair['status']>

export const REPAIR_STATUSES = [
  'Offen',
  'In Bearbeitung',
  'Repariert',
  'Nicht Repariert',
] as const satisfies readonly RepairStatus[]

// Fails to compile when the API gains a status that is missing above.
type MissingStatus = Exclude<RepairStatus, (typeof REPAIR_STATUSES)[number]>
const _allStatusesListed: MissingStatus extends never ? true : never = true
void _allStatusesListed

/** Status detail for a repair the customer cancelled; needs their signature. */
export const CANCELLED_STATUS_DETAIL = 'Abbruch'

export const REPAIR_STATUS_DETAIL_OPTIONS: Record<RepairStatus, string[]> = {
  Offen: [],
  'In Bearbeitung': [],
  Repariert: [],
  'Nicht Repariert': ['Nicht moeglich', CANCELLED_STATUS_DETAIL, 'Wartezeit zu lang'],
}

export const OPEN_REPAIR_STATUSES: RepairStatus[] = ['Offen', 'In Bearbeitung']
export const CLOSED_REPAIR_STATUSES: RepairStatus[] = ['Repariert', 'Nicht Repariert']

export function normalizeRepairStatus(status?: string): RepairStatus {
  if ((REPAIR_STATUSES as readonly string[]).includes(status || '')) {
    return status as RepairStatus
  }
  return 'Offen'
}

/** Theme color of a status (see docs/STYLEGUIDE.md: status colors are their own tokens). */
export function getRepairStatusColor(status?: string): string {
  switch (normalizeRepairStatus(status)) {
    case 'Offen':
      return 'status-open'
    case 'In Bearbeitung':
      return 'status-in-progress'
    case 'Repariert':
      return 'status-repaired'
    case 'Nicht Repariert':
      return 'status-not-repaired'
    default:
      return 'status-open'
  }
}

export function getRepairStatusIcon(status?: string): string {
  switch (normalizeRepairStatus(status)) {
    case 'Offen':
      return 'mdi-clock-outline'
    case 'In Bearbeitung':
      return 'mdi-progress-wrench'
    case 'Repariert':
      return 'mdi-check-circle'
    case 'Nicht Repariert':
      return 'mdi-close-circle'
    default:
      return 'mdi-help-circle'
  }
}

export function getRepairStatusDetailOptions(status?: string): string[] {
  return REPAIR_STATUS_DETAIL_OPTIONS[normalizeRepairStatus(status)] || []
}

export function isOpenRepairStatus(status?: string): boolean {
  return OPEN_REPAIR_STATUSES.includes(normalizeRepairStatus(status))
}

export function isClosedRepairStatus(status?: string): boolean {
  return CLOSED_REPAIR_STATUSES.includes(normalizeRepairStatus(status))
}

export function isRepairReadyForPickup(repair: {
  status?: string
  handed_over_at?: string | null
  disposed_at?: string | null
}): boolean {
  return isClosedRepairStatus(repair.status) && !repair.handed_over_at && !repair.disposed_at
}

export function isRepairDisposed(repair: {
  status?: string
  disposed_at?: string | null
}): boolean {
  return isClosedRepairStatus(repair.status) && Boolean(repair.disposed_at)
}

export function isRepairHandedOver(repair: {
  status?: string
  handed_over_at?: string | null
}): boolean {
  return isClosedRepairStatus(repair.status) && Boolean(repair.handed_over_at)
}

export function requiresCompletionDetailsForTransition(
  fromStatus: RepairStatus,
  toStatus: RepairStatus
): boolean {
  return fromStatus === 'In Bearbeitung' && toStatus === 'Repariert'
}

export function requiresFailureDetailsForTransition(
  fromStatus: RepairStatus,
  toStatus: RepairStatus
): boolean {
  return fromStatus === 'In Bearbeitung' && toStatus === 'Nicht Repariert'
}

export function calculateRepairDurationFromLogs(logs: RepairLog[]): number {
  return logs.reduce((total, log) => total + (log.reparatur_dauer || 0), 0)
}

/** Allowed status changes; mirrors STATUS_TRANSITIONS in app/api/repairs.py. */
const STATUS_TRANSITIONS: Record<RepairStatus, RepairStatus[]> = {
  Offen: ['In Bearbeitung'],
  'In Bearbeitung': ['Offen', 'Repariert', 'Nicht Repariert'],
  Repariert: ['Offen', 'In Bearbeitung'],
  'Nicht Repariert': ['Offen', 'In Bearbeitung'],
}

export function canTransitionStatus(fromStatus: RepairStatus, toStatus: RepairStatus): boolean {
  if (fromStatus === toStatus) {
    return true
  }
  return STATUS_TRANSITIONS[fromStatus].includes(toStatus)
}

export function isForwardRepairStatusTransition(
  fromStatus: RepairStatus,
  toStatus: RepairStatus
): boolean {
  return (
    (fromStatus === 'Offen' && toStatus === 'In Bearbeitung') ||
    (fromStatus === 'In Bearbeitung' &&
      (toStatus === 'Repariert' || toStatus === 'Nicht Repariert'))
  )
}

export function requiresReparateurForTransition(
  fromStatus: RepairStatus,
  toStatus: RepairStatus
): boolean {
  return fromStatus === 'Offen' && toStatus === 'In Bearbeitung'
}

/** The usual next step offered first: start work, then finish it. */
export function preferredNextStatus(current?: string): RepairStatus | null {
  switch (normalizeRepairStatus(current)) {
    case 'Offen':
      return 'In Bearbeitung'
    case 'In Bearbeitung':
      return 'Repariert'
    default:
      return null
  }
}

/** A VDE test is due before closing as Repariert and when the customer cancels. */
export function requiresVdeTestFor(status?: string, statusDetail?: string): boolean {
  return normalizeRepairStatus(status) === 'Repariert' || statusDetail === CANCELLED_STATUS_DETAIL
}

/** Cancelling a repair needs the customer's signature on the cancellation form. */
export function requiresCancellationSignature(statusDetail?: string): boolean {
  return statusDetail === CANCELLED_STATUS_DETAIL
}
