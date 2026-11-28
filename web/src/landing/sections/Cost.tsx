import { useRef, useState, type PointerEvent } from 'react'

import { useReducedMotion, useScrollProgress } from '../motion'
import {
  agentsFor, clampHours, HOURS_STEP, MAX_HOURS, MIN_HOURS, perHour, PRICES_CHECKED, PROVIDERS, usd, yearlyCost,
  type Provider,
} from '../pricing'
import { kP, wrap } from '../ui'

// One colour per provider, wherever it appears. Blue and rust pass the colour-blind checks
// against each other; the local line is the neutral.
const TONE: Record<Provider['id'], { line: string; fill: string }> = {
  local: { line: 'stroke-ink', fill: 'bg-ink' },
  assemblyai: { line: 'stroke-link', fill: 'bg-link' },
  deepgram: { line: 'stroke-rust', fill: 'bg-rust' },
}

const Y_MAX = 35_000
const Y_TICKS = [0, 10_000, 20_000, 30_000]
const X_TICKS = [0, 2_500, 5_000, 7_500, 10_000]
const yPct = (dollars: number) => (dollars / Y_MAX) * 100
const xPct = (hours: number) => (hours / MAX_HOURS) * 100

function Chart({ hours, onHours }: { hours: number; onHours: (h: number) => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const reduced = useReducedMotion()
  useScrollProgress(ref, 'enter', undefined, !reduced)

  const pick = (e: PointerEvent<HTMLDivElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    onHours(clampHours(((e.clientX - box.left) / box.width) * MAX_HOURS))
  }

  return (
    <div ref={ref}>
      <p className="m-0 text-md text-muted">Transcription cost a year, by hours of calls a month</p>
      <div className="mt-5 pl-11 pr-[84px] md:pr-24">
        <div
          className="relative h-[280px] cursor-ew-resize touch-pan-y select-none md:h-[380px]"
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId)
            pick(e)
          }}
          onPointerMove={(e) => {
            if (e.currentTarget.hasPointerCapture(e.pointerId)) pick(e)
          }}
        >
          {Y_TICKS.map((t) => (
            <div key={t} className="absolute inset-x-0 border-t border-divider" style={{ bottom: `${yPct(t)}%` }}>
              <span className="tick absolute right-full -translate-y-1/2 pr-3 text-xs text-muted">
                {t === 0 ? '$0' : `$${t / 1000}k`}
              </span>
            </div>
          ))}

          {/* the three lines, uncovered left to right as the chart scrolls in. The clip is 4px
              taller than the plot so the flat line on the baseline is not cut in half. */}
          <div className="k-clip-x absolute inset-x-0 -inset-y-1" style={kP(0.15, 0.9)}>
            <div className="absolute inset-x-0 inset-y-1">
              <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none" className="h-full w-full overflow-visible fill-none [stroke-width:2px]">
                {PROVIDERS.map((p) => (
                  <line
                    key={p.id}
                    x1="0"
                    y1="100"
                    x2="100"
                    y2={100 - yPct(yearlyCost(p.perHourUsd, MAX_HOURS))}
                    vectorEffect="non-scaling-stroke"
                    strokeLinecap="round"
                    className={TONE[p.id].line}
                  />
                ))}
              </svg>
            </div>
          </div>
          {/* each line is named at its right-hand end, in the margin, where nothing crosses it */}
          {PROVIDERS.map((p) => (
            <span
              key={p.id}
              className="k-fade tick pointer-events-none absolute left-full ml-2.5 -translate-y-1/2 whitespace-nowrap text-sm text-ink"
              style={{ top: `${100 - yPct(yearlyCost(p.perHourUsd, MAX_HOURS))}%`, ...kP(0.8, 1) }}
            >
              {p.name}
            </span>
          ))}

          <div className="absolute inset-y-0 w-px bg-muted" style={{ left: `${xPct(hours)}%` }} />
          {PROVIDERS.map((p) => (
            <span
              key={p.id}
              className={`absolute h-2.5 w-2.5 -translate-x-1/2 translate-y-1/2 rounded-full ring-2 ring-ground ${TONE[p.id].fill}`}
              style={{ left: `${xPct(hours)}%`, bottom: `${yPct(yearlyCost(p.perHourUsd, hours))}%` }}
            />
          ))}
        </div>

        <div className="relative mt-2 h-5">
          {X_TICKS.map((t, i) => (
            <span
              key={t}
              className={`tick absolute text-xs text-muted ${i === 0 ? '' : i === X_TICKS.length - 1 ? '-translate-x-full' : '-translate-x-1/2'}`}
              style={{ left: `${xPct(t)}%` }}
            >
              {t.toLocaleString('en-US')}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

export function Cost() {
  const [hours, setHours] = useState(4_000)

  return (
    <section id="cost" className={`${wrap} py-24 md:py-36`}>
      <div className="grid gap-6 md:grid-cols-12 md:items-end md:gap-10">
        <h2 className="display m-0 text-balance text-title md:col-span-7">Transcription without the per-minute bill.</h2>
        <p className="m-0 max-w-[46ch] text-lede text-muted md:col-span-5">
          Hosted speech-to-text is billed for every hour of audio. A Whisper model running locally is not. Set your own
          call volume to see the difference over a year.
        </p>
      </div>

      <div className="mt-14 grid gap-14 md:mt-20 md:grid-cols-12 md:gap-10">
        <div className="md:col-span-5">
          <label htmlFor="hours" className="block text-md text-muted">
            Hours of calls a month
          </label>
          <output htmlFor="hours" className="display mt-1 block text-title tabular-nums">
            {hours.toLocaleString('en-US')}
          </output>
          <input
            id="hours"
            type="range"
            min={MIN_HOURS}
            max={MAX_HOURS}
            step={HOURS_STEP}
            value={hours}
            onChange={(e) => setHours(clampHours(Number(e.target.value)))}
            aria-valuetext={`${hours.toLocaleString('en-US')} hours a month`}
            className="mt-4 block h-11 w-full cursor-pointer accent-ink"
          />
          <p className="m-0 text-md text-muted">
            About {agentsFor(hours)} {agentsFor(hours) === 1 ? 'agent' : 'agents'} on the phone five hours a day.
          </p>

          <ul className="m-0 mt-10 list-none border-b border-border p-0">
            {PROVIDERS.map((p) => (
              <li key={p.id} className="grid grid-cols-[1fr_auto] items-end gap-x-6 border-t border-border py-5">
                <div className="min-w-0">
                  <p className="m-0 flex items-center gap-2.5 text-lg font-medium">
                    <span className={`h-0.5 w-4 shrink-0 rounded-full ${TONE[p.id].fill}`} />
                    {p.name}
                  </p>
                  <p className="m-0 mt-1 text-md text-muted">{p.detail}</p>
                  <p className="tick m-0 mt-0.5 text-md text-muted">{perHour(p.perHourUsd)} an hour of audio</p>
                </div>
                <p className="m-0 text-right">
                  <span className="display block text-stat tabular-nums">{usd(yearlyCost(p.perHourUsd, hours))}</span>
                  <span className="text-md text-muted">a year</span>
                </p>
              </li>
            ))}
          </ul>
        </div>

        <div className="md:col-span-7 md:pl-6">
          <Chart hours={hours} onHours={setHours} />
        </div>
      </div>

      <p className="m-0 mt-14 max-w-[92ch] text-md text-muted">
        Published pay-as-you-go prices for pre-recorded audio, checked {PRICES_CHECKED}:{' '}
        <a href="https://www.assemblyai.com/pricing" className="underline underline-offset-2">
          AssemblyAI
        </a>{' '}
        at $0.21 an hour plus $0.02 for speaker labels,{' '}
        <a href="https://deepgram.com/pricing" className="underline underline-offset-2">
          Deepgram
        </a>{' '}
        Nova-3 at $0.0043 a minute with speaker labels included. Volume discounts can lower both. The local figure
        leaves out the computer Whisper runs on and its electricity. Scoring is separate and costs the same whichever
        transcriber is used.
      </p>

      <div className="mt-14 grid gap-4 border-t border-ink pt-8 md:grid-cols-12 md:gap-10">
        <h3 className="display m-0 text-h3 md:col-span-5">Would you rather use a hosted transcriber?</h3>
        <p className="m-0 max-w-[52ch] text-lede text-muted md:col-span-6 md:col-start-7">
          Deepgram and AssemblyAI are both built in. A benchmark compares all three on your own recordings: word error
          rate, how many of your product terms each one caught, speed and cost.
        </p>
      </div>
    </section>
  )
}
