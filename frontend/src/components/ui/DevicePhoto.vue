<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { categoryIcon } from '@/domain/repairCategory'
import ImageViewerDialog from '@/components/ImageViewerDialog.vue'

defineOptions({ inheritAttrs: false })

/**
 * Picture of a device (docs/STYLEGUIDE.md → Repair identity): the device photo,
 * or a placeholder with the category's icon when there is none (or it fails to load).
 */
const {
  src = null,
  category = null,
  height = 160,
} = defineProps<{
  src?: string | null
  category?: string | null
  height?: number | string
}>()

const failed = shallowRef(false)
const zoomOpen = shallowRef(false)
watch(
  () => src,
  () => {
    failed.value = false
  }
)

const showPhoto = computed(() => !!src && !failed.value)
const alt = computed(() => (category ? `Foto des Geräts (${category})` : 'Foto des Geräts'))
const heightStyle = computed(() => (typeof height === 'number' ? `${height}px` : height))
// Scale the icon with a pixel height; relative heights ("100%") get a medium icon
const iconSize = computed(() => {
  const px = Number(height)
  return Number.isFinite(px) ? Math.max(32, Math.min(96, px / 2.5)) : 64
})
</script>

<template>
  <div class="device-photo" :style="{ height: heightStyle }" v-bind="$attrs">
    <button
      v-if="showPhoto"
      type="button"
      class="device-photo-button"
      :aria-label="`${alt} vergrößern`"
      @click.stop="zoomOpen = true"
    >
      <v-img
        :src="src ?? undefined"
        height="100%"
        contain
        rounded
        :alt="alt"
        @error="failed = true"
      />
      <span class="device-photo-zoom" aria-hidden="true">
        <v-icon icon="mdi-magnify" size="small" />
      </span>
    </button>
    <v-sheet
      v-else
      height="100%"
      color="surface-light"
      class="d-flex flex-column align-center justify-center ga-1"
      rounded
      role="img"
      :aria-label="category ? `Kein Foto, Kategorie ${category}` : 'Kein Foto'"
    >
      <v-icon :icon="categoryIcon(category)" :size="iconSize" class="text-medium-emphasis" />
      <span v-if="category" class="text-body-small text-medium-emphasis">{{ category }}</span>
    </v-sheet>

    <ImageViewerDialog v-if="showPhoto" v-model="zoomOpen" :src="src" :alt="alt" />
  </div>
</template>

<style scoped>
.device-photo {
  width: 100%;
  min-height: 0;
}

.device-photo-button {
  position: relative;
  display: block;
  width: 100%;
  height: 100%;
  padding: 0;
  overflow: hidden;
  color: inherit;
  cursor: zoom-in;
  background: transparent;
  border: 0;
  border-radius: 4px;
}

.device-photo-zoom {
  position: absolute;
  top: 8px;
  right: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  color: white;
  background: rgba(0, 0, 0, 0.58);
  border-radius: 50%;
}
</style>
