import { useEffect, useRef, useState, type RefObject } from 'react'

export const clamp01 = (n: number) => Math.min(1, Math.max(0, n))

/** `through`: a section taller than the screen, 0 when its top reaches the top of the screen
 *  and 1 when its bottom reaches the bottom (how far a pinned section has been scrolled).
 *  `enter`: 0 as the element's top comes in at the bottom of the screen, 1 once it has risen
 *  70% of the way up. */
export type ScrollMode = 'through' | 'enter'

export function measure(mode: ScrollMode, rect: { top: number; height: number }, viewport: number): number {
  if (mode === 'through') {
    const travel = rect.height - viewport
    return travel <= 0 ? 1 : clamp01(-rect.top / travel)
  }
  return clamp01((viewport - rect.top) / (viewport * 0.7))
}

export function useMedia(query: string): boolean {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const mq = window.matchMedia(query)
    const on = () => setMatches(mq.matches)
    on()
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [query])
  return matches
}

export const useReducedMotion = () => useMedia('(prefers-reduced-motion: reduce)')

/** Writes the element's scroll progress to its `--p` custom property (the CSS in landing.css
 *  does the rest) and hands it to `onFrame`. The value eases toward the scroll position, so
 *  a mouse wheel's steps come out smooth. When `enabled` is false it is left at 1: finished. */
export function useScrollProgress(
  ref: RefObject<HTMLElement>,
  mode: ScrollMode,
  onFrame?: (p: number) => void,
  enabled = true,
): void {
  const frame = useRef(onFrame)
  frame.current = onFrame

  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (!enabled) {
      el.style.setProperty('--p', '1')
      frame.current?.(1)
      return
    }
    let current = -1
    let target = 0
    let raf = 0
    const tick = () => {
      raf = 0
      const next = current < 0 ? target : current + (target - current) * 0.16
      current = Math.abs(target - next) < 0.0005 ? target : next
      el.style.setProperty('--p', current.toFixed(4))
      frame.current?.(current)
      if (current !== target) raf = requestAnimationFrame(tick)
    }
    const kick = () => {
      target = measure(mode, el.getBoundingClientRect(), window.innerHeight)
      if (!raf) raf = requestAnimationFrame(tick)
    }
    kick()
    window.addEventListener('scroll', kick, { passive: true })
    window.addEventListener('resize', kick)
    return () => {
      window.removeEventListener('scroll', kick)
      window.removeEventListener('resize', kick)
      cancelAnimationFrame(raf)
      el.style.removeProperty('--p')
    }
  }, [ref, mode, enabled])
}

/** True while any part of the element is on screen. */
export function useInView(ref: RefObject<HTMLElement>): boolean {
  const [inView, setInView] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(([entry]) => setInView(entry?.isIntersecting ?? false))
    io.observe(el)
    return () => io.disconnect()
  }, [ref])
  return inView
}
