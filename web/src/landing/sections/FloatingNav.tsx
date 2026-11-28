import { useEffect, useState } from 'react'

import { LogoIcon } from '../../components/Icons'

const NAV = [
  { id: 'how', label: 'How it works' },
  { id: 'rules', label: 'Your rules' },
  { id: 'privacy', label: 'Privacy' },
  { id: 'cost', label: 'Cost' },
]

/** Sections mark themselves `data-nav-tone="dark"`; the bar turns to dark glass while over one. */
export const DARK_UNDER_NAV = { 'data-nav-tone': 'dark' }

/** Roughly the middle of the bar, in pixels from the top of the screen. */
const BAR_LINE = 44

function useNavState() {
  const [state, setState] = useState({ dark: false, active: '' })

  useEffect(() => {
    let raf = 0
    const covers = (el: Element, y: number) => {
      const r = el.getBoundingClientRect()
      return r.top <= y && r.bottom > y
    }
    const read = () => {
      raf = 0
      const dark = [...document.querySelectorAll('[data-nav-tone="dark"]')].some((el) => covers(el, BAR_LINE))
      // the section a reader is in: the one across a line 40% of the way down the screen
      const line = window.innerHeight * 0.4
      const active =
        NAV.find((n) => {
          const el = document.getElementById(n.id)
          return el !== null && covers(el, line)
        })?.id ?? ''
      setState((prev) => (prev.dark === dark && prev.active === active ? prev : { dark, active }))
    }
    const kick = () => {
      if (!raf) raf = requestAnimationFrame(read)
    }
    kick()
    window.addEventListener('scroll', kick, { passive: true })
    window.addEventListener('resize', kick)
    return () => {
      window.removeEventListener('scroll', kick)
      window.removeEventListener('resize', kick)
      cancelAnimationFrame(raf)
    }
  }, [])

  return state
}

// Frosted glass: a see-through fill over a blur of whatever is scrolling underneath. Where a
// browser can't blur, the fill is nearly solid instead, so the links stay readable.
const glass = 'border backdrop-blur-xl backdrop-saturate-150 transition-colors duration-300'
const lightGlass = `${glass} border-surface/70 bg-surface/90 text-ink shadow-[0_12px_40px_-16px_theme(colors.ink/30%)] supports-[backdrop-filter]:bg-surface/45`
const darkGlass = `${glass} border-band-edge/80 bg-band/90 text-band-text shadow-[0_12px_40px_-16px_theme(colors.ink/70%)] supports-[backdrop-filter]:bg-band/45`

export function FloatingNav() {
  const { dark, active } = useNavState()
  const link = dark ? 'text-band-muted hover:text-surface' : 'text-muted hover:text-ink'
  const current = dark ? 'text-surface hover:text-surface' : 'text-ink hover:text-ink'

  return (
    <div className="pointer-events-none fixed inset-x-0 top-3 z-50 flex justify-center px-3 md:top-4">
      <nav
        aria-label="Page"
        className={`pointer-events-auto flex w-full max-w-[860px] items-center justify-between gap-4 rounded-full py-1.5 pl-5 pr-1.5 ${dark ? darkGlass : lightGlass}`}
      >
        <a href="#top" className={`flex items-center gap-2.5 ${current}`}>
          <LogoIcon />
          <span className="text-lg font-semibold tracking-tight">Call Analyzer</span>
        </a>
        <div className="hidden items-center gap-7 md:flex">
          {NAV.map((n) => (
            <a
              key={n.id}
              href={`#${n.id}`}
              aria-current={active === n.id ? 'true' : undefined}
              className={`text-md transition-colors duration-300 ${active === n.id ? current : link}`}
            >
              {n.label}
            </a>
          ))}
        </div>
        <a
          href="/login"
          className={`inline-flex min-h-tap items-center rounded-full px-5 font-medium transition-colors duration-300 hover:opacity-90 ${
            dark ? 'bg-surface text-ink hover:text-ink' : 'bg-ink text-surface hover:text-surface'
          }`}
        >
          Sign in
        </a>
      </nav>
    </div>
  )
}
