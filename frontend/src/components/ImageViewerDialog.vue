<script setup lang="ts">
const open = defineModel<boolean>({ required: true })

const { src, alt = 'Bild' } = defineProps<{
  src: string | null
  alt?: string
}>()
</script>

<template>
  <v-dialog v-model="open" max-width="1400" class="image-viewer-dialog">
    <v-card class="image-viewer-card">
      <v-toolbar class="image-viewer-toolbar" density="comfortable">
        <v-toolbar-title class="text-body-medium">{{ alt }}</v-toolbar-title>
        <v-spacer />
        <v-btn icon="mdi-close" aria-label="Bildansicht schließen" @click="open = false" />
      </v-toolbar>
      <v-card-text class="image-viewer-content">
        <v-img v-if="src" :src="src" :alt="alt" contain eager class="image-viewer-image" />
      </v-card-text>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.image-viewer-card {
  max-height: calc(100dvh - 32px);
  overflow: hidden;
  color: white;
  background: rgb(var(--v-theme-scrim));
}

.image-viewer-toolbar {
  color: white;
  background: rgb(var(--v-theme-scrim));
}

.image-viewer-content {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 30vh;
  padding: 8px;
}

.image-viewer-image {
  width: 100%;
  height: calc(100dvh - 112px);
}
</style>
