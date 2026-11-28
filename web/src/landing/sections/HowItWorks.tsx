import { useRef, useState } from 'react'

import { clamp01, useMedia, useScrollProgress } from '../motion'
import { kP, wrap } from '../ui'
import { CallCard, OVERALL } from './CallCard'
import { DARK_UNDER_NAV } from './FloatingNav'

const STEPS = [
  {
    title: 'Upload the recording',
    body: 'Drop in one call or a whole day of them. Whisper transcribes each one locally, one after another.',
  },
  {
    title: 'Read who said what',
    body: 'Agent and customer are told apart and every line is timestamped. Card, bank and Social Security numbers come out before anything is stored.',
  },
  {
    title: 'See the score, category by category',
    body: 'Each call is graded against your scorecard, from the opening to the close. The total is worked out from your weights.',
  },
  {
    title: 'Coach the moment, not the whole call',
    body: 'Every finding carries its timestamp, so a manager can play the ten seconds that matter and show the line to use next time.',
  },
]
const HEADING = 'What happens to each call'
/** How far into its quarter of the scroll a step has finished drawing; its link lands here. */
const SETTLED = 0.8
const SCROLL_PER_STEP_VH = 75

/** The four steps pinned to the screen: scrolling plays the sample call through them. */
function Pinned() {
  const ref = useRef<HTMLElement>(null)
  const scoreRef = useRef<HTMLSpanElement>(null)
  const pctRef = useRef<HTMLSpanElement>(null)
  const [step, setStep] = useState(0)

  useScrollProgress(ref, 'through', (p) => {
    setStep(Math.min(STEPS.length - 1, Math.floor(p * STEPS.length)))
    const within = (i: number) => clamp01(p * STEPS.length - i)
    // the two counting figures, in step with the bar and the ring (see CallCard's windows)
    if (pctRef.current) pctRef.current.textContent = `${Math.round(clamp01((within(0) - 0.3) / 0.5) * 100)}%`
    if (scoreRef.current) scoreRef.current.textContent = String(Math.round(clamp01((within(2) - 0.08) / 0.55) * OVERALL))
  })

  return (
    <section
      id="how"
      ref={ref}
      {...DARK_UNDER_NAV}
      aria-label={HEADING}
      className="relative bg-band text-band-text"
      style={{ height: `${100 + STEPS.length * SCROLL_PER_STEP_VH}vh` }}
    >
      {STEPS.map((_, i) => (
        <span key={i} id={`step-${i + 1}`} className="absolute left-0" style={{ top: `${(i + SETTLED) * SCROLL_PER_STEP_VH}vh` }} />
      ))}
      <div className="sticky top-0 flex h-[100svh] items-center overflow-hidden pt-14">
        <div className={`${wrap} grid items-center gap-5 md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] md:gap-16`}>
          <div className="md:min-h-[540px]">
            <h2 className="display m-0 hidden text-title text-surface md:block">{HEADING}</h2>

            <ol className="m-0 mt-10 hidden list-none border-t border-band-edge p-0 md:block">
              {STEPS.map((s, i) => (
                <li key={s.title} className="relative border-b border-band-edge">
                  <span className="k-scale-y absolute inset-y-0 left-0 w-0.5 bg-phase-deep" style={kP(i / STEPS.length, (i + SETTLED) / STEPS.length)} />
                  <a
                    href={`#step-${i + 1}`}
                    aria-current={step === i ? 'step' : undefined}
                    className="grid grid-cols-[2.5rem_1fr] py-5 pl-5 text-band-text hover:text-surface"
                  >
                    <span className="tick pt-0.5 text-band-muted">{i + 1}</span>
                    <span>
                      <span className={`block text-xl font-medium transition-colors duration-300 ${step === i ? 'text-surface' : 'text-band-muted'}`}>
                        {s.title}
                      </span>
                      <span
                        className={`grid transition-[grid-template-rows,opacity] duration-500 ${step === i ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'}`}
                      >
                        <span className="overflow-hidden">
                          <span className="block max-w-[44ch] pt-2 text-lg text-band-muted">{s.body}</span>
                        </span>
                      </span>
                    </span>
                  </a>
                </li>
              ))}
            </ol>

            <div className="grid md:hidden">
              {STEPS.map((s, i) => (
                <div
                  key={s.title}
                  className={`col-start-1 row-start-1 transition-opacity duration-300 ${step === i ? 'opacity-100' : 'opacity-0'}`}
                >
                  <p className="tick m-0 text-sm text-band-muted">
                    Step {i + 1} of {STEPS.length}
                  </p>
                  <h3 className="m-0 mt-1 text-h3 font-medium text-surface">{s.title}</h3>
                  <p className="m-0 mt-1.5 text-base text-band-muted">{s.body}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-center md:justify-end">
            <CallCard step={step} scoreRef={scoreRef} pctRef={pctRef} />
          </div>
        </div>
      </div>
    </section>
  )
}

/** The same four steps laid out one under another, each finished: for reduced motion and for
 *  screens too short to pin the card. */
function Stacked() {
  return (
    <section id="how" {...DARK_UNDER_NAV} className="bg-band py-24 text-band-text md:py-28">
      <div className={wrap}>
        <h2 className="display m-0 text-title text-surface">{HEADING}</h2>
        <ol className="m-0 mt-12 grid list-none gap-14 p-0">
          {STEPS.map((s, i) => (
            <li key={s.title} id={`step-${i + 1}`} className="grid items-center gap-6 md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] md:gap-16">
              <div>
                <p className="tick m-0 text-sm text-band-muted">
                  Step {i + 1} of {STEPS.length}
                </p>
                <h3 className="m-0 mt-1 text-h3 font-medium text-surface">{s.title}</h3>
                <p className="m-0 mt-2 max-w-[44ch] text-lg text-band-muted">{s.body}</p>
              </div>
              <div className="flex justify-center md:justify-end">
                <CallCard step={i} only={i} />
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

export function HowItWorks() {
  const still = useMedia('(prefers-reduced-motion: reduce), (max-height: 640px)')
  return still ? <Stacked /> : <Pinned />
}
