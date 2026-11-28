import { useRef } from 'react'

import { useReducedMotion, useScrollProgress } from '../motion'
import { kP, wrap } from '../ui'

const RULES = [
  {
    title: 'The total is arithmetic.',
    body: 'Each category gets a score out of ten. Your weights turn those into the overall number, in code. The model never hands back a total of its own.',
  },
  {
    title: 'Flags come from your list.',
    body: 'You decide which compliance flags exist, such as approval promised before underwriting. Anything raised outside that list is thrown away.',
  },
  {
    title: 'Coaching lines are yours.',
    body: 'The model picks which habit an agent should work on. The line the agent is shown is the one you approved, word for word.',
  },
]

function Rule({ title, body }: { title: string; body: string }) {
  const ref = useRef<HTMLLIElement>(null)
  const reduced = useReducedMotion()
  useScrollProgress(ref, 'enter', undefined, !reduced)
  return (
    <li ref={ref} className="relative grid gap-3 py-8 md:grid-cols-12 md:gap-10 md:py-11">
      {/* the rule above each row is drawn as the row scrolls in */}
      <span className="k-scale-x absolute inset-x-0 top-0 h-px bg-ink" style={kP(0, 0.75)} />
      <h3 className="display k-fade m-0 text-h3 md:col-span-5 md:text-h2" style={kP(0.1, 0.6)}>
        {title}
      </h3>
      <p className="k-fade m-0 max-w-[52ch] text-lede text-muted md:col-span-6 md:col-start-7" style={kP(0.25, 0.8)}>
        {body}
      </p>
    </li>
  )
}

export function Rules() {
  return (
    <section id="rules" className={`${wrap} py-24 md:py-36`}>
      <h2 className="display m-0 max-w-[18ch] text-balance text-title">The model reads the call. Your rules decide the score.</h2>
      <ul className="m-0 mt-12 list-none p-0 md:mt-20">
        {RULES.map((r) => (
          <Rule key={r.title} {...r} />
        ))}
      </ul>
    </section>
  )
}
