import { vars } from './ui'

/** Bar heights (0–1) that read as speech: bursts, turn-taking and the odd pause. Seeded, so
 *  the same call draws the same way on every load. */
export function makeWave(count: number, seed = 7): number[] {
  let s = seed >>> 0
  const rand = () => {
    s = (s + 0x6d2b79f5) >>> 0
    let t = s
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
  return Array.from({ length: count }, (_, i) => {
    const x = i / count
    const turn = 0.5 + 0.5 * Math.sin(x * 38 + 1.3) * Math.sin(x * 11 + 0.4)
    const pause = Math.sin(x * 23 + 2) > 0.86 ? 0.15 : 1
    const v = (0.16 + 0.84 * turn * (0.4 + 0.6 * rand())) * pause
    return Math.max(0.05, Math.min(1, v))
  })
}

interface WaveBarsProps {
  heights: number[]
  /** sizing, plus the stroke colour and width: the bars are stroked lines */
  className?: string
  /** bars grow in one after another on page load */
  grow?: boolean
}

/** Stretches to any box. The bars keep their pixel width and round ends whatever the box's
 *  shape, because the stroke does not scale with the drawing. */
export function WaveBars({ heights, className = '', grow = false }: WaveBarsProps) {
  return (
    <svg
      aria-hidden="true"
      viewBox={`0 0 ${heights.length} 100`}
      preserveAspectRatio="none"
      className={`${className} ${grow ? 'wave-grow' : ''}`}
      fill="none"
      strokeLinecap="round"
    >
      {heights.map((h, i) => (
        <line
          key={i}
          x1={i + 0.5}
          x2={i + 0.5}
          y1={50 - h * 46}
          y2={50 + h * 46}
          vectorEffect="non-scaling-stroke"
          style={grow ? vars({ '--i': i }) : undefined}
        />
      ))}
    </svg>
  )
}
