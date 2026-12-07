<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'

const {
  size = 40,
  label = 'Profilbild',
  src = null,
} = defineProps<{
  size?: number
  label?: string
  src?: string | null
}>()

const imageFailed = shallowRef(false)
const showImage = computed(() => Boolean(src) && !imageFailed.value)

watch(
  () => src,
  () => {
    imageFailed.value = false
  }
)
</script>

<template>
  <v-avatar :size="size" color="primary" variant="tonal" class="user-avatar" :aria-label="label">
    <v-img v-if="showImage && src" :src="src" alt="" cover @error="imageFailed = true" />
    <v-icon v-else icon="mdi-account" :size="size * 0.55" aria-hidden="true" />
  </v-avatar>
</template>

<style scoped>
.user-avatar {
  flex: 0 0 auto;
  border: thin solid rgba(var(--v-theme-primary), 0.2);
}
</style>
