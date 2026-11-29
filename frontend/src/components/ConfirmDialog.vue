<script setup lang="ts">
/**
 * Yes/no confirmation before a consequential action (delete, deactivate, replace).
 * The message goes into the default slot; other v-dialog attributes (e.g.
 * @after-leave) fall through. While `loading`, the dialog cannot be dismissed.
 */
withDefaults(
  defineProps<{
    title: string
    confirmLabel?: string
    /** Theme role of the confirm button and icon: error for destructive actions. */
    color?: 'error' | 'warning' | 'primary'
    icon?: string
    confirmIcon?: string
    loading?: boolean
    maxWidth?: number | string
  }>(),
  {
    confirmLabel: 'Löschen',
    color: 'error',
    icon: undefined,
    confirmIcon: undefined,
    loading: false,
    maxWidth: 420,
  }
)
const emit = defineEmits<{ confirm: [] }>()
const open = defineModel<boolean>({ required: true })
</script>

<template>
  <v-dialog v-model="open" :max-width="maxWidth" :persistent="loading">
    <v-card>
      <v-card-title class="text-title-large text-wrap">
        <v-icon v-if="icon" :icon="icon" :color="color" class="mr-2" />
        {{ title }}
      </v-card-title>
      <v-card-text>
        <slot />
      </v-card-text>
      <v-card-actions class="flex-wrap">
        <v-spacer />
        <v-btn variant="text" :disabled="loading" @click="open = false">Abbrechen</v-btn>
        <v-btn
          :color="color"
          variant="elevated"
          :prepend-icon="confirmIcon"
          :loading="loading"
          @click="emit('confirm')"
        >
          {{ confirmLabel }}
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>
