<script setup lang="ts">
import { api } from '@/api/client'
import type { AuthConfigResponse, RegistrationRequest } from '@/api/types'
import { errorMessage as getErrorMessage } from '@/utils/errors'
import { computed, onMounted, reactive, shallowRef } from 'vue'
import type { VForm } from 'vuetify/components'

type RegistrationForm = RegistrationRequest & {
  passwordConfirmation: string
}

const formRef = shallowRef<InstanceType<typeof VForm> | null>(null)
const authConfig = shallowRef<AuthConfigResponse | null>(null)
const configLoading = shallowRef(true)
const configError = shallowRef('')
const submitError = shallowRef('')
const submitting = shallowRef(false)
const registered = shallowRef(false)
const showPassword = shallowRef(false)

const form = reactive<RegistrationForm>({
  username: '',
  vorname: '',
  nachname: '',
  email: '',
  password: '',
  passwordConfirmation: '',
})

const registrationEnabled = computed(
  () => authConfig.value?.registration_enabled === true && !authConfig.value.oidc_enabled
)
const required = (value: string) => !!value?.trim() || 'Pflichtfeld'
const validEmail = (value: string) => /.+@.+\..+/.test(value) || 'Gültige E-Mail erforderlich'
const minLength8 = (value: string) => value.length >= 8 || 'Mindestens 8 Zeichen'
const passwordsMatch = (value: string) =>
  value === form.password || 'Passwörter stimmen nicht überein'

async function loadAuthConfig() {
  configLoading.value = true
  configError.value = ''
  try {
    authConfig.value = await api.authConfig()
  } catch (err) {
    authConfig.value = null
    configError.value = getErrorMessage(
      err,
      'Registrierungskonfiguration konnte nicht geladen werden.'
    )
  } finally {
    configLoading.value = false
  }
}

async function submit() {
  const { valid } = (await formRef.value?.validate()) ?? { valid: false }
  if (!valid || submitting.value) return

  submitting.value = true
  submitError.value = ''
  try {
    await api.register({
      username: form.username,
      vorname: form.vorname,
      nachname: form.nachname,
      email: form.email,
      password: form.password,
    })
    registered.value = true
  } catch (err) {
    submitError.value = getErrorMessage(err, 'Registrierung fehlgeschlagen')
  } finally {
    submitting.value = false
  }
}

onMounted(loadAuthConfig)
</script>

<template>
  <section class="registration-page bg-surface-variant d-flex align-center">
    <v-container fluid>
      <v-row class="align-center justify-center">
        <v-col cols="12" sm="9" md="7" lg="5" xl="4">
          <v-card elevation="4" rounded="lg">
            <v-card-title class="text-headline-small pa-6 pb-2">
              <v-icon class="mr-2" color="primary" aria-hidden="true">mdi-account-plus</v-icon>
              RepairCafe
            </v-card-title>
            <v-card-subtitle class="px-6 pb-4"> Benutzerkonto registrieren </v-card-subtitle>

            <v-progress-linear
              v-if="configLoading"
              indeterminate
              color="primary"
              aria-label="Registrierungskonfiguration laden"
            />

            <v-card-text v-else class="px-6 pt-0">
              <template v-if="registered">
                <v-alert
                  type="success"
                  variant="tonal"
                  class="mb-5"
                  icon="mdi-check-circle"
                  role="status"
                >
                  Deine Registrierung wurde aufgenommen. Ein Administrator muss das Konto freigeben,
                  bevor du dich anmelden kannst.
                </v-alert>
                <v-btn :to="{ name: 'Login' }" color="primary" block size="large">
                  Zur Anmeldung
                </v-btn>
              </template>

              <template v-else-if="registrationEnabled">
                <v-alert
                  v-if="submitError"
                  type="error"
                  variant="tonal"
                  density="compact"
                  class="mb-4"
                  role="alert"
                >
                  {{ submitError }}
                </v-alert>

                <v-form ref="formRef" @submit.prevent="submit">
                  <v-text-field
                    v-model="form.username"
                    label="Benutzername *"
                    prepend-inner-icon="mdi-account"
                    autocomplete="username"
                    :rules="[required]"
                    class="mb-2"
                    autofocus
                  />
                  <v-row density="compact">
                    <v-col cols="12" sm="6">
                      <v-text-field
                        v-model="form.vorname"
                        label="Vorname *"
                        autocomplete="given-name"
                        :rules="[required]"
                      />
                    </v-col>
                    <v-col cols="12" sm="6">
                      <v-text-field
                        v-model="form.nachname"
                        label="Nachname *"
                        autocomplete="family-name"
                        :rules="[required]"
                      />
                    </v-col>
                  </v-row>
                  <v-text-field
                    v-model="form.email"
                    label="E-Mail *"
                    prepend-inner-icon="mdi-email"
                    type="email"
                    autocomplete="email"
                    :rules="[required, validEmail]"
                    class="mb-2"
                  />
                  <v-text-field
                    v-model="form.password"
                    label="Passwort *"
                    prepend-inner-icon="mdi-lock"
                    :type="showPassword ? 'text' : 'password'"
                    :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
                    autocomplete="new-password"
                    :rules="[required, minLength8]"
                    @click:append-inner="showPassword = !showPassword"
                  />
                  <v-text-field
                    v-model="form.passwordConfirmation"
                    label="Passwort bestätigen *"
                    prepend-inner-icon="mdi-lock"
                    :type="showPassword ? 'text' : 'password'"
                    autocomplete="new-password"
                    :rules="[required, passwordsMatch]"
                  />
                  <v-btn
                    type="submit"
                    color="primary"
                    block
                    size="large"
                    class="mt-2"
                    :loading="submitting"
                  >
                    Registrieren
                  </v-btn>
                </v-form>
                <v-btn :to="{ name: 'Login' }" variant="text" block class="mt-3">
                  Bereits registriert? Zur Anmeldung
                </v-btn>
              </template>

              <template v-else>
                <v-alert type="info" variant="tonal" class="mb-5" role="alert">
                  <template v-if="authConfig?.oidc_enabled">
                    Eine Selbstregistrierung ist nicht verfügbar. Verwende für dein Konto die
                    Anmeldung über den Identitätsanbieter.
                  </template>
                  <template v-else-if="configError">{{ configError }}</template>
                  <template v-else>
                    Die Registrierung ist derzeit deaktiviert. Bitte wende dich an eine
                    verantwortliche Person.
                  </template>
                </v-alert>
                <v-btn :to="{ name: 'Login' }" color="primary" block size="large">
                  Zur Anmeldung
                </v-btn>
              </template>
            </v-card-text>
          </v-card>
        </v-col>
      </v-row>
    </v-container>
  </section>
</template>

<style scoped>
.registration-page {
  min-height: 100vh;
  min-height: 100dvh;
}
</style>
