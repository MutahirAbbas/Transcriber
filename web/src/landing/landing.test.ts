import { describe, expect, it } from 'vitest'

import { measure } from './motion'
import { agentsFor, clampHours, perHour, PROVIDERS, usd, yearlyCost } from './pricing'

const rate = (id: string) => PROVIDERS.find((p) => p.id === id)!.perHourUsd

describe('cost comparison', () => {
  it('prices a year from the published hourly rate', () => {
    expect(yearlyCost(rate('local'), 2000)).toBe(0)
    expect(yearlyCost(rate('assemblyai'), 2000)).toBe(5520) // (0.21 + 0.02) × 2,000 × 12
    expect(yearlyCost(rate('deepgram'), 2000)).toBe(6192) // 0.0043 × 60 × 2,000 × 12
    expect(yearlyCost(rate('deepgram'), 10000)).toBe(30960)
  })

  it('keeps the slider and a drag on the chart to whole steps inside the range', () => {
    expect(clampHours(2049)).toBe(2000)
    expect(clampHours(-50)).toBe(100)
    expect(clampHours(99999)).toBe(10000)
  })

  it('turns a volume into a head count', () => {
    expect(agentsFor(4000)).toBe(38)
    expect(agentsFor(100)).toBe(1)
  })

  it('formats money', () => {
    expect(usd(61920)).toBe('$61,920')
    expect(perHour(0)).toBe('$0.00')
    expect(perHour(0.23)).toBe('$0.23')
    expect(perHour(0.258)).toBe('$0.258')
  })
})

describe('scroll progress', () => {
  const viewport = 800

  it('follows a pinned section from its top reaching the screen to its bottom leaving', () => {
    const height = 4 * viewport
    expect(measure('through', { top: 300, height }, viewport)).toBe(0)
    expect(measure('through', { top: 0, height }, viewport)).toBe(0)
    expect(measure('through', { top: -1200, height }, viewport)).toBe(0.5)
    expect(measure('through', { top: -2400, height }, viewport)).toBe(1)
    expect(measure('through', { top: -3000, height }, viewport)).toBe(1)
  })

  it('counts a section no taller than the screen as finished', () => {
    expect(measure('through', { top: 0, height: 600 }, viewport)).toBe(1)
  })

  it('follows an element coming in from the bottom of the screen', () => {
    expect(measure('enter', { top: 800, height: 400 }, viewport)).toBe(0)
    expect(measure('enter', { top: 520, height: 400 }, viewport)).toBe(0.5)
    expect(measure('enter', { top: 100, height: 400 }, viewport)).toBe(1)
  })
})
