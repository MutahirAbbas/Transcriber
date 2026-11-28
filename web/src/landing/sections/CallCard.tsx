import type { ReactNode, RefObject } from 'react'

import { UploadIcon } from '../../components/Icons'
import { kP, kT, vars } from '../ui'
import { makeWave, WaveBars } from '../wave'

// The sample call's scorecard: label, weight (they sum to 100) and score out of ten.
const CATEGORIES = [
  { label: 'Opening', weight: 15, score: 8 },
  { label: 'Discovery', weight: 20, score: 6 },
  { label: 'Value', weight: 20, score: 8 },
  { label: 'Objections', weight: 20, score: 7 },
  { label: 'Compliance', weight: 15, score: 9 },
  { label: 'Close', weight: 10, score: 8 },
]
/** Worked out the way the product does it: score × weight, halves rounded up. */
export const OVERALL = Math.floor(CATEGORIES.reduce((sum, c) => sum + c.score * c.weight, 0) / 10 + 0.5)

const TRANSCRIPT = [
  { at: '00:04', who: 'Maya', agent: true, text: 'Hi Walt, it’s Maya, calling about the coverage you asked about.' },
  { at: '00:11', who: 'Walt', agent: false, text: 'Sure, I’ve got a few minutes.' },
  { at: '04:10', who: 'Maya', agent: true, text: 'The plan I’d suggest comes to $64 a month.' },
  { at: '11:32', who: 'Walt', agent: false, text: 'Okay. The card number is', card: true },
]

const STATUS = ['Transcribing', 'Transcript ready', `Scored ${OVERALL}`, '1 moment to coach']
const WAVE = makeWave(72, 5)
const COACH_AT = 29.7 // 04:10 of 14:02, in percent

function UploadView({ pctRef }: { pctRef?: RefObject<HTMLSpanElement> }) {
  return (
    <div className="flex h-full flex-col justify-center gap-5">
      <div className="k-rise flex items-center gap-3 rounded-tile border border-dashed border-border bg-faint px-4 py-4" style={kT(0.02, 0.24)}>
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-control bg-surface text-ink">
          <UploadIcon />
        </span>
        <span className="min-w-0">
          <span className="block truncate font-medium">20261021-141502_mreyes.wav</span>
          <span className="tick block text-sm text-muted">14 min 2 s</span>
        </span>
      </div>
      <div className="k-fade" style={kT(0.24, 0.34)}>
        <div className="flex items-baseline justify-between text-md">
          <span>Transcribing locally</span>
          <span ref={pctRef} className="tick text-muted">
            100%
          </span>
        </div>
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-divider">
          <div className="k-scale-x h-full rounded-full bg-ink" style={kT(0.3, 0.8)} />
        </div>
        <p className="m-0 mt-3 text-sm text-muted">Whisper large-v3-turbo. No transcription vendor hears the call.</p>
      </div>
    </div>
  )
}

function TranscriptView() {
  return (
    <div className="flex h-full flex-col justify-center">
      <ul className="m-0 grid list-none gap-3 p-0 md:gap-4">
        {TRANSCRIPT.map((line, i) => (
          <li key={line.at} className="k-rise grid grid-cols-[2.75rem_1fr] gap-x-2 text-md md:grid-cols-[2.75rem_3rem_1fr] md:text-base" style={kT(0.04 + i * 0.13, 0.2 + i * 0.13)}>
            <span className="tick text-muted">{line.at}</span>
            <span className={`hidden md:block ${line.agent ? 'font-medium' : 'text-muted'}`}>{line.who}</span>
            <span>
              <span className={`md:hidden ${line.agent ? 'font-medium' : 'text-muted'}`}>{line.who}: </span>
              {line.text}
              {line.card && (
                <>
                  {' '}
                  <span className="inline-grid align-baseline">
                    <span className="k-fade-out tick col-start-1 row-start-1" style={kT(0.62, 0.74)}>
                      4242 4242 4242 4242
                    </span>
                    <span className="k-fade tick col-start-1 row-start-1 w-fit rounded-tag bg-ink px-1.5 text-surface" style={kT(0.68, 0.8)}>
                      [CARD]
                    </span>
                  </span>
                </>
              )}
            </span>
          </li>
        ))}
      </ul>
      <p className="k-fade m-0 mt-5 border-t border-divider pt-3 text-sm text-muted" style={kT(0.74, 0.86)}>
        Card, bank and Social Security numbers are removed before the transcript is stored or scored.
      </p>
    </div>
  )
}

