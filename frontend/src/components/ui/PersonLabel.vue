<script setup lang="ts">
import { computed } from 'vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { personName, type NamedPerson } from '@/utils/person'

/**
 * A person, always as role icon + full name in plain text (docs/STYLEGUIDE.md → People).
 * role "author" has no icon; it follows a date in meta lines.
 */
const {
  person,
  role,
  emptyText = '–',
} = defineProps<{
  person: NamedPerson | null | undefined
  role: 'customer' | 'repairer' | 'author'
  /** Shown when there is no person, e.g. "Niemand zugewiesen". */
  emptyText?: string
}>()

const ROLE_ICON = { customer: 'mdi-account', repairer: 'mdi-account-wrench', author: '' } as const

const name = computed(() => (person ? personName(person) : emptyText))
const isUser = computed(() => role === 'repairer' || role === 'author')
</script>

<template>
  <span class="d-inline-flex align-center" :class="{ 'text-medium-emphasis': !person }">
    <UserAvatar
      v-if="person && isUser"
      :src="person?.avatar_url"
      :label="`Avatar von ${name}`"
      :size="22"
      class="mr-1"
    />
    <v-icon v-else-if="ROLE_ICON[role]" :icon="ROLE_ICON[role]" size="small" class="mr-1" />
    {{ name }}
  </span>
</template>
