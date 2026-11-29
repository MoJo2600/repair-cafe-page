import 'vuetify/styles'
import { createVuetify } from 'vuetify'
import { aliases, mdi } from 'vuetify/iconsets/mdi'
import { de } from 'vuetify/locale'
import '@mdi/font/css/materialdesignicons.css'
import { appDefaults, appThemes } from './theme'

export default createVuetify({
  // Built-in texts (table paging, "no data", pickers, ...) in German
  locale: { locale: 'de', fallback: 'en', messages: { de } },
  // Components and directives are imported per use by vite-plugin-vuetify
  // (autoImport in vite.config.ts), so only what the templates use is bundled.
  defaults: appDefaults,
  icons: {
    defaultSet: 'mdi',
    aliases,
    sets: {
      mdi,
    },
  },
  theme: {
    defaultTheme: 'light',
    themes: appThemes,
  },
})
