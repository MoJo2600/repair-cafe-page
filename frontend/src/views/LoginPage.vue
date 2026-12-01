<script setup lang="ts">
import { api } from '@/api/client'
import type { AuthConfigResponse } from '@/api/types'
import { useAuthStore } from '@/stores/authStore'
import { errorMessage as getErrorMessage } from '@/utils/errors'
import { redirectTarget } from '@/utils/redirect'
import { computed, onMounted, shallowRef } from 'vue'
import type { VForm } from 'vuetify/components'
import { useRoute, useRouter } from 'vue-router'

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()

const formRef = shallowRef<InstanceType<typeof VForm> | null>(null)
const username = shallowRef('')
const password = shallowRef('')
const showPassword = shallowRef(false)
const authConfig = shallowRef<AuthConfigResponse | null>(null)
const configLoading = shallowRef(true)
const configError = shallowRef('')

// Error codes set by the backend's SSO callback (/login?error=...)
const SSO_ERRORS: Record<string, string> = {
  forbidden: 'Dein SSO-Konto hat keinen Zugriff auf diese Anwendung.',
  disabled: 'Dein Konto wurde deaktiviert. Bitte wende dich an einen Admin.',
  account_conflict:
    'Deine E-Mail-Adresse ist bereits einem lokalen Admin-Konto zugeordnet. Bitte wende dich an einen Admin.',
  sso_failed: 'Die SSO-Anmeldung ist fehlgeschlagen. Bitte erneut versuchen.',
  sso_unavailable: 'Die SSO-Anmeldung ist derzeit nicht verfügbar.',
  pin_locked: 'Zu viele falsche PINs. Bitte erneut anmelden.',
}
const errorCode = route.query.error as string | undefined
const errorMessage = shallowRef(errorCode ? (SSO_ERRORS[errorCode] ?? SSO_ERRORS.sso_failed) : '')

const oidcEnabled = computed(() => authConfig.value?.oidc_enabled ?? false)
const registrationEnabled = computed(
  () => authConfig.value?.registration_enabled === true && !authConfig.value.oidc_enabled
)
const loginTarget = computed(() => redirectTarget(route.query))
const ssoUrl = computed(() => `/api/auth/oidc/login?next=${encodeURIComponent(loginTarget.value)}`)

const required = (value: string) => !!value || 'Pflichtfeld'

async function loadAuthConfig() {
  configLoading.value = true
  configError.value = ''
  try {
    authConfig.value = await api.authConfig()
  } catch (err) {
    authConfig.value = null
    configError.value = getErrorMessage(err, 'Anmeldekonfiguration konnte nicht geladen werden.')
  } finally {
    configLoading.value = false
  }
}

async function submit() {
  const form = formRef.value
  if (form) {
    const { valid } = await form.validate()
    if (!valid) return
  }

  errorMessage.value = ''
  const result = await authStore.login(username.value, password.value)

  if (result.success) {
    await router.push(loginTarget.value)
  } else {
    errorMessage.value = result.error ?? 'Anmeldung fehlgeschlagen'
    password.value = ''
  }
}

onMounted(loadAuthConfig)
</script>

<template>
  <section class="login-page bg-surface-variant d-flex align-center">
    <v-container fluid>
      <v-row class="align-center justify-center">
        <v-col cols="12" sm="8" md="5" lg="4">
          <v-card elevation="4" rounded="lg">
            <v-card-title class="text-headline-small pa-6 pb-2">
              <v-icon class="mr-2" color="primary" aria-hidden="true">mdi-wrench</v-icon>
              RepairCafe
            </v-card-title>
            <v-card-subtitle class="px-6 pb-4"> Bitte anmelden um fortzufahren </v-card-subtitle>

            <v-progress-linear
              v-if="configLoading"
              indeterminate
              color="primary"
              aria-label="Anmeldekonfiguration laden"
            />

            <v-card-text v-else class="px-6 pt-0">
              <v-alert
                v-if="errorMessage"
                type="error"
                variant="tonal"
                class="mb-4"
                density="compact"
                role="alert"
              >
                {{ errorMessage }}
              </v-alert>
              <v-alert
                v-if="configError"
                type="warning"
                variant="tonal"
                class="mb-4"
                density="compact"
                role="alert"
              >
                {{ configError }}
              </v-alert>

              <template v-if="oidcEnabled">
                <v-btn
                  color="primary"
                  block
                  size="large"
                  prepend-icon="mdi-account-key"
                  :href="ssoUrl"
                >
                  Mit SSO anmelden
                </v-btn>

                <v-expansion-panels class="mt-6" variant="accordion">
                  <v-expansion-panel title="Admin-Anmeldung (lokal)">
                    <v-expansion-panel-text>
                      <v-form ref="formRef" @submit.prevent="submit">
                        <v-text-field
                          v-model="username"
                          label="Benutzername"
                          prepend-inner-icon="mdi-account"
                          autocomplete="username"
                          :rules="[required]"
                          class="mb-3"
                        />
                        <v-text-field
                          v-model="password"
                          label="Passwort"
                          prepend-inner-icon="mdi-lock"
                          :type="showPassword ? 'text' : 'password'"
                          :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
                          autocomplete="current-password"
                          :rules="[required]"
                          @click:append-inner="showPassword = !showPassword"
                        />
                        <v-btn
                          type="submit"
                          variant="tonal"
                          block
                          :loading="authStore.loading"
                          class="mt-2"
                        >
                          Anmelden
                        </v-btn>
                      </v-form>
                    </v-expansion-panel-text>
                  </v-expansion-panel>
                </v-expansion-panels>
              </template>

              <v-form v-else ref="formRef" @submit.prevent="submit">
                <v-text-field
                  v-model="username"
                  label="Benutzername"
                  prepend-inner-icon="mdi-account"
                  autocomplete="username"
                  :rules="[required]"
                  class="mb-3"
                  autofocus
                />
                <v-text-field
                  v-model="password"
                  label="Passwort"
                  prepend-inner-icon="mdi-lock"
                  :type="showPassword ? 'text' : 'password'"
                  :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
                  autocomplete="current-password"
                  :rules="[required]"
                  @click:append-inner="showPassword = !showPassword"
                />
                <v-btn
                  type="submit"
                  color="primary"
                  block
                  size="large"
                  :loading="authStore.loading"
                  class="mt-2"
                >
                  Anmelden
                </v-btn>
              </v-form>

              <v-btn
                v-if="registrationEnabled"
                :to="{ name: 'Register' }"
                variant="text"
                block
                prepend-icon="mdi-account-plus"
                class="mt-3"
              >
                Benutzerkonto registrieren
              </v-btn>
            </v-card-text>
          </v-card>
        </v-col>
      </v-row>
    </v-container>
  </section>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  min-height: 100dvh;
}
</style>
