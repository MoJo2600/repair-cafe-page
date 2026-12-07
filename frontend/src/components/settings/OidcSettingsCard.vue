<script setup lang="ts">
/**
 * SSO login via an OpenID Connect provider. Changes apply to the next login.
 * The client secret is write-only: the server only reports whether one is stored.
 */
import { computed, onMounted, ref } from 'vue'
import type { VForm } from 'vuetify/components'
import { api } from '@/api/client'
import type { OidcSettingsResponse, OidcTestResponse } from '@/api/types'
import StatusChip from '@/components/ui/StatusChip.vue'
import { useToast } from '@/composables/useToast'
import { errorMessage } from '@/utils/errors'

const emit = defineEmits<{ saved: [] }>()

const toast = useToast()

const state = ref<OidcSettingsResponse | null>(null)
const form = ref({
  enabled: false,
  issuer: '',
  client_id: '',
  scopes: '',
  pin_claim: '',
  admin_claim: '',
  groups_claim: '',
  denied_groups: '',
})
/** Empty keeps the stored secret. */
const newSecret = ref('')
const showSecret = ref(false)
const formRef = ref<InstanceType<typeof VForm> | null>(null)
const loading = ref(false)
const saving = ref(false)
const testing = ref(false)
const testResult = ref<OidcTestResponse | null>(null)

// Same rules as OidcSettings in app/schemas.py (the backend enforces them)
const urlRule = (v: string) => !v || /^https?:\/\/\S+$/.test(v.trim()) || 'URL mit http(s)://'
const claimRule = (v: string) =>
  /^[A-Za-z0-9_.:-]*$/.test(v) || 'Nur Buchstaben, Ziffern und „_ . : -“'
const scopesRule = (v: string) => v.split(/\s+/).includes('openid') || 'Muss „openid“ enthalten'
const requiredWhenEnabled = (v: string) =>
  !form.value.enabled || v.trim().length > 0 || 'Pflichtfeld, solange SSO aktiv ist'
const secretRequiredWhenEnabled = (v: string) =>
  !form.value.enabled ||
  Boolean(state.value?.client_secret_set) ||
  v.trim().length > 0 ||
  'Pflichtfeld, solange SSO aktiv ist'

const switchingOff = computed(() => Boolean(state.value?.enabled) && !form.value.enabled)

function apply(value: OidcSettingsResponse) {
  state.value = value
  form.value = {
    enabled: value.enabled ?? false,
    issuer: value.issuer ?? '',
    client_id: value.client_id ?? '',
    scopes: value.scopes ?? '',
    pin_claim: value.pin_claim ?? '',
    admin_claim: value.admin_claim ?? '',
    groups_claim: value.groups_claim ?? '',
    denied_groups: value.denied_groups ?? '',
  }
  newSecret.value = ''
  showSecret.value = false
}

async function load() {
  loading.value = true
  try {
    apply(await api.getOidcSettings())
  } catch (err) {
    toast.error(errorMessage(err, 'SSO-Einstellungen konnten nicht geladen werden'))
  } finally {
    loading.value = false
  }
}

async function testProvider() {
  testing.value = true
  testResult.value = null
  try {
    testResult.value = await api.testOidcProvider({ issuer: form.value.issuer.trim() })
  } catch (err) {
    testResult.value = { ok: false, message: errorMessage(err, 'Prüfung fehlgeschlagen') }
  } finally {
    testing.value = false
  }
}

