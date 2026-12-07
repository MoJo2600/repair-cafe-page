<script setup lang="ts">
const search = defineModel<string>('search', { default: '' })

const {
  title = '',
  subtitle = '',
  searchable = true,
  searchLabel = 'Suchen…',
} = defineProps<{
  title?: string
  subtitle?: string
  searchable?: boolean
  searchLabel?: string
}>()
</script>

<template>
  <v-card class="app-data-table-card">
    <div v-if="title || subtitle" class="app-data-table-card__header">
      <div class="app-data-table-card__heading">
        <h2 v-if="title" class="text-title-large">{{ title }}</h2>
        <div v-if="subtitle" class="text-body-small text-medium-emphasis">{{ subtitle }}</div>
      </div>
    </div>

    <div
      v-if="searchable || $slots.filters || $slots.meta || $slots.actions"
      class="app-data-table-card__toolbar"
    >
      <v-text-field
        v-if="searchable"
        v-model="search"
        class="app-data-table-card__search"
        :label="searchLabel"
        prepend-inner-icon="mdi-magnify"
        density="compact"
        clearable
        hide-details
      />
      <div v-if="$slots.filters" class="app-data-table-card__filters">
        <slot name="filters" />
      </div>
      <div
        v-if="$slots.meta || $slots.actions"
        :class="['app-data-table-card__trailing', { 'ml-auto': !$slots.filters }]"
      >
        <div v-if="$slots.meta" class="app-data-table-card__meta">
          <slot name="meta" />
        </div>
        <div v-if="$slots.actions" class="app-data-table-card__actions">
          <slot name="actions" />
        </div>
      </div>
    </div>

    <slot />
  </v-card>
</template>

<style scoped>
.app-data-table-card {
  overflow: hidden;
}

.app-data-table-card__header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  padding: 20px 24px 16px;
}

.app-data-table-card__heading,
.app-data-table-card__actions,
.app-data-table-card__meta,
.app-data-table-card__trailing {
  min-width: 0;
}

.app-data-table-card__heading {
  flex: 1 1 240px;
}

.app-data-table-card__heading h2 {
  margin: 0;
}

.app-data-table-card__actions {
  display: flex;
  flex-wrap: nowrap;
  justify-content: flex-end;
  gap: 8px;
}

.app-data-table-card__toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 20px 24px;
}

.app-data-table-card__toolbar :deep(.v-field) {
  min-height: 48px;
}

.app-data-table-card__toolbar :deep(.v-btn) {
  min-height: 48px;
}

.app-data-table-card__toolbar :deep(.v-btn--icon) {
  width: 48px;
}

.app-data-table-card__header + .app-data-table-card__toolbar {
  padding-block-start: 0;
}

.app-data-table-card__search {
  flex: 0 1 320px;
  min-width: 240px;
}

.app-data-table-card__filters {
  display: flex;
  flex: 0 1 auto;
  gap: 12px;
  min-width: 0;
}

.app-data-table-card__trailing {
  display: flex;
  align-items: center;
  gap: 16px;
}

.app-data-table-card__meta {
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-size: 0.875rem;
  white-space: nowrap;
}

.app-data-table-card :deep(.v-data-table) {
  background: transparent;
}

.app-data-table-card :deep(.v-data-table thead) {
  background: rgb(var(--v-theme-surface-light));
}

.app-data-table-card :deep(.v-data-table thead th) {
  height: 52px;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-size: 0.875rem;
  font-weight: 500;
  white-space: nowrap;
}

.app-data-table-card :deep(.v-data-table tbody td) {
  height: 64px;
}

.app-data-table-card :deep(.v-data-table-footer) {
  min-height: 60px;
  border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
}

@media (max-width: 600px) {
  .app-data-table-card__header,
  .app-data-table-card__toolbar {
    padding-inline: 16px;
  }

  .app-data-table-card__search {
    flex-basis: 100%;
    min-width: 100%;
  }

  .app-data-table-card__toolbar,
  .app-data-table-card__filters {
    flex-wrap: wrap;
  }

  .app-data-table-card__trailing,
  .app-data-table-card__filters {
    flex-basis: 100%;
  }

  .app-data-table-card__trailing {
    justify-content: space-between;
  }
}
</style>
