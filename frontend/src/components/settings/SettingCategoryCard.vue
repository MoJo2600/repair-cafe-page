<script setup lang="ts">
/**
 * One dropdown category (repair types, test devices) as a table, or as a list on
 * small screens. Editing happens in the parent (WorkshopSettings).
 */
import { useDisplay } from 'vuetify'
import type { SettingResponse } from '@/api/types'
import StatusChip from '@/components/ui/StatusChip.vue'
import TableRowActions from '@/components/ui/TableRowActions.vue'

const props = defineProps<{
  title: string
  items: SettingResponse[]
  loading: boolean
  /** Test devices have a serial number column. */
  withSerialNumber?: boolean
}>()
const emit = defineEmits<{
  create: []
  edit: [item: SettingResponse]
  delete: [item: SettingResponse]
}>()

const { smAndDown } = useDisplay()

const headers = [
  { title: 'Name', key: 'name', sortable: true },
  ...(props.withSerialNumber
    ? [{ title: 'Seriennummer', key: 'serial_number', sortable: false }]
    : []),
  { title: 'Reihenfolge', key: 'sort_order', sortable: true, width: '120px' },
  { title: 'Status', key: 'is_active', sortable: false, width: '100px' },
  { title: 'Aktionen', key: 'actions', sortable: false, width: '100px', align: 'end' as const },
]

function subtitle(item: SettingResponse): string {
  const order = `Reihenfolge ${item.sort_order}`
  return props.withSerialNumber ? item.serial_number || order : order
}
</script>

<template>
  <v-card class="mb-6">
    <v-card-title class="d-flex align-center justify-space-between flex-wrap ga-2">
      <span>{{ title }}</span>
      <v-btn size="small" color="primary" prepend-icon="mdi-plus" @click="emit('create')">
        Hinzufügen
      </v-btn>
    </v-card-title>
    <v-data-table
      v-if="!smAndDown"
      :headers="headers"
      :items="items"
      :loading="loading"
      item-value="id"
      hover
      density="comfortable"
    >
      <template #item.is_active="{ item }">
        <StatusChip v-if="item.is_active" label="Aktiv" color="success" icon="mdi-check" />
        <StatusChip v-else label="Inaktiv" icon="mdi-cancel" />
      </template>
      <template #item.actions="{ item }">
        <TableRowActions primary-label="Bearbeiten" @primary="emit('edit', item)">
          <template #secondary>
            <v-list-item
              prepend-icon="mdi-delete"
              title="Löschen"
              base-color="error"
              @click="emit('delete', item)"
            />
          </template>
        </TableRowActions>
      </template>
    </v-data-table>
    <v-list v-else lines="two">
      <v-list-item
        v-for="item in items"
        :key="item.id"
        :title="item.name"
        :subtitle="subtitle(item)"
      >
        <template #prepend>
          <v-icon
            :icon="item.is_active ? 'mdi-check-circle' : 'mdi-cancel'"
            :color="item.is_active ? 'success' : undefined"
          />
        </template>
        <template #append>
          <v-btn icon="mdi-pencil" size="small" variant="text" @click="emit('edit', item)" />
          <v-btn
            icon="mdi-delete"
            size="small"
            variant="text"
            color="error"
            @click="emit('delete', item)"
          />
        </template>
      </v-list-item>
      <v-list-item v-if="items.length === 0" title="Keine Einträge" />
    </v-list>
  </v-card>
</template>
