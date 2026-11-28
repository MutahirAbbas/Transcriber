import type { CSSProperties } from 'react'

export const wrap = 'mx-auto w-full max-w-[1240px] px-5 md:px-10'

/** Inline custom properties, which React's style type doesn't know about. */
export const vars = (v: Record<`--${string}`, string | number>): CSSProperties => v as CSSProperties

const windowOf = (name: '--p' | '--t', from: number, to: number) =>
  `clamp(0, (var(${name}, 1) - ${from}) / ${to - from}, 1)`

/** `--k` runs 0→1 while the section's scroll progress `--p` goes `from`→`to`. */
export const kP = (from: number, to: number): CSSProperties => vars({ '--k': windowOf('--p', from, to) })
/** The same, against one step's own progress `--t`. */
export const kT = (from: number, to: number): CSSProperties => vars({ '--k': windowOf('--t', from, to) })

// Buttons. Every link names its hover colour: the base stylesheet turns a hovered <a> blue.
const cta = 'inline-flex items-center justify-center min-h-tap px-6 rounded-control border font-medium text-base'
export const ctaInk = `${cta} border-ink bg-ink text-surface hover:text-surface hover:opacity-90`
export const ctaLight = `${cta} border-surface bg-surface text-ink hover:text-ink hover:opacity-90`
export const ctaQuiet = `${cta} border-border bg-surface text-ink hover:text-ink hover:bg-faint`
