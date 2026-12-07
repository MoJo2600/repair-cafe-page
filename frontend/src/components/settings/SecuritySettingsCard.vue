<script setup lang="ts">
/** Limits for wrong PINs and failed password logins; apply without a restart. */
import { onMounted, ref } from 'vue'
import type { VForm } from 'vuetify/components'
import { api } from '@/api/client'
import type { SecuritySettings } from '@/api/types'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'

type Field = keyof SecuritySettings

interface FieldSpec {
  key: Field
  label: string
  hint: string
  suffix: string
  // Same bounds as SecuritySettings in app/schemas.py (the backend enforces them)
  min: number
  max: number
}

const PIN_FIELDS: FieldSpec[] = [
  {
    key: 'pin_idle_timeout_seconds',
    label: 'Automatische Sperre nach',
    hint: 'Inaktivität, nach der ein Gerät mit eingeschalteter Auto-Sperre gesperrt wird',
    suffix: 'Sekunden',
    min: 15,
    max: 3600,
  },
  {
    key: 'pin_max_failed_per_session',
    label: 'Falsche PINs pro Sitzung',
    hint: 'Danach wird die Sitzung abgemeldet (nach je 3 Fehlversuchen 60 s Pause)',
    suffix: 'Versuche',
    min: 3,
    max: 20,
  },
  {
    key: 'pin_max_failed_per_account',
    label: 'Falsche PINs pro Konto',
    hint: 'Pro angemeldetem Konto innerhalb des Zeitfensters',
    suffix: 'Versuche',
    min: 3,
    max: 50,
  },
  {
    key: 'pin_max_failed_global',
    label: 'Falsche PINs insgesamt',
    hint: 'Danach ist die PIN-Entsperrung für alle pausiert; SSO/Passwort funktionieren weiter',
    suffix: 'Versuche',
    min: 5,
    max: 200,
  },
  {
    key: 'pin_rate_window_minutes',
    label: 'Zeitfenster für PIN-Limits',
    hint: 'Gilt für die Limits pro Konto und insgesamt',
    suffix: 'Minuten',
    min: 1,
    max: 1440,
  },
]

const LOGIN_FIELDS: FieldSpec[] = [
  {
    key: 'login_max_failed_per_user',
    label: 'Fehlversuche pro Benutzername',
    hint: 'Danach ist der Benutzername bis zum Ablauf des Zeitfensters gesperrt',
    suffix: 'Versuche',
    min: 3,
    max: 50,
  },
  {
    key: 'login_max_failed_per_ip',
    label: 'Fehlversuche pro IP-Adresse',
    hint: 'Über alle Benutzernamen hinweg',
    suffix: 'Versuche',
    min: 3,
    max: 200,
  },
  {
    key: 'login_rate_window_minutes',
    label: 'Zeitfenster für Login-Limits',
    hint: 'Zähler werden bei einem Neustart des Servers zurückgesetzt',
    suffix: 'Minuten',
    min: 1,
    max: 1440,
  },
]

const toast = useToast()

const form = ref<Partial<Record<Field, number>>>({})
const formRef = ref<InstanceType<typeof VForm> | null>(null)
const loading = ref(false)
const saving = ref(false)

function rangeRule(spec: FieldSpec) {
  return (v: number | string | null | undefined) => {
    const n = Number(v)
    return (
      (v !== '' && v != null && Number.isInteger(n) && n >= spec.min && n <= spec.max) ||
      `Ganze Zahl von ${spec.min} bis ${spec.max}`
    )
  }
}

async function load() {
  loading.value = true
  try {
    form.value = { ...(await api.getSecuritySettings()) }
  } catch (err) {
    toast.error(errorMessage(err, 'Sicherheitseinstellungen konnten nicht geladen werden'))
  } finally {
    loading.value = false
  }
}

async function save() {
  const { valid } = (await formRef.value?.validate()) ?? { valid: true }
  if (!valid) return
  saving.value = true
  try {
    const changes = Object.fromEntries(
      Object.entries(form.value).map(([key, value]) => [key, Number(value)])
    )
    form.value = { ...(await api.updateSecuritySettings(changes)) }
    toast.success('Sicherheitseinstellungen gespeichert')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Speichern der Sicherheitseinstellungen'))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <v-card class="mb-4" :loading="loading">
    <v-card-title>Anmeldeschutz</v-card-title>
    <v-form ref="formRef" @submit.prevent="save">
      <v-card-text>
        <p class="mb-4">
          Begrenzt falsche PIN-Eingaben und fehlgeschlagene Passwort-Logins. Änderungen gelten
          sofort.
        </p>
        <div class="text-title-small mb-3">PIN-Entsperrung in der Werkstatt</div>
        <v-row>
          <v-col v-for="spec in PIN_FIELDS" :key="spec.key" cols="12" sm="6">
            <v-text-field
              v-model.number="form[spec.key]"
              type="number"
              :label="spec.label"
              :suffix="spec.suffix"
              :min="spec.min"
              :max="spec.max"
              :hint="spec.hint"
              persistent-hint
              :rules="[rangeRule(spec)]"
            />
          </v-col>
        </v-row>
        <v-divider class="my-4" />
        <div class="text-title-small mb-3">Passwort-Login</div>
        <v-row>
          <v-col v-for="spec in LOGIN_FIELDS" :key="spec.key" cols="12" sm="6">
            <v-text-field
              v-model.number="form[spec.key]"
              type="number"
              :label="spec.label"
              :suffix="spec.suffix"
              :min="spec.min"
              :max="spec.max"
              :hint="spec.hint"
              persistent-hint
              :rules="[rangeRule(spec)]"
            />
          </v-col>
        </v-row>
      </v-card-text>
      <v-card-actions class="px-4 pb-4">
        <v-spacer />
        <v-btn type="submit" color="primary" variant="flat" :loading="saving">Speichern</v-btn>
      </v-card-actions>
    </v-form>
  </v-card>
</template>