async function save() {
  const { valid } = (await formRef.value?.validate()) ?? { valid: true }
  if (!valid) return
  saving.value = true
  try {
    const secret = newSecret.value.trim()
    apply(
      await api.updateOidcSettings({
        ...form.value,
        issuer: form.value.issuer.trim(),
        client_id: form.value.client_id.trim(),
        ...(secret ? { client_secret: secret } : {}),
      })
    )
    toast.success('SSO-Einstellungen gespeichert')
    emit('saved')
  } catch (err) {
    toast.error(errorMessage(err, 'Fehler beim Speichern der SSO-Einstellungen'))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <v-card class="mb-4" :loading="loading">
    <v-card-title class="d-flex align-center justify-space-between flex-wrap ga-2">
      <span>Single Sign-on (OIDC)</span>
      <StatusChip
        v-if="state"
        :label="state.active ? 'Aktiv' : 'Inaktiv'"
        :color="state.active ? 'success' : undefined"
        :icon="state.active ? 'mdi-check' : 'mdi-close'"
      />
    </v-card-title>
    <v-form ref="formRef" @submit.prevent="save">
      <v-card-text>
        <p class="mb-4">
          Anmeldung über einen OpenID-Connect-Anbieter (z. B. Authentik, Keycloak). Solange SSO
          aktiv ist, können sich per Passwort nur noch lokale Admins anmelden (Notzugang).
        </p>
        <v-switch
          v-model="form.enabled"
          label="SSO-Anmeldung aktivieren"
          color="primary"
          hide-details
          class="mb-2"
        />
        <v-alert v-if="switchingOff" type="warning" variant="tonal" class="mb-4">
          Über SSO angelegte Konten haben kein Passwort und können sich danach nicht mehr anmelden.
          Kommen die PINs vom Anbieter, werden sie nicht mehr aktualisiert.
        </v-alert>

        <div class="text-title-small mt-4 mb-3">Anbieter</div>
        <v-row>
          <v-col cols="12">
            <v-text-field
              v-model="form.issuer"
              label="Issuer-URL"
              placeholder="https://auth.example.org/application/o/repaircafe/"
              hint="Nicht die Login-Seite: Die Discovery liegt unter <Issuer>/.well-known/openid-configuration"
              persistent-hint
              :rules="[urlRule, requiredWhenEnabled]"
            >
              <template #append>
                <v-btn
                  variant="tonal"
                  prepend-icon="mdi-link-variant"
                  :loading="testing"
                  :disabled="!form.issuer.trim() || urlRule(form.issuer) !== true"
                  @click="testProvider"
                >
                  Verbindung testen
                </v-btn>
              </template>
            </v-text-field>
            <v-alert
              v-if="testResult"
              :type="testResult.ok ? 'success' : 'error'"
              variant="tonal"
              density="compact"
              class="mt-2"
            >
              {{ testResult.message }}
            </v-alert>
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="form.client_id"
              label="Client-ID"
              autocomplete="off"
              :rules="[requiredWhenEnabled]"
            />
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="newSecret"
              label="Client-Secret"
              :type="showSecret ? 'text' : 'password'"
              autocomplete="new-password"
              :placeholder="state?.client_secret_set ? 'gespeichert' : ''"
              persistent-placeholder
              :hint="
                state?.client_secret_set
                  ? 'Leer lassen, um das gespeicherte Secret zu behalten'
                  : 'Wird verschlüsselt gespeichert und nie wieder angezeigt'
              "
              persistent-hint
              :append-inner-icon="showSecret ? 'mdi-eye-off' : 'mdi-eye'"
              :rules="[secretRequiredWhenEnabled]"
              @click:append-inner="showSecret = !showSecret"
            />
          </v-col>
          <v-col cols="12">
            <v-text-field
              :model-value="state?.redirect_uri || 'PUBLIC_URL ist nicht gesetzt'"
              label="Redirect-URI (beim Anbieter eintragen)"
              readonly
              prepend-inner-icon="mdi-lock"
              :error="Boolean(state) && !state?.redirect_uri"
              hint="Ergibt sich aus der Umgebungsvariable PUBLIC_URL"
              persistent-hint
            />
          </v-col>
        </v-row>

        <v-expansion-panels class="mt-6" variant="accordion">
          <v-expansion-panel title="Scopes, Claims und Gruppen">
            <v-expansion-panel-text>
              <v-row>
                <v-col cols="12">
                  <v-text-field
                    v-model="form.scopes"
                    label="Scopes"
                    hint="Durch Leerzeichen getrennt; anbieterspezifische Scopes nur, wenn der Anbieter sie kennt"
                    persistent-hint
                    :rules="[scopesRule]"
                  />
                </v-col>
                <v-col cols="12" sm="4">
                  <v-text-field
                    v-model="form.pin_claim"
                    label="PIN-Claim"
                    hint="Sechsstellige PIN, wenn die PINs vom Anbieter kommen"
                    persistent-hint
                    :rules="[claimRule]"
                  />
                </v-col>
                <v-col cols="12" sm="4">
                  <v-text-field
                    v-model="form.admin_claim"
                    label="Admin-Claim"
                    hint="true = Admin; leer = Admin-Rechte nicht übernehmen"
                    persistent-hint
                    :rules="[claimRule]"
                  />
                </v-col>
                <v-col cols="12" sm="4">
                  <v-text-field
                    v-model="form.groups_claim"
                    label="Gruppen-Claim"
                    hint="Leer = keine Gruppenprüfung"
                    persistent-hint
                    :rules="[claimRule]"
                  />
                </v-col>
                <v-col cols="12">
                  <v-text-field
                    v-model="form.denied_groups"
                    label="Gesperrte Gruppen"
                    placeholder="Kind, Gast"
                    hint="Kommagetrennt, Groß-/Kleinschreibung beachten. Mitglieder dieser Gruppen werden abgewiesen, alle anderen dürfen sich anmelden."
                    persistent-hint
                  />
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>
        </v-expansion-panels>
      </v-card-text>
      <v-card-actions class="px-4 pb-4">
        <v-spacer />
        <v-btn type="submit" color="primary" variant="flat" :loading="saving">Speichern</v-btn>
      </v-card-actions>
    </v-form>
  </v-card>
</template>
