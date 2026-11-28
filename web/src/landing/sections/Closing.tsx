import { LogoIcon } from '../../components/Icons'
import { ctaLight, wrap } from '../ui'
import { makeWave, WaveBars } from '../wave'
import { DARK_UNDER_NAV } from './FloatingNav'
import { Restricted } from './Restricted'

const WAVE = makeWave(120, 23)

export function Closing() {
  return (
    <footer {...DARK_UNDER_NAV} className="bg-band text-band-text">
      <div className={`${wrap} pb-10 pt-24 md:pt-36`}>
        <div className="grid gap-10 md:grid-cols-12 md:items-end">
          <h2 className="display m-0 text-balance text-hero text-surface md:col-span-8">Start with your next call.</h2>
          <div className="md:col-span-4 md:pb-3">
            <p className="m-0 max-w-[36ch] text-lede text-band-muted">
              Upload a recording and read the transcript, the score and the coaching a few minutes later.
            </p>
            <a href="/login" className={`${ctaLight} mt-7`}>
              Sign in
            </a>
            <Restricted className="mt-3 text-band-muted" />
          </div>
        </div>

        <WaveBars heights={WAVE} className="mt-20 h-16 w-full stroke-band-edge [stroke-width:2.5px] md:mt-28 md:h-24" />

        <div className="mt-8 flex items-center justify-between gap-6 text-md text-band-muted">
          <a href="#top" className="flex items-center gap-2.5 text-band-text hover:text-surface">
            <LogoIcon />
            <span className="font-semibold tracking-tight">Call Analyzer</span>
          </a>
          <span>© 2026</span>
        </div>
      </div>
    </footer>
  )
}
