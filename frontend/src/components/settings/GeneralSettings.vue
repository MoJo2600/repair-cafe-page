<script setup lang="ts">
/** Settings tab "Allgemein": organisation, logo, optional features, celebration sound, upload limits. */
import { onMounted, onUnmounted, ref } from 'vue'
import { api } from '@/api/client'
import { CELEBRATION_SOUND_URL } from '@/composables/useCelebration'
import UploadSettingsCard from '@/components/settings/UploadSettingsCard.vue'
import { useToast } from '@/composables/useToast'
import { useConfigStore } from '@/stores/configStore'
import { errorMessage } from '@/utils/errors'

const toast = useToast()
const configStore = useConfigStore()

// ── Organisation config ───────────────────────────────────────────────────

const orgForm = ref({
  org_name: '',
  org_website: '',
  repair_handover_enabled: false,
})
/** PUBLIC_URL of the deployment; read-only, set in the server environment. */
const publicUrl = ref('')
const orgSaving = ref(false)
const featuresSaving = ref(false)

async function loadOrgConfig() {
  try {
    const cfg = await api.getAppConfig()
    orgForm.value = {
      org_name: cfg.org_name ?? '',
      org_website: cfg.org_website ?? '',
      repair_handover_enabled: cfg.repair_handover_enabled ?? false,
    }
    publicUrl.value = cfg.public_url ?? ''
  } catch (err) {
    toast.error(errorMessage(err, 'Konfiguration konnte nicht geladen werden'))
  }
}

async function saveOrg() {
  orgSaving.value = true
  try {
    const cfg = await api.updateAppConfig({
      org_name: orgForm.value.org_name,
      org_website: orgForm.value.org_website,
    })
    orgForm.value = {
      org_name: cfg.org_name ?? '',
      org_website: cfg.org_website ?? '',
      repair_handover_enabled: cfg.repair_handover_enabled ?? false,
    }
    configStore.clear()
    configStore.setAppConfig(cfg)
    toast.success('Organisation gespeichert')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Speichern der Organisation'))
  } finally {
    orgSaving.value = false
  }
}

async function saveFeatures() {
  featuresSaving.value = true
  try {
    const cfg = await api.updateAppConfig({
      repair_handover_enabled: orgForm.value.repair_handover_enabled,
    })
    orgForm.value.repair_handover_enabled = cfg.repair_handover_enabled ?? false
    configStore.clear()
    configStore.setAppConfig(cfg)
    toast.success('Optionale Funktionen gespeichert')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Speichern der optionalen Funktionen'))
  } finally {
    featuresSaving.value = false
  }
}

// ── Logo upload ──────────────────────────────────────────────────────────────

const logoFile = ref<File | null>(null)
const logoUploading = ref(false)
const logoPreview = ref<string | null>(null)

function onLogoFileChange(file: File | File[] | null) {
  const f = Array.isArray(file) ? file[0] : file
  if (f) {
    logoPreview.value = URL.createObjectURL(f)
  } else {
    logoPreview.value = null
  }
}

async function uploadLogo() {
  if (!logoFile.value) return
  logoUploading.value = true
  try {
    await api.uploadLogo({ file: logoFile.value })
    toast.success('Logo erfolgreich aktualisiert')
    logoFile.value = null
    // Update all favicon links in the document head
    const bust = `?t=${Date.now()}`
    document
      .querySelectorAll<HTMLLinkElement>('link[rel="icon"], link[rel="apple-touch-icon"]')
      .forEach((el) => {
        el.href = `/api/config/logo${bust}`
      })
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Hochladen des Logos'))
  } finally {
    logoUploading.value = false
  }
}

// ── Celebration sound ────────────────────────────────────────────────────────

/** Shown in the hint; updated when the upload limits are saved below. */
const soundMaxMb = ref(2)
const soundFile = ref<File | null>(null)
const soundUploading = ref(false)
const soundResetting = ref(false)
let soundPreview: HTMLAudioElement | null = null

/** Plays the active sound (fresh from the server, so right after an upload too). */
function previewSound() {
  soundPreview?.pause()
  soundPreview = new Audio(`${CELEBRATION_SOUND_URL}?t=${Date.now()}`)
  soundPreview.play().catch((err) => {
    toast.error(errorMessage(err, 'Ton konnte nicht abgespielt werden'))
  })
}

async function uploadSound() {
  if (!soundFile.value) return
  soundUploading.value = true
  try {
    await api.uploadCelebrationSound({ file: soundFile.value })
    toast.success('Jubelton erfolgreich aktualisiert')
    soundFile.value = null
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Hochladen des Jubeltons'))
  } finally {
    soundUploading.value = false
  }
}

async function resetSound() {
  soundResetting.value = true
  try {
    await api.resetCelebrationSound()
    toast.success('Standard-Jubelton ist wieder aktiv')
  } catch (err) {
    toast.error(errorMessage(err, 'Zurücksetzen fehlgeschlagen'))
  } finally {
    soundResetting.value = false
  }
}

onUnmounted(() => soundPreview?.pause())

async function loadSoundLimit() {
  try {
    soundMaxMb.value = (await api.getUploadSettings()).celebration_sound_max_mb ?? 2
  } catch {
    // keep the default in the hint; the upload card reports load errors
  }
}

