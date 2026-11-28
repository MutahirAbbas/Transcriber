// What an hour of pre-recorded audio costs to transcribe with speaker labels, from each
// vendor's published pay-as-you-go price list. Re-check both pages before changing the date.
export const PRICES_CHECKED = '29 November 2026'

export interface Provider {
  id: 'local' | 'assemblyai' | 'deepgram'
  name: string
  detail: string
  perHourUsd: number
  source?: string
}

export const PROVIDERS: Provider[] = [
  {
    id: 'local',
    name: 'Call Analyzer',
    detail: 'Whisper large-v3-turbo, run locally',
    perHourUsd: 0,
  },
  {
    id: 'assemblyai',
    name: 'AssemblyAI',
    detail: 'AssemblyAI-STT-3.7 with speaker labels',
    perHourUsd: 0.23, // $0.21 an hour + $0.02 an hour for speaker labels
    source: 'https://www.assemblyai.com/pricing',
  },
  {
    id: 'deepgram',
    name: 'Deepgram',
    detail: 'Nova-3, speaker labels included',
    perHourUsd: 0.258, // $0.0043 a minute
    source: 'https://deepgram.com/pricing',
  },
]

export const MIN_HOURS = 100
export const MAX_HOURS = 10_000
export const HOURS_STEP = 100

export const clampHours = (hours: number) =>
  Math.min(MAX_HOURS, Math.max(MIN_HOURS, Math.round(hours / HOURS_STEP) * HOURS_STEP))

/** Whole dollars for a year at this many hours of calls a month. */
export const yearlyCost = (perHourUsd: number, hoursPerMonth: number) => Math.round(perHourUsd * hoursPerMonth * 12)

/** How many agents that volume is, at 5 hours on the phone a day, 21 working days a month. */
export const agentsFor = (hoursPerMonth: number) => Math.max(1, Math.round(hoursPerMonth / (5 * 21)))

export const usd = (n: number) => `$${n.toLocaleString('en-US')}`
/** Cents where that is exact, a tenth of a cent where the rate needs it ($0.258). */
export const perHour = (n: number) => `$${n.toFixed(Math.abs(n * 100 - Math.round(n * 100)) < 1e-9 ? 2 : 3)}`
