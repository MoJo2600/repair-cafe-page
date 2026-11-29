import { describe, expect, it } from 'vitest'
import * as mdiJs from '@mdi/js'
import { ICONS } from './icons'

// Raw text of all sources (tests and the registry itself excluded)
const sources = import.meta.glob<string>(['../**/*.{vue,ts}', '!../**/*.test.ts', '!./icons.ts'], {
  query: '?raw',
  import: 'default',
  eager: true,
})

// "mdi-..." icon names; not preceded by "/" (import paths like iconsets/mdi-svg)
const ICON_NAME = /(?<![\w/])mdi-[a-z0-9]+(?:-[a-z0-9]+)*/g
const usedNames = new Set(Object.values(sources).flatMap((text) => text.match(ICON_NAME) ?? []))

describe('icon registry', () => {
  it('finds the icons used in the sources', () => {
    expect(usedNames.size).toBeGreaterThan(50)
  })

  it('has every icon name used in src/', () => {
    const missing = [...usedNames].filter((name) => !(name in ICONS)).sort()
    expect(missing).toEqual([])
  })

  it('maps each name to the matching @mdi/js icon', () => {
    for (const [name, path] of Object.entries(ICONS)) {
      const exportName = name.replace(/-([a-z0-9])/g, (_, c: string) => c.toUpperCase())
      expect(path, name).toBe((mdiJs as Record<string, string>)[exportName])
    }
  })
})
