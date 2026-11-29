<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { documentUrl } from '@/api/documents'
import { usePrintLabel } from '@/composables/usePrintLabel'
import RepairNumber from '@/components/ui/RepairNumber.vue'

/** Wizard step 5: the repair is saved; print the label and hand the device on. */
const props = defineProps<{
  repairId: number
  qrToken: string | null
  labelPrinterEnabled: boolean
}>()

const router = useRouter()
const { printLabel, printing } = usePrintLabel()
const disclaimerUrl = computed(() => documentUrl(props.repairId, 'disclaimer'))

function openRepair() {
  if (props.qrToken) void router.push(`/edit/${props.qrToken}`)
}
</script>

<template>
  <v-empty-state icon="mdi-check-circle" color="success" title="Reparatur erstellt">
    <template #media>
      <RepairNumber :id="repairId" status="Offen" :size="72" class="mb-4" />
    </template>
    <template #text> Klebe das Etikett auf das Gerät und gib es zur Reparatur weiter. </template>
    <template #actions>
      <div class="d-flex flex-wrap justify-center ga-2">
        <v-btn
          v-if="labelPrinterEnabled"
          color="primary"
          variant="flat"
          size="large"
          prepend-icon="mdi-printer"
          :loading="printing"
          @click="printLabel(repairId)"
        >
          Etikett drucken
        </v-btn>
        <v-btn
          :href="disclaimerUrl"
          target="_blank"
          variant="tonal"
          size="large"
          prepend-icon="mdi-file-pdf-box"
        >
          Haftungsausschluss
        </v-btn>
        <v-btn variant="tonal" size="large" prepend-icon="mdi-clipboard-edit" @click="openRepair">
          Reparatur öffnen
        </v-btn>
      </div>
    </template>
  </v-empty-state>
</template>
