<script setup lang="ts">
import { ref } from 'vue'
import type { VForm } from 'vuetify/components'
import DevicePhotoCapture from '@/components/DevicePhotoCapture.vue'
import DateField from '@/components/ui/DateField.vue'
import { requiredRule, type DeviceFields } from './types'

/** Wizard step 2: the device, its defect and an optional photo. */
const props = defineProps<{
  repairTypes: { id: number; name: string }[]
  /** The step is shown; the camera only runs while it is. */
  active: boolean
}>()
const device = defineModel<DeviceFields>({ required: true })
const photo = defineModel<File | null>('photo', { required: true })

function onRepairTypeChange(id: number | null) {
  device.value.repair_type = props.repairTypes.find((t) => t.id === id) ?? null
}

const formRef = ref<InstanceType<typeof VForm> | null>(null)
defineExpose({
  async validate(): Promise<boolean> {
    return (await formRef.value?.validate())?.valid ?? false
  },
})
</script>

<template>
  <v-form ref="formRef">
    <v-row density="compact">
      <v-col cols="12" sm="6">
        <v-text-field
          v-model="device.geraet_art"
          label="Gerät"
          placeholder="z. B. Toaster, Stehlampe"
          :rules="[requiredRule('Gerät ist erforderlich')]"
        />
      </v-col>
      <v-col cols="12" sm="6">
        <v-select
          v-model="device.repair_type_id"
          label="Kategorie"
          :items="repairTypes"
          item-value="id"
          item-title="name"
          :rules="[requiredRule('Kategorie ist erforderlich')]"
          @update:model-value="onRepairTypeChange"
        />
      </v-col>
      <v-col cols="12">
        <v-textarea
          v-model="device.defekt_besch"
          label="Beschreibung des Defekts"
          rows="3"
          :rules="[requiredRule('Beschreibung ist erforderlich')]"
        />
      </v-col>
      <v-col cols="12" sm="6">
        <DateField
          v-model="device.datum"
          label="Angenommen am"
          :rules="[requiredRule('Datum ist erforderlich')]"
        />
      </v-col>
    </v-row>
  </v-form>

  <div class="text-title-small text-medium-emphasis mb-1">Foto des Geräts (optional)</div>
  <p class="text-body-small text-medium-emphasis mb-3">
    Ein Foto zeigt den Zustand bei der Annahme. Weitere Fotos kannst du später in Logeinträgen
    hinzufügen.
  </p>
  <DevicePhotoCapture v-model="photo" :active="active" :category="device.repair_type?.name" />
</template>
