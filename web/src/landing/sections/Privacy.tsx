import { useRef, type ReactNode } from 'react'

import { useInView, useReducedMotion, useScrollProgress } from '../motion'
import { kP, vars, wrap } from '../ui'

const glyph = 'h-7 w-7 fill-none stroke-ink [stroke-width:1.8] [stroke-linecap:round] [stroke-linejoin:round]'

/** A recording: five bars moving like a level meter. */
const RecordingGlyph = () => (
  <svg aria-hidden="true" viewBox="0 0 28 28" className={glyph}>
    {[8, 16, 22, 12, 18].map((h, i) => (
      <path key={i} d={`M${4 + i * 5} ${14 - h / 2}v${h}`} className="g g-bounce" style={vars({ '--d': `${i * -310}ms`, '--dur': '1.5s' })} />
    ))}
  </svg>
)

/** The model: a chip, with lines of text being written inside it. */
const ModelGlyph = () => (
  <svg aria-hidden="true" viewBox="0 0 28 28" className={glyph}>
    <rect x="5" y="5" width="18" height="18" rx="4" />
    <path d="M10 2v3M14 2v3M18 2v3M10 23v3M14 23v3M18 23v3M2 10h3M2 18h3M23 10h3M23 18h3" className="stroke-muted" />
    <path d="M9.5 11h9" className="g g-type" style={vars({ '--dur': '2.6s' })} />
    <path d="M9.5 14.5h6" className="g g-type" style={vars({ '--dur': '2.6s', '--d': '300ms' })} />
    <path d="M9.5 18h8" className="g g-type" style={vars({ '--dur': '2.6s', '--d': '600ms' })} />
  </svg>
)

/** Redaction: a line of the transcript being covered over. */
const RedactGlyph = () => (
  <svg aria-hidden="true" viewBox="0 0 28 28" className={glyph}>
    <path d="M4 7h20M4 14h5M4 21h14" />
    <path d="M12 14h12" className="stroke-wave" />
    <rect x="11.5" y="11" width="13" height="6" rx="1.5" className="g g-cover fill-ink stroke-none" style={vars({ '--dur': '3.2s' })} />
  </svg>
)

/** Scoring: the ring, with the weighted bars inside. */
const ScoreGlyph = () => (
  <svg aria-hidden="true" viewBox="0 0 28 28" className={glyph}>
    <circle cx="14" cy="14" r="11" className="stroke-divider" />
    <path d="M14 3a11 11 0 1 1-10.4 7.4" />
    <path d="M10 17v-3M14 17v-7M18 17v-5" />
  </svg>
)

function Node({ icon, title, children, window: [from, to] }: { icon: ReactNode; title: string; children: ReactNode; window: [number, number] }) {
  return (
    <div className="k-rise grid grid-cols-[3rem_1fr] items-start gap-4" style={kP(from, to)}>
      <span className="grid h-12 w-12 place-items-center rounded-tile bg-ground">{icon}</span>
      <div>
        <p className="m-0 text-lg font-medium">{title}</p>
        <p className="m-0 mt-0.5 text-base text-muted">{children}</p>
      </div>
    </div>
  )
}

/** The link between two nodes: dashes running downward while the diagram is on screen. */
function Flow({ label, at }: { label?: string; at: number }) {
  return (
    <div className="k-fade grid grid-cols-[3rem_1fr] items-center gap-4" style={kP(at, at + 0.12)}>
      <svg aria-hidden="true" viewBox="0 0 48 36" className="h-9 w-12 fill-none stroke-ink [stroke-width:1.5]">
        <path d="M24 0v36" strokeDasharray="3 5" className="g g-flow" style={vars({ '--dur': '0.9s' })} />
      </svg>
      {label && <span className="text-md font-medium">{label}</span>}
    </div>
  )
}

export function Privacy() {
  const ref = useRef<HTMLDivElement>(null)
  const reduced = useReducedMotion()
  const live = useInView(ref)
  useScrollProgress(ref, 'enter', undefined, !reduced)

  return (
    <section id="privacy" className="bg-surface">
      <div className={`${wrap} grid gap-14 py-24 md:grid-cols-2 md:gap-20 md:py-36`}>
        <div>
          <h2 className="display m-0 max-w-[16ch] text-balance text-title">No transcription vendor hears the call.</h2>
          <p className="m-0 mt-7 max-w-[50ch] text-lede text-muted">
            Transcription runs on Whisper large-v3-turbo, deployed locally. The recording is never sent to an outside
            speech-to-text service, and no per-minute meter is running while it plays.
          </p>
          <p className="m-0 mt-5 max-w-[50ch] text-lede text-muted">
            Before a transcript is stored or scored, card, bank, Social Security and Medicare numbers, phone numbers,
            dates of birth and email addresses are taken out. Scoring is done by Claude, which is only ever given that
            redacted text.
          </p>
        </div>

        <div ref={ref} className={live ? 'is-live' : undefined}>
          <div className="relative rounded-card border border-dashed border-muted px-5 pb-6 pt-8 md:px-7">
            <span className="absolute -top-3 left-4 bg-surface px-2 text-md font-medium">Runs locally</span>
            <Node icon={<RecordingGlyph />} title="The recording" window={[0.1, 0.34]}>
              Audio in, as it came off the dialer.
            </Node>
            <Flow at={0.26} />
            <Node icon={<ModelGlyph />} title="Whisper large-v3-turbo" window={[0.3, 0.54]}>
              Turns speech into a timestamped transcript and separates the two speakers.
            </Node>
            <Flow at={0.46} />
            <Node icon={<RedactGlyph />} title="Redaction" window={[0.5, 0.74]}>
              Account numbers, identifiers and contact details are replaced with labels.
            </Node>
          </div>
          <div className="px-5 md:px-7">
            <Flow at={0.66} label="Redacted text only" />
            <Node icon={<ScoreGlyph />} title="Scoring" window={[0.7, 0.94]}>
              Claude reads the redacted transcript against your scorecard. It never receives audio.
            </Node>
          </div>
        </div>
      </div>
    </section>
  )
}
