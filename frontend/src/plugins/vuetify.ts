import 'vuetify/styles'
import { h } from 'vue'
import { createVuetify, type IconProps, type IconSet } from 'vuetify'
import { aliases, mdi as mdiSvg } from 'vuetify/iconsets/mdi-svg'
import { de } from 'vuetify/locale'
import { ICONS } from './icons'
import { appDefaults, appThemes } from './theme'

/**
 * "mdi-plus" etc. as SVG from the icon registry (icons.ts) instead of the full
 * MDI web font. Vuetify's own icons ($close, $expand, ...) come from the
 * aliases of Vuetify's SVG iconset.
 */
const mdi: IconSet = {
  component: (props: IconProps) => {
    let icon = props.icon
    if (typeof icon === 'string' && icon.startsWith('mdi-')) {
      if (!ICONS[icon] && import.meta.env.DEV) {
        console.warn(`Icon "${icon}" is missing in src/plugins/icons.ts`)
      }
      icon = ICONS[icon] ?? ''
    }
    return h(mdiSvg.component, { ...props, icon })
  },
}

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
