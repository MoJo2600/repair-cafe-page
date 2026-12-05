<script setup lang="ts">
import { getRepairStatusColor, getRepairStatusIcon, type RepairStatus } from '@/domain/repairStatus'
import RepairAssigneeSelect from '@/components/RepairAssigneeSelect.vue'
import type { QuickAction } from './types'

/**
 * Side panel of the repair work page (md and up): current status, the next
 * statuses, the assignee and the quick actions.
 */
defineProps<{
  repairId: number
  status?: string
  assigneeId: number | null
  forwardStatuses: RepairStatus[]
  backwardStatuses: RepairStatus[]
  bestNextStatus: RepairStatus | null
  savingStatus: boolean
  actions: QuickAction[]
}>()
const emit = defineEmits<{
  transition: [status: RepairStatus]
  assigned: [userId: number | null]
}>()
</script>

<template>
  <v-card>
    <v-card-item title="Status" prepend-icon="mdi-swap-horizontal" />
    <v-card-text class="d-flex flex-column ga-2">
      <v-alert
        :color="getRepairStatusColor(status)"
        :icon="getRepairStatusIcon(status)"
        variant="tonal"
        density="comfortable"
        class="current-status-alert mb-2"
      >
        <div class="text-body-small">Aktueller Status</div>
        <div class="text-title-large font-weight-bold">{{ status }}</div>
      </v-alert>

      <template v-if="forwardStatuses.length">
        <div class="status-section-label">
          <v-icon icon="mdi-arrow-right" size="small" />
          Vorwärts im Ablauf
        </div>
        <v-btn
          v-for="next in forwardStatuses"
          :key="next"
          :color="getRepairStatusColor(next)"
          :prepend-icon="getRepairStatusIcon(next)"
          :loading="savingStatus && next === bestNextStatus"
          :disabled="savingStatus"
          :variant="next === bestNextStatus ? 'flat' : 'tonal'"
          size="large"
          block
          @click="emit('transition', next)"
        >
          {{ next }}
        </v-btn>
      </template>

      <template v-if="backwardStatuses.length">
        <div
          class="status-section-label status-section-label--backward"
          :class="{ 'mt-2': forwardStatuses.length }"
        >
          <v-icon icon="mdi-arrow-left" size="small" />
          Zurück im Ablauf
        </div>
        <v-btn
          v-for="previous in backwardStatuses"
          :key="previous"
          :color="getRepairStatusColor(previous)"
          :prepend-icon="getRepairStatusIcon(previous)"
          :disabled="savingStatus"
          variant="outlined"
          block
          @click="emit('transition', previous)"
        >
          {{ previous }}
        </v-btn>
      </template>
    </v-card-text>

    <v-divider />
    <v-card-text>
      <RepairAssigneeSelect
        :repair-id="repairId"
        :assignee-id="assigneeId"
        @assigned="emit('assigned', $event)"
      />
    </v-card-text>

    <v-divider />
    <v-card-text class="d-flex flex-column ga-2">
      <div v-for="action in actions" :key="action.key" class="d-flex align-center ga-2">
        <v-btn
          :prepend-icon="action.icon"
          :loading="action.loading"
          :disabled="action.secondaryAction?.loading"
          variant="tonal"
          color="primary"
          size="large"
          class="flex-grow-1"
          @click="action.run"
        >
          {{ action.title }}
        </v-btn>
        <v-btn
          v-if="action.secondaryAction"
          :icon="action.secondaryAction.icon"
          :aria-label="action.secondaryAction.title"
          :title="action.secondaryAction.title"
          :loading="action.secondaryAction.loading"
          :disabled="action.loading"
          color="error"
          variant="tonal"
          size="small"
          @click="action.secondaryAction.run"
        />
      </div>
    </v-card-text>
  </v-card>
</template>

<style scoped>
.status-section-label {
  display: flex;
  align-items: center;
  gap: 4px;
  color: rgba(var(--v-theme-on-surface), var(--v-high-emphasis-opacity));
  font-size: 0.8125rem;
  font-weight: 600;
}

.status-section-label--backward {
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}

.current-status-alert :deep(.v-alert__icon) {
  font-size: 32px;
}
</style>
