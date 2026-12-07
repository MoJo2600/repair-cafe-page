<script setup lang="ts">
const { size = 40, label = 'Profilbild' } = defineProps<{
  size?: number
  label?: string
}>()
</script>

<template>
  <v-avatar :size="size" color="primary" variant="tonal" class="user-avatar" :aria-label="label">
    <v-icon icon="mdi-account" :size="size * 0.55" aria-hidden="true" />
  </v-avatar>
</template>

<style scoped>
.user-avatar {
  flex: 0 0 auto;
  border: thin solid rgba(var(--v-theme-primary), 0.2);
}
</style>