function ScoreView({ scoreRef }: { scoreRef?: RefObject<HTMLSpanElement> }) {
  return (
    <div className="flex h-full flex-col justify-center gap-3 lg:flex-row lg:items-center lg:gap-8">
      <div className="flex items-center gap-4 lg:flex-col lg:gap-3">
        <div className="relative h-16 w-16 shrink-0 lg:h-[136px] lg:w-[136px]">
          <svg aria-hidden="true" viewBox="0 0 120 120" className="h-full w-full -rotate-90 fill-none">
            <circle cx="60" cy="60" r="52" strokeWidth="8" className="stroke-divider" />
            <circle
              cx="60"
              cy="60"
              r="52"
              strokeWidth="8"
              strokeLinecap="round"
              pathLength={1}
              className="k-ring stroke-ink"
              style={{ ...kT(0.08, 0.63), ...vars({ '--to': OVERALL / 100 }) }}
            />
          </svg>
          <span ref={scoreRef} className="display absolute inset-0 grid place-items-center text-h3 lg:text-stat">
            {OVERALL}
          </span>
        </div>
        <p className="m-0 max-w-[16ch] text-sm text-muted lg:text-center">Out of 100, worked out from your weights</p>
      </div>
      <ul className="m-0 grid list-none gap-1.5 p-0 lg:flex-1 lg:gap-3.5">
        {CATEGORIES.map((c, i) => (
          <li key={c.label} className="grid grid-cols-[5.5rem_1fr_1.25rem] items-center gap-3 text-md lg:grid-cols-[5.5rem_2.25rem_1fr_1.25rem]">
            <span>{c.label}</span>
            <span className="tick hidden text-muted lg:block">{c.weight}%</span>
            <span className="h-1.5 overflow-hidden rounded-full bg-divider">
              <span className="block h-full" style={{ width: `${c.score * 10}%` }}>
                <span className="k-scale-x block h-full rounded-full bg-ink" style={kT(0.1 + i * 0.07, 0.4 + i * 0.07)} />
              </span>
            </span>
            <span className="tick text-right">{c.score}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function CoachView() {
  return (
    <div className="flex h-full flex-col justify-center gap-3">
      <div className="k-rise rounded-tile border border-rust-edge bg-rust-wash p-4" style={kT(0.04, 0.3)}>
        <p className="m-0 flex items-baseline gap-2 text-sm text-rust-ink">
          <span className="tick">04:10</span>
          <span>Coachable moment in Discovery</span>
        </p>
        <p className="m-0 mt-1.5 text-lg font-medium">Ask about budget before you quote</p>
        <p className="m-0 mt-1 text-md text-text-2">Maya quoted $64 a month before asking what Walt could afford.</p>
        <div className="mt-3 border-t border-rust-edge pt-3">
          <p className="m-0 text-sm text-muted">Line to try next time</p>
          <p className="m-0 mt-0.5 text-base">“Before I show you plans, what would feel comfortable each month?”</p>
        </div>
      </div>
      <p className="k-rise m-0 grid grid-cols-[2.75rem_1fr_auto] items-baseline gap-x-2 px-4 text-md" style={kT(0.34, 0.58)}>
        <span className="tick text-muted">08:26</span>
        <span>Acknowledged the price concern before answering it.</span>
        <span className="text-muted">Good</span>
      </p>
    </div>
  )
}

interface CallCardProps {
  /** which of the four views is showing */
  step: number
  /** still mode: draw this one view, finished, with no scroll link */
  only?: number
  scoreRef?: RefObject<HTMLSpanElement>
  pctRef?: RefObject<HTMLSpanElement>
}

/** The sample call as the product shows it. Its motion reads `--p`, the scroll progress of the
 *  section it sits in; each view also gets `--t`, its own quarter of that. */
export function CallCard({ step, only, scoreRef, pctRef }: CallCardProps) {
  const still = only !== undefined
  const views: ReactNode[] = [
    <UploadView key="upload" pctRef={pctRef} />,
    <TranscriptView key="transcript" />,
    <ScoreView key="score" scoreRef={scoreRef} />,
    <CoachView key="coach" />,
  ]
  const played = kP(0.25, 1)

  return (
    <div
      className="w-full max-w-[620px] rounded-card bg-surface text-ink"
      style={still ? vars({ '--p': (only + 1) / views.length }) : undefined}
    >
      <div className="flex items-center justify-between gap-4 px-5 pt-4 md:px-6 md:pt-5">
        <div className="min-w-0">
          <p className="m-0 truncate font-medium">Maya R. with Walt</p>
          <p className="tick m-0 text-sm text-muted">Wed 21 Oct, 14:02</p>
        </div>
        <span className="grid shrink-0 rounded-full bg-pill px-3 py-1 text-sm">
          {STATUS.map((label, i) => (
            <span
              key={label}
              className={`col-start-1 row-start-1 text-center transition-opacity duration-300 ${i === step ? 'opacity-100' : 'opacity-0'}`}
            >
              {label}
            </span>
          ))}
        </span>
      </div>

      <div className="relative mx-5 mt-4 h-12 md:mx-6">
        <div className="k-clip-x absolute inset-0" style={kP(0.07, 0.2)}>
          <WaveBars heights={WAVE} className="h-full w-full stroke-wave [stroke-width:2.5px]" />
        </div>
        <div className="k-clip-x absolute inset-0" style={played}>
          <WaveBars heights={WAVE} className="h-full w-full stroke-ink [stroke-width:2.5px]" />
        </div>
        <span
          className="absolute inset-y-0 w-px bg-rust"
          style={{ ...played, left: 'calc(var(--k, 1) * 100%)', opacity: 'clamp(0, (var(--p, 1) - 0.23) / 0.02, 1)' }}
        />
        <span
          className={`absolute -top-1 h-2 w-2 -translate-x-1/2 rounded-full bg-rust transition-opacity duration-300 ${step === 3 ? 'opacity-100' : 'opacity-0'}`}
          style={{ left: `${COACH_AT}%` }}
        />
      </div>

      <div className="relative mt-4 h-[280px] border-t border-divider md:h-[336px]">
        {views.map((view, i) =>
          still && i !== only ? null : (
            <div
              key={i}
              className={`absolute inset-0 px-5 py-4 transition-opacity duration-300 md:px-6 ${i === step ? 'opacity-100' : 'pointer-events-none opacity-0'}`}
              style={vars({ '--t': still ? 1 : `clamp(0, (var(--p, 1) - ${i / views.length}) * ${views.length}, 1)` })}
            >
              {view}
            </div>
          ),
        )}
      </div>
    </div>
  )
}
