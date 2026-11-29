/*
 * Repair status rules (pure, no state). The backend enforces the same rules in
 * PUT /api/repairs/{id}; keep both in sync.
 */
import type { RepairLog } from "@/api/types";

export const REPAIR_STATUSES = [
  "Offen",
  "In Bearbeitung",
  "Repariert",
  "Nicht Repariert",
] as const;

export const REPAIR_STATUS_DETAIL_OPTIONS: Record<RepairStatus, string[]> = {
  Offen: [],
  "In Bearbeitung": [],
  Repariert: [],
  "Nicht Repariert": ["Nicht moeglich", "Abbruch", "Wartezeit zu lang"],
};

export const OPEN_REPAIR_STATUSES: RepairStatus[] = ["Offen", "In Bearbeitung"];
export const CLOSED_REPAIR_STATUSES: RepairStatus[] = [
  "Repariert",
  "Nicht Repariert",
];

export type RepairStatus = (typeof REPAIR_STATUSES)[number];

export function normalizeRepairStatus(status?: string): RepairStatus {
  if ((REPAIR_STATUSES as readonly string[]).includes(status || "")) {
    return status as RepairStatus;
  }
  return "Offen";
}

/** Theme color of a status (see docs/STYLEGUIDE.md: status colors are their own tokens). */
export function getRepairStatusColor(status?: string): string {
  switch (normalizeRepairStatus(status)) {
    case "Offen":
      return "status-open";
    case "In Bearbeitung":
      return "status-in-progress";
    case "Repariert":
      return "status-repaired";
    case "Nicht Repariert":
      return "status-not-repaired";
    default:
      return "status-open";
  }
}

export function getRepairStatusIcon(status?: string): string {
  switch (normalizeRepairStatus(status)) {
    case "Offen":
      return "mdi-clock-outline";
    case "In Bearbeitung":
      return "mdi-progress-wrench";
    case "Repariert":
      return "mdi-check-circle";
    case "Nicht Repariert":
      return "mdi-close-circle";
    default:
      return "mdi-help-circle";
  }
}

export function getRepairStatusDetailOptions(status?: string): string[] {
  return REPAIR_STATUS_DETAIL_OPTIONS[normalizeRepairStatus(status)] || [];
}

export function isOpenRepairStatus(status?: string): boolean {
  return OPEN_REPAIR_STATUSES.includes(normalizeRepairStatus(status));
}

export function isClosedRepairStatus(status?: string): boolean {
  return CLOSED_REPAIR_STATUSES.includes(normalizeRepairStatus(status));
}

export function isRepairReadyForPickup(repair: {
  status?: string;
  handed_over_at?: string | null;
}): boolean {
  return isClosedRepairStatus(repair.status) && !repair.handed_over_at;
}

export function isRepairHandedOver(repair: {
  status?: string;
  handed_over_at?: string | null;
}): boolean {
  return isClosedRepairStatus(repair.status) && Boolean(repair.handed_over_at);
}

export function requiresCompletionDetailsForTransition(
  fromStatus: RepairStatus,
  toStatus: RepairStatus,
): boolean {
  return fromStatus === "In Bearbeitung" && toStatus === "Repariert";
}

export function requiresFailureDetailsForTransition(
  fromStatus: RepairStatus,
  toStatus: RepairStatus,
): boolean {
  return fromStatus === "In Bearbeitung" && toStatus === "Nicht Repariert";
}

export function calculateRepairDurationFromLogs(logs: RepairLog[]): number {
  return logs.reduce((total, log) => total + (log.reparatur_dauer || 0), 0);
}

/** Allowed status changes; mirrors STATUS_TRANSITIONS in app/api/repairs.py. */
const STATUS_TRANSITIONS: Record<RepairStatus, RepairStatus[]> = {
  Offen: ["In Bearbeitung"],
  "In Bearbeitung": ["Offen", "Repariert", "Nicht Repariert"],
  Repariert: ["Offen", "In Bearbeitung"],
  "Nicht Repariert": ["Offen", "In Bearbeitung"],
};

export function canTransitionStatus(
  fromStatus: RepairStatus,
  toStatus: RepairStatus,
): boolean {
  if (fromStatus === toStatus) {
    return true;
  }
  return STATUS_TRANSITIONS[fromStatus].includes(toStatus);
}

export function isForwardRepairStatusTransition(
  fromStatus: RepairStatus,
  toStatus: RepairStatus,
): boolean {
  return (
    (fromStatus === "Offen" && toStatus === "In Bearbeitung") ||
    (fromStatus === "In Bearbeitung" &&
      (toStatus === "Repariert" || toStatus === "Nicht Repariert"))
  );
}

export function requiresReparateurForTransition(
  fromStatus: RepairStatus,
  toStatus: RepairStatus,
): boolean {
  return fromStatus === "Offen" && toStatus === "In Bearbeitung";
}
