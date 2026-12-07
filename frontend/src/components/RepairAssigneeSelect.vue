<script setup lang="ts">
import { api } from '@/api/client'
import { computed, ref, shallowRef, watch } from 'vue'
import { useAuthStore } from '@/stores/authStore'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'
import UserSelect from '@/components/UserSelect.vue'

/** Who is responsible for a repair; the backend logs each change as an assignee change. */
const { repairId, assigneeId } = defineProps<{
  repairId: number
  assigneeId: number | null
}>()

const emit = defineEmits<{
  /** Saved on the server; the owner should update its repair and reload logs. */
  assigned: [userId: number | null]
}>()

const authStore = useAuthStore()
const toast = useToast()

const selected = ref<number | null>(assigneeId)
const saving = shallowRef(false)

watch(
  () => assigneeId,
  (value) => {
    selected.value = value
  }
)

const canAssignToMe = computed(
  () => !!authStore.currentUser && selected.value !== authStore.currentUser.id
)

async function assign(userId: number | null | undefined) {
  selected.value = userId ?? null
  saving.value = true
  try {
    await api.updateRepair({ id: repairId }, { user_id: selected.value })
    toast.success(selected.value ? 'Zuständigkeit aktualisiert' : 'Zuweisung entfernt')
    emit('assigned', selected.value)
  } catch (err) {
    toast.error('Fehler beim Zuweisen: ' + errorMessage(err, 'Unbekannter Fehler'))
    selected.value = assigneeId
  } finally {
    saving.value = false
  }
}

function assignToMe() {
  if (authStore.currentUser) void assign(authStore.currentUser.id)
}
</script>

<template>
  <div>
    <div class="d-flex align-center mb-2">
      <span class="text-title-medium">Zuständig</span>
      <v-spacer></v-spacer>
      <v-btn
        v-if="canAssignToMe"
        variant="text"
        size="small"
        prepend-icon="mdi-account-arrow-left"
        @click="assignToMe"
      >
        Mir zuweisen
      </v-btn>
    </div>
    <UserSelect
      :model-value="selected"
      :loading="saving"
      density="compact"
      clearable
      hide-details
      placeholder="Niemand zugewiesen"
      @update:model-value="assign"
    />
  </div>
</template>
