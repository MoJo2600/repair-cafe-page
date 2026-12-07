<script setup lang="ts">
/** Title row of a page, with optional subtitle and actions (docs/STYLEGUIDE.md → Layout). */
const {
  title,
  subtitle = '',
  banner = false,
  icon = '',
} = defineProps<{
  title: string
  subtitle?: string
  banner?: boolean
  icon?: string
}>()
</script>

<template>
  <div :class="['page-header', 'mb-4', { 'page-header--banner': banner }]">
    <div class="page-header__content">
      <h1 class="page-header__title">{{ title }}</h1>
      <div v-if="subtitle" class="page-header__subtitle">{{ subtitle }}</div>
    </div>
    <div v-if="$slots.actions" class="page-header__actions">
      <slot name="actions" />
    </div>
    <div v-if="banner && icon" class="page-header__icon" aria-hidden="true">
      <v-icon :icon="icon" />
    </div>
  </div>
</template>

<style scoped>
.page-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.page-header__content {
  flex-grow: 1;
}

.page-header__title {
  font-size: 1.5rem;
  font-weight: 500;
  line-height: 1.35;
}

.page-header__subtitle {
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-size: 1rem;
}

.page-header__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.page-header--banner {
  position: relative;
  min-height: 132px;
  padding: 24px 180px 24px 28px;
  overflow: hidden;
  background:
    radial-gradient(circle at 88% 32%, rgba(var(--v-theme-primary), 0.18), transparent 26%),
    rgb(var(--v-theme-surface-light));
  border: thin solid rgba(var(--v-theme-primary), 0.12);
  border-radius: 12px;
}

.page-header--banner .page-header__title {
  margin: 0 0 20px;
  font-size: 2rem;
  line-height: 1.2;
}

.page-header--banner .page-header__subtitle {
  font-size: 1rem;
}

.page-header__icon {
  position: absolute;
  inset: 50% 44px auto auto;
  display: grid;
  width: 104px;
  height: 104px;
  place-items: center;
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.1);
  border-radius: 32px;
  transform: translateY(-50%) rotate(-4deg);
}

.page-header__icon :deep(.v-icon) {
  font-size: 58px;
}

@media (max-width: 600px) {
  .page-header--banner {
    min-height: 112px;
    padding: 20px 112px 20px 20px;
  }

  .page-header--banner .page-header__title {
    margin-bottom: 12px;
    font-size: 1.625rem;
  }

  .page-header__icon {
    right: 20px;
    width: 76px;
    height: 76px;
    border-radius: 24px;
  }

  .page-header__icon :deep(.v-icon) {
    font-size: 42px;
  }
}
</style>
