import { api } from "@/api/client";
import { defineStore } from "pinia";
import { ref, computed } from "vue";
import type { Repair, RepairListItem, RepairUpdate } from "@/api/types";
import {
  canTransitionStatus,
  requiresReparateurForTransition,
  type RepairStatus,
} from "@/domain/repairStatus";

type RepairStatusTransitionInput = {
  repairId: number;
  fromStatus: RepairStatus;
  toStatus: RepairStatus;
  statusDetail?: string;
  user_id?: number;
};

type CompleteSuccessfulRepairInput = {
  repairId: number;
  fromStatus: RepairStatus;
  statusDetail?: string;
  user_id?: number;
  repairDescription: string;
  repairDuration: number;
};

type CompleteFailedRepairInput = {
  repairId: number;
  fromStatus: RepairStatus;
  statusDetail?: string;
  user_id?: number;
  repairDescription: string;
  repairDuration?: number;
};

const AUTO_REFRESH_INTERVAL_MS = 10_000;

export const useRepairStore = defineStore("repair", () => {
  // State
  // List items carry each repair's latest log (GET /api/list)
  const repairs = ref<RepairListItem[]>([]);
  const loading = ref(false);
  const error = ref<string | null>(null);
  let autoRefreshInterval: number | null = null;
  let fetchRevision = 0;

  // Computed properties
  const openRepairs = computed(() => {
    return repairs.value
      .filter((repair) => repair.status === "Offen")
      .sort((a, b) => a.id - b.id);
  });

  const inProgressRepairs = computed(() => {
    return repairs.value.filter((repair) => repair.status === "In Bearbeitung");
  });

  const nextRepair = computed(() => {
    // Return the first open repair (already sorted by ID)
    return openRepairs.value.length > 0 ? openRepairs.value[0] : null;
  });

  // Actions
  async function fetchRepairs(showLoading = true) {
    const revision = fetchRevision;
    if (showLoading) {
      loading.value = true;
    }
    error.value = null;

    try {
      // Only what the overview shows: open, in progress, waiting for pickup
      const response = await api.listRepairs({ active: true });
      if (response.data && revision === fetchRevision) {
        repairs.value = response.data;
      }
    } catch (err) {
      console.error("Error fetching repairs:", err);
      if (revision === fetchRevision) {
        error.value = "Failed to fetch repairs";
      }
    } finally {
      if (showLoading && revision === fetchRevision) {
        loading.value = false;
      }
    }
  }

  function startAutoRefresh() {
    if (autoRefreshInterval !== null) {
      return; // Already running
    }
    // No loading spinner during background refreshes; hidden tabs skip them
    autoRefreshInterval = window.setInterval(() => {
      if (document.visibilityState === "visible") void fetchRepairs(false);
    }, AUTO_REFRESH_INTERVAL_MS);
    document.addEventListener("visibilitychange", refreshWhenVisible);
  }

  /** Catch up right away when the tab comes back. */
  function refreshWhenVisible() {
    if (document.visibilityState === "visible") void fetchRepairs(false);
  }

  function stopAutoRefresh() {
    document.removeEventListener("visibilitychange", refreshWhenVisible);
    if (autoRefreshInterval !== null) {
      clearInterval(autoRefreshInterval);
      autoRefreshInterval = null;
    }
  }

  function clear() {
    fetchRevision += 1;
    stopAutoRefresh()
    repairs.value = []
    loading.value = false
    error.value = null
  }

  /** Save a status change, refresh the list and return the repair as the server stored it. */
  async function saveStatusUpdate(repairId: number, updates: RepairUpdate): Promise<Repair> {
    const response = await api.updateRepair({ id: repairId }, updates);
    await fetchRepairs(false);
    if (!response.data) {
      throw new Error("Server returned no repair");
    }
    return response.data;
  }

  async function transitionRepairStatus(input: RepairStatusTransitionInput): Promise<Repair> {
    const { repairId, fromStatus, toStatus, statusDetail, user_id } = input;

    if (!canTransitionStatus(fromStatus, toStatus)) {
      throw new Error(
        `Status transition not allowed: ${fromStatus} -> ${toStatus}`,
      );
    }

    if (requiresReparateurForTransition(fromStatus, toStatus) && !user_id) {
      throw new Error("Reparateur ist für diesen Statuswechsel erforderlich");
    }

    // Side effects (back to Offen clears the repairer, reopening clears
    // closed_at and the handover) are applied by the backend.
    return saveStatusUpdate(repairId, {
      status: toStatus,
      status_detail: statusDetail || undefined,
      user_id: user_id || undefined,
    });
  }

  async function completeSuccessfulRepair(
    input: CompleteSuccessfulRepairInput,
  ): Promise<Repair> {
    const {
      repairId,
      fromStatus,
      statusDetail,
      user_id,
      repairDescription,
      repairDuration,
    } = input;

    const toStatus: RepairStatus = "Repariert";

    if (!canTransitionStatus(fromStatus, toStatus)) {
      throw new Error(
        `Status transition not allowed: ${fromStatus} -> ${toStatus}`,
      );
    }

    if (!repairDescription.trim()) {
      throw new Error("Reparaturbeschreibung ist erforderlich");
    }

    if (repairDuration < 0) {
      throw new Error("Reparaturdauer muss 0 oder groesser sein");
    }

    return saveStatusUpdate(repairId, {
      status: toStatus,
      status_detail: statusDetail || undefined,
      user_id: user_id || undefined,
      reparatur_besch: repairDescription.trim(),
      reparatur_dauer: repairDuration,
    });
  }

  async function completeFailedRepair(input: CompleteFailedRepairInput): Promise<Repair> {
    const { repairId, fromStatus, statusDetail, user_id, repairDescription, repairDuration } =
      input;

    const toStatus: RepairStatus = "Nicht Repariert";

    if (!canTransitionStatus(fromStatus, toStatus)) {
      throw new Error(
        `Status transition not allowed: ${fromStatus} -> ${toStatus}`,
      );
    }

    if (!repairDescription.trim()) {
      throw new Error("Begründung ist erforderlich");
    }

    return saveStatusUpdate(repairId, {
      status: toStatus,
      status_detail: statusDetail || undefined,
      user_id: user_id || undefined,
      reparatur_besch: repairDescription.trim(),
      reparatur_dauer: repairDuration ?? undefined,
    });
  }

  return {
    // State
    repairs,
    loading,
    error,

    // Computed
    openRepairs,
    inProgressRepairs,
    nextRepair,

    // Actions
    fetchRepairs,
    startAutoRefresh,
    stopAutoRefresh,
    clear,
    transitionRepairStatus,
    completeSuccessfulRepair,
    completeFailedRepair,
  };
});
