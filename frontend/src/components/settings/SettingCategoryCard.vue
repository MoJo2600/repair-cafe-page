<script setup lang="ts">
/**
 * One dropdown category (repair types, test devices) as a table, or as a list on
 * small screens. Editing happens in the parent (WorkshopSettings).
 */
import { useDisplay } from 'vuetify'
import { computed, shallowRef } from 'vue'
import type { SettingResponse } from '@/api/types'
import DataTableCard from '@/components/ui/DataTableCard.vue'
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
const search = shallowRef('')

const headers = [
  { title: 'Name', key: 'name', sortable: true },
  ...(props.withSerialNumber
    ? [{ title: 'Seriennummer', key: 'serial_number', sortable: false }]
    : []),
  { title: 'Reihenfolge', key: 'sort_order', sortable: true, width: '120px' },
  { title: 'Status', key: 'is_active', sortable: false, width: '100px' },
  { title: 'Aktionen', key: 'actions', sortable: false, width: '100px', align: 'end' as const },
]

const filteredItems = computed(() => {
  const query = search.value.trim().toLowerCase()
  if (!query) return props.items
  return props.items.filter(
    (item) =>
      item.name.toLowerCase().includes(query) || item.serial_number?.toLowerCase().includes(query)
  )
})

function subtitle(item: SettingResponse): string {
  const order = `Reihenfolge ${item.sort_order}`
  return props.withSerialNumber ? item.serial_number || order : order
}
</script>

<template>
  <DataTableCard v-model:search="search" :title="title" class="mb-4">
    <template #actions>
      <v-btn size="small" color="primary" prepend-icon="mdi-plus" @click="emit('create')">
        Hinzufügen
      </v-btn>
    </template>
    <template #meta>{{ filteredItems.length }} Einträge</template>

    <v-data-table
      v-if="!smAndDown"
      :headers="headers"
      :items="filteredItems"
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
        v-for="item in filteredItems"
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
      <v-list-item v-if="filteredItems.length === 0" title="Keine Einträge" />
    </v-list>
  </DataTableCard>
</template>
