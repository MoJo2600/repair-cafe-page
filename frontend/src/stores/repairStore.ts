import { api } from "@/api/client";
import { defineStore } from "pinia";
import { ref, computed } from "vue";
import type { RepairListItem, RepairUpdate } from "@/api/types";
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
      const response = await api.listRepairs();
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
    // No loading spinner during background refreshes
    autoRefreshInterval = window.setInterval(() => {
      void fetchRepairs(false);
    }, AUTO_REFRESH_INTERVAL_MS);
  }

  function stopAutoRefresh() {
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

  async function transitionRepairStatus(input: RepairStatusTransitionInput) {
    const { repairId, fromStatus, toStatus, statusDetail, user_id } = input;

    if (!canTransitionStatus(fromStatus, toStatus)) {
      throw new Error(
        `Status transition not allowed: ${fromStatus} -> ${toStatus}`,
      );
    }

    if (requiresReparateurForTransition(fromStatus, toStatus) && !user_id) {
      throw new Error("Reparateur ist für diesen Statuswechsel erforderlich");
    }

    const updates: RepairUpdate = {
      status: toStatus,
      status_detail: statusDetail || undefined,
    };

    // Business rule: reopening a repair clears the assigned repairer.
    if (fromStatus === "In Bearbeitung" && toStatus === "Offen") {
      updates.user_id = null;
    } else if (user_id) {
      updates.user_id = user_id;
    }

    await api.updateRepair({ id: repairId }, updates);
    await fetchRepairs(false);
  }

  async function completeSuccessfulRepair(
    input: CompleteSuccessfulRepairInput,
  ) {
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

    await api.updateRepair({ id: repairId }, {
      status: toStatus,
      status_detail: statusDetail || undefined,
      user_id: user_id || undefined,
      reparatur_besch: repairDescription.trim(),
      reparatur_dauer: repairDuration,
    });
    await fetchRepairs(false);
  }

  async function completeFailedRepair(input: CompleteFailedRepairInput) {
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

    await api.updateRepair({ id: repairId }, {
      status: toStatus,
      status_detail: statusDetail || undefined,
      user_id: user_id || undefined,
      reparatur_besch: repairDescription.trim(),
      reparatur_dauer: repairDuration ?? undefined,
    });
    await fetchRepairs(false);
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
