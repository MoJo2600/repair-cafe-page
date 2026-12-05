import { describe, expect, it } from 'vitest'
import { portraitCropRect } from './files'

describe('portraitCropRect', () => {
  it('center-crops a landscape frame to 3:4', () => {
    expect(portraitCropRect(1920, 1080)).toEqual({
      x: 555,
      y: 0,
      width: 810,
      height: 1080,
    })
  })

  it('preserves an already portrait frame', () => {
    expect(portraitCropRect(1080, 1440)).toEqual({
      x: 0,
      y: 0,
      width: 1080,
      height: 1440,
    })
  })

  it('center-crops a taller-than-portrait frame', () => {
    expect(portraitCropRect(1080, 1920)).toEqual({
      x: 0,
      y: 240,
      width: 1080,
      height: 1440,
    })
  })
})
