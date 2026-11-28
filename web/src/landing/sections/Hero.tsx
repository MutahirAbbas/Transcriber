import { ctaInk, ctaQuiet, vars, wrap } from '../ui'
import { makeWave, WaveBars } from '../wave'
import { Restricted } from './Restricted'

// The sample call the page keeps coming back to: 14 minutes 2 seconds.
const PHASES = [
  { label: 'Opening', share: 14 },
  { label: 'Discovery', share: 19 },
  { label: 'Value', share: 16 },
  { label: 'Application', share: 19 },
  { label: 'Objections', share: 19 },
  { label: 'Close', share: 13 },
]

type Kind = 'Good' | 'Coach' | 'Flag'
// `high` lifts a label onto the upper tier, so two close together never share a line
const MOMENTS: { at: string; x: number; kind: Kind; text: string; high?: boolean }[] = [
  { at: '02:35', x: 18.4, kind: 'Good', text: 'Named the plan type in plain words', high: true },
  { at: '04:10', x: 29.7, kind: 'Coach', text: 'Quoted before asking about budget' },
  { at: '11:20', x: 80.8, kind: 'Flag', text: 'Approval promised before underwriting', high: true },
]
const DOT: Record<Kind, string> = {
  Good: 'bg-ink',
  Coach: 'border-2 border-rust',
  Flag: 'bg-rust',
}

const WIDE = makeWave(150, 11)
const NARROW = makeWave(64, 11)
const WAVE_HEIGHT = 'h-[132px] md:h-[220px]'

function Track({ played = false }: { played?: boolean }) {
  const stroke = played ? 'stroke-ink' : 'stroke-wave'
  return (
    <>
      <div className={WAVE_HEIGHT}>
        <WaveBars heights={NARROW} grow={!played} className={`md:hidden h-full w-full [stroke-width:2.5px] ${stroke}`} />
        <WaveBars heights={WIDE} grow={!played} className={`hidden md:block h-full w-full [stroke-width:3px] ${stroke}`} />
      </div>
      <div className="mt-5 flex gap-1">
        {PHASES.map((p) => (
          <span key={p.label} style={{ flex: p.share }} className={`h-1 rounded-full ${played ? 'bg-ink' : 'bg-border'}`} />
        ))}
      </div>
    </>
  )
}

function MomentLabel({ kind, at }: { kind: Kind; at: string }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-muted">
      <span className={`h-2 w-2 shrink-0 rounded-full ${DOT[kind]}`} />
      <span className="font-medium text-ink">{kind}</span>
      <span className="tick">{at}</span>
    </span>
  )
}

export function Hero() {
  return (
    <header className="overflow-x-clip pb-20 md:pb-28">
      <div className={`${wrap} pt-28 md:pt-40`}>
        <h1 className="display lp-rise m-0 max-w-[20ch] text-balance text-hero">Know what happened on every sales call.</h1>
        <div className="lp-rise mt-8 flex flex-col gap-7 md:mt-10 md:flex-row md:items-end md:justify-between md:gap-10" style={vars({ '--d': '160ms' })}>
          <p className="m-0 max-w-[48ch] text-lede text-muted">
            Call Analyzer transcribes each recording, scores it against your own scorecard and marks the moments
            worth coaching, down to the second.
          </p>
          <div className="shrink-0">
            <div className="flex flex-wrap gap-3">
              <a href="/login" className={ctaInk}>
                Sign in
              </a>
              <a href="#how" className={ctaQuiet}>
                See how it works
              </a>
            </div>
            <Restricted className="mt-3 text-muted" />
          </div>
        </div>
      </div>

      <figure className={`${wrap} m-0 mt-14 md:mt-20`}>
        {/* three findings, standing on the bar where each one happened */}
        <div className="relative hidden h-[136px] lg:block">
          {MOMENTS.map((m, i) => {
            const fromRight = m.x > 60
            return (
              <div
                key={m.at}
                className={`lp-rise absolute bottom-0 ${m.high ? 'pb-[76px]' : 'pb-4'} ${fromRight ? 'border-r border-muted pr-3 text-right' : 'border-l border-muted pl-3'}`}
                style={{
                  ...(fromRight ? { right: `${100 - m.x}%` } : { left: `${m.x}%` }),
                  ...vars({ '--d': `${1500 + i * 140}ms` }),
                }}
              >
                <MomentLabel kind={m.kind} at={m.at} />
                <p className="m-0 mt-1 whitespace-nowrap text-base text-ink">{m.text}</p>
              </div>
            )
          })}
        </div>

        <div className="relative">
          <Track />
          <div className="hero-played absolute inset-0">
            <Track played />
          </div>
          <div className={`hero-playhead pointer-events-none absolute inset-x-0 top-0 ${WAVE_HEIGHT}`}>
            <span className="absolute inset-y-0 left-0 w-px bg-rust" />
          </div>
          {MOMENTS.map((m, i) => (
            <span
              key={m.at}
              className="lp-rise absolute top-0 hidden h-[110px] w-px bg-muted lg:block"
              style={{ left: `calc(${m.x}% - ${m.x > 60 ? 1 : 0}px)`, ...vars({ '--d': `${1500 + i * 140}ms` }) }}
            />
          ))}
        </div>

        <div className="mt-2 flex gap-1">
          {PHASES.map((p) => (
            <span key={p.label} style={{ flex: p.share }} className="tick min-w-0 truncate text-xs text-muted">
              {p.label}
            </span>
          ))}
        </div>

        <ul className="m-0 mt-8 grid list-none gap-3 p-0 md:grid-cols-3 md:gap-6 lg:hidden">
          {MOMENTS.map((m) => (
            <li key={m.at}>
              <MomentLabel kind={m.kind} at={m.at} />
              <p className="m-0 mt-0.5 text-base">{m.text}</p>
            </li>
          ))}
        </ul>

        <figcaption className="mt-8 flex items-baseline justify-between gap-6 border-t border-border pt-4 text-md text-muted">
          <span>One 14-minute sales call, the way Call Analyzer reads it.</span>
          <span className="tick shrink-0">14:02</span>
        </figcaption>
      </figure>
    </header>
  )
}
