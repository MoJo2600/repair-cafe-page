import type { ThemeDefinition, VuetifyOptions } from 'vuetify'

/**
 * Application theme tokens and component defaults.
 *
 * Deployments can customize the visual identity here without changing components
 * or exposing appearance settings in the UI.
 */
export const appThemes: Record<'light' | 'dark', ThemeDefinition> = {
  light: {
    variables: {
      'border-color': '229, 234, 239',
      'border-opacity': 0.85,
    },
    colors: {
      primary: '#3F6FE8',
      secondary: '#49BEFF',
      accent: '#82B1FF',
      background: '#F6F8FC',
      surface: '#FFFFFF',
      'surface-light': '#F2F6FA',
      'on-background': '#2A3547',
      'on-surface': '#2A3547',
      'media-background': '#000000',
      'signature-ink': '#111111',
      error: '#E85A5A',
      info: '#539BFF',
      success: '#4CAF50',
      warning: '#E9A23B',
      'status-open': '#EF8A00',
      'status-in-progress': '#1E88E5',
      'status-repaired': '#2E9D4F',
      'status-not-repaired': '#D93A35',
    },
  },
  dark: {
    dark: true,
    variables: {
      'border-color': '62, 75, 92',
      'border-opacity': 0.7,
    },
    colors: {
      primary: '#7C9FFF',
      secondary: '#49BEFF',
      accent: '#FF4081',
      background: '#111827',
      surface: '#1B2433',
      'surface-light': '#243044',
      'on-background': '#E6EDF7',
      'on-surface': '#E6EDF7',
      'media-background': '#000000',
      'signature-ink': '#111111',
      error: '#FF7B7B',
      info: '#70B0FF',
      success: '#4CAF50',
      warning: '#FFB74D',
      'status-open': '#FFA726',
      'status-in-progress': '#64B5F6',
      'status-repaired': '#66BB6A',
      'status-not-repaired': '#EF5350',
    },
  },
}

export const appDefaults: VuetifyOptions['defaults'] = {
  VAppBar: {
    elevation: 0,
  },
  VBtn: {
    rounded: 'lg',
  },
  VCard: {
    rounded: 'lg',
    elevation: 1,
  },
  VNavigationDrawer: {
    elevation: 0,
  },
  VAutocomplete: {
    variant: 'outlined',
    density: 'comfortable',
    rounded: 'lg',
  },
  VCombobox: {
    variant: 'outlined',
    density: 'comfortable',
    rounded: 'lg',
  },
  VDateInput: {
    variant: 'outlined',
    density: 'comfortable',
    rounded: 'lg',
  },
  VFileInput: {
    variant: 'outlined',
    density: 'comfortable',
    rounded: 'lg',
  },
  VFileUpload: {
    rounded: 'lg',
    density: 'compact',
  },
  VSelect: {
    variant: 'outlined',
    density: 'comfortable',
    rounded: 'lg',
  },
  VTextarea: {
    variant: 'outlined',
    density: 'comfortable',
    rounded: 'lg',
  },
  VTextField: {
    variant: 'outlined',
    density: 'comfortable',
    rounded: 'lg',
  },
}
