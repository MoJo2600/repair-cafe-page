<script setup lang="ts">
import { computed } from 'vue'
import { getRepairStatusColor, getRepairStatusIcon, type RepairStatus } from '@/domain/repairStatus'
import type { QuickAction } from './types'

/**
 * Bottom action bar of the repair work page on small screens, within thumb reach:
 * the suggested next status, a new log entry, and a menu with everything else.
 */
const props = defineProps<{
  forwardStatuses: RepairStatus[]
  backwardStatuses: RepairStatus[]
  bestNextStatus: RepairStatus | null
  savingStatus: boolean
  /** The action with key "log" gets its own button; the rest go in the menu. */
  actions: QuickAction[]
}>()
const emit = defineEmits<{ transition: [status: RepairStatus] }>()

const otherForwardStatuses = computed(() =>
  props.forwardStatuses.filter((status) => status !== props.bestNextStatus)
)
const logAction = computed(() => props.actions.find((a) => a.key === 'log'))
const menuActions = computed(() =>
  props.actions
    .filter((a) => a.key !== 'log')
    .flatMap((action) => (action.secondaryAction ? [action, action.secondaryAction] : [action]))
)
</script>

<template>
  <div class="app-action-bar action-bar d-flex align-center ga-2 pa-3">
    <v-btn
      v-if="bestNextStatus"
      :color="getRepairStatusColor(bestNextStatus)"
      :prepend-icon="getRepairStatusIcon(bestNextStatus)"
      :loading="savingStatus"
      size="large"
      variant="flat"
      class="flex-grow-1"
      @click="emit('transition', bestNextStatus)"
    >
      Weiter: {{ bestNextStatus }}
    </v-btn>
    <v-btn
      v-if="logAction"
      :icon="logAction.icon"
      size="large"
      variant="tonal"
      color="primary"
      :aria-label="logAction.title"
      @click="logAction.run"
    />
    <v-menu location="top end">
      <template #activator="{ props: menuProps }">
        <v-btn
          v-bind="menuProps"
          icon="mdi-dots-vertical"
          size="large"
          variant="tonal"
          aria-label="Weitere Aktionen"
        />
      </template>
      <v-list>
        <v-list-subheader v-if="otherForwardStatuses.length">
          Weitere Vorwärts-Schritte
        </v-list-subheader>
        <v-list-item
          v-for="status in otherForwardStatuses"
          :key="status"
          :prepend-icon="getRepairStatusIcon(status)"
          :title="status"
          @click="emit('transition', status)"
        />
        <v-divider v-if="otherForwardStatuses.length" />
        <v-list-subheader v-if="backwardStatuses.length">Zurück im Ablauf</v-list-subheader>
        <v-list-item
          v-for="status in backwardStatuses"
          :key="status"
          :prepend-icon="getRepairStatusIcon(status)"
          :base-color="getRepairStatusColor(status)"
          :title="status"
          @click="emit('transition', status)"
        />
        <v-divider v-if="otherForwardStatuses.length || backwardStatuses.length" />
        <v-list-item
          v-for="action in menuActions"
          :key="action.key"
          :prepend-icon="action.icon"
          :title="action.title"
          :disabled="action.loading"
          :base-color="action.key === 'disposal' ? 'error' : undefined"
          @click="action.run"
        />
      </v-list>
    </v-menu>
  </div>
</template>

<style scoped>
/* Sits above the app footer (Vuetify sets --v-layout-bottom on v-main) */
.action-bar {
  margin: 0 -16px;
}
</style>
