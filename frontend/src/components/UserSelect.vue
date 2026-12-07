<script setup lang="ts">
import { computed, onMounted } from 'vue'
import type { UserResponse } from '@/api/types'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useUserStore } from '@/stores/userStore'
import { personName } from '@/utils/person'

defineOptions({ inheritAttrs: false })

const model = defineModel<number | null>({ default: null })
const { users = undefined, loading = false } = defineProps<{
  users?: UserResponse[]
  loading?: boolean
}>()

const userStore = useUserStore()
const options = computed(() =>
  users
    ? users
        .map((user) => ({
          value: user.id,
          title: personName(user),
          avatar_url: user.avatar_url,
        }))
        .sort((a, b) => a.title.localeCompare(b.title, 'de'))
    : userStore.userOptions
)
const effectiveLoading = computed(() => loading || (users === undefined && userStore.loading))

onMounted(() => {
  if (users === undefined && !userStore.loaded) void userStore.fetchUsers()
})
</script>

<template>
  <v-autocomplete
    v-model="model"
    :items="options"
    item-title="title"
    item-value="value"
    :loading="effectiveLoading"
    v-bind="$attrs"
  >
    <template #item="{ props: itemProps, item }">
      <v-list-item v-bind="itemProps" title="">
        <template #prepend>
          <UserAvatar :size="32" :src="item.avatar_url" :label="`Avatar von ${item.title}`" />
        </template>
        <v-list-item-title>{{ item.title }}</v-list-item-title>
      </v-list-item>
    </template>
    <template #selection="{ item }">
      <span class="d-inline-flex align-center ga-2">
        <UserAvatar :size="28" :src="item.avatar_url" :label="`Avatar von ${item.title}`" />
        {{ item.title }}
      </span>
    </template>
  </v-autocomplete>
</template>