onMounted(() => {
  void loadOrgConfig()
  void loadSoundLimit()
})
</script>

<template>
  <div>
    <!-- Organisation -->
    <v-card class="mb-4">
      <v-card-title>Organisation</v-card-title>
      <v-card-text>
        <p class="mb-4">
          Name und Website der Organisation werden auf gedruckten Etiketten angezeigt.
        </p>
        <v-row class="ga-4">
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="orgForm.org_name"
              label="Name der Organisation"
              hide-details="auto"
              placeholder="Repair Café"
            />
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="orgForm.org_website"
              label="Website der Organisation"
              hide-details="auto"
              placeholder="https://example.org"
            />
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              :model-value="publicUrl || 'nicht gesetzt'"
              label="Öffentliche URL (für QR-Codes)"
              readonly
              prepend-inner-icon="mdi-lock"
              hint="Festgelegt über die Umgebungsvariable PUBLIC_URL. Ist sie leer, verweisen QR-Codes auf die Adresse, über die gedruckt wird."
              persistent-hint
            />
          </v-col>
        </v-row>
      </v-card-text>
      <v-card-actions class="px-4 pb-4">
        <v-spacer />
        <v-btn color="primary" variant="flat" :loading="orgSaving" @click="saveOrg">
          Speichern
        </v-btn>
      </v-card-actions>
    </v-card>

    <v-card class="mb-4">
      <v-card-title>Logo / Icon</v-card-title>
      <v-card-text>
        <p class="mb-4 text-body-medium text-medium-emphasis">
          Laden Sie ein neues Logo hoch (PNG oder JPEG). Es wird sofort als App-Icon und Favicon
          aktiv.
        </p>
        <v-row class="ga-4 align-center">
          <v-col cols="auto">
            <v-img
              :src="logoPreview ?? '/api/config/logo'"
              width="64"
              height="64"
              cover
              rounded="lg"
              class="border"
            />
          </v-col>
          <v-col cols="12" sm>
            <v-file-input
              v-model="logoFile"
              label="Neues Logo hochladen"
              accept="image/png,image/jpeg,.png,.jpg,.jpeg"
              prepend-icon="mdi-image"
              hide-details="auto"
              @update:model-value="onLogoFileChange"
            />
          </v-col>
          <v-col cols="12" sm="auto">
            <v-btn
              color="primary"
              variant="flat"
              :loading="logoUploading"
              :disabled="!logoFile"
              @click="uploadLogo"
            >
              Hochladen
            </v-btn>
          </v-col>
        </v-row>
      </v-card-text>
    </v-card>

    <v-card class="mb-4">
      <v-card-title>Jubelton</v-card-title>
      <v-card-text>
        <p class="mb-4">
          Wird auf dem Dashboard abgespielt, wenn ein Gerät repariert wurde. Laden Sie eine
          MP3-Datei hoch (max. {{ soundMaxMb }} MB). Geöffnete Dashboards übernehmen den neuen Ton
          nach dem Neuladen.
        </p>
        <v-row class="ga-4 align-center">
          <v-col cols="12" sm>
            <v-file-input
              v-model="soundFile"
              label="Neuen Jubelton hochladen"
              accept="audio/mpeg,.mp3"
              prepend-icon="mdi-music-note"
              hide-details="auto"
            />
          </v-col>
          <v-col cols="12" sm="auto" class="d-flex flex-wrap ga-2">
            <v-btn
              color="primary"
              variant="flat"
              :loading="soundUploading"
              :disabled="!soundFile"
              @click="uploadSound"
            >
              Hochladen
            </v-btn>
            <v-btn variant="tonal" prepend-icon="mdi-play" @click="previewSound">Anhören</v-btn>
            <v-btn variant="text" :loading="soundResetting" @click="resetSound">Standard</v-btn>
          </v-col>
        </v-row>
      </v-card-text>
      <v-card-actions class="px-4 pb-4">
        <v-spacer />
        <v-btn color="primary" variant="flat" :loading="featuresSaving" @click="saveFeatures">
          Speichern
        </v-btn>
      </v-card-actions>
    </v-card>

    <UploadSettingsCard @saved="(s) => (soundMaxMb = s.celebration_sound_max_mb ?? soundMaxMb)" />

    <!-- Optionale Funktionen -->
    <v-card class="mb-4">
      <v-card-title>Optionale Funktionen</v-card-title>
      <v-card-text>
        <v-switch
          v-model="orgForm.repair_handover_enabled"
          label="Kundengeräte bis zur Abholung verwalten"
          color="primary"
          hint="Zeigt nach dem Reparaturabschluss den Status „Zur Abholung bereit“ und protokolliert die Ausgabe."
          persistent-hint
        />
      </v-card-text>
    </v-card>

    <v-card class="mb-4">
      <v-card-title>Sonstiges</v-card-title>
      <v-list bg-color="transparent">
        <v-list-item
          to="/styleguide"
          prepend-icon="mdi-palette-outline"
          title="Styleguide"
          subtitle="Gestaltungsrichtlinien und UI-Komponenten anzeigen"
          append-icon="mdi-chevron-right"
        />
      </v-list>
    </v-card>
  </div>
</template>
