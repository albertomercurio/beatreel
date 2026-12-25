import { useRef, type KeyboardEvent, type PointerEvent } from 'react'
import { clock, type Project } from '@/lib/api'
import { cn } from '@/lib/utils'

type Props = {
  project: Project; start: number; bars: number; position: number // 0..1 dentro il momento
  starts: number[]; selected: number; onStart: (bar: number) => void; onPick: (index: number) => void
}

/** Il pezzo intero: una colonna per barra musicale, così la selezione cade sempre a tempo. */
export function Waveform({ project, start, bars, position, starts, selected, onStart, onPick }: Props) {
  const strip = useRef<HTMLDivElement>(null)
  const grab = useRef<number | null>(null)
  const { grid, levels } = project
  const last = Math.max(0, grid.end_bar - bars)
  const move = (bar: number) => onStart(Math.min(last, Math.max(0, bar)))
  const barAt = (e: PointerEvent) => {
    const box = strip.current!.getBoundingClientRect()
    return Math.floor(((e.clientX - box.left) / box.width) * levels.length)
  }

  const down = (e: PointerEvent) => {
    const bar = barAt(e)
    const inside = bar >= start && bar < start + bars
    grab.current = inside ? bar - start : Math.floor(bars / 2)
    if (!inside) move(bar - grab.current)
    strip.current!.setPointerCapture(e.pointerId)
  }
  const keys = (e: KeyboardEvent) => {
    const step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -8, PageDown: 8 }[e.key]
    if (step) { e.preventDefault(); move(start + step) }
  }
  const percent = (bar: number) => `${(bar / levels.length) * 100}%`
  const minutes = Array.from({ length: Math.floor(grid.n_bars * grid.bar / 30) + 1 }, (_, i) => i * 30)

  return (
    <div>
      <div className="relative h-6">
        {starts.map((bar, i) => (
          <button
            key={i} type="button" onClick={() => onPick(i)} aria-label={`Vai al momento ${i + 1}, ${clock(grid.first_bar + bar * grid.bar)}`}
            style={{ left: percent(bar) }}
            className={cn(
              'absolute top-0 grid size-5 place-items-center rounded-full text-[11px] font-semibold tabular-nums transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none',
              i === selected ? 'z-10 bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground hover:text-foreground',
            )}
          >
            {i + 1}
          </button>
        ))}
      </div>
      <div
        ref={strip} role="slider" tabIndex={0} aria-label="Inizio del reel, in barre" aria-valuemin={1} aria-valuemax={last + 1}
        aria-valuenow={start + 1} aria-valuetext={`Barra ${start + 1}, da ${clock(grid.first_bar + start * grid.bar)}`}
        onKeyDown={keys} onPointerDown={down} onPointerMove={(e) => grab.current !== null && move(barAt(e) - grab.current)}
        onPointerUp={() => (grab.current = null)} onPointerCancel={() => (grab.current = null)}
        className="flex h-24 cursor-grab touch-none items-center rounded-lg focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none active:cursor-grabbing"
      >
        {levels.map((level, bar) => {
          const inside = bar >= start && bar < start + bars
          const played = inside && bar < start + position * bars
          return (
            <div key={bar} className="flex h-full flex-1 items-center px-px">
              <div
                className={cn('w-full rounded-[3px]', inside ? 'bg-primary' : 'bg-chart-1', inside && !played && 'opacity-55')}
                style={{ height: `${Math.max(4, level * 100)}%` }}
              />
            </div>
          )
        })}
      </div>
      <div className="relative mt-1.5 h-4 text-xs text-muted-foreground tabular-nums" aria-hidden>
        {minutes.map((s) => {
          const at = (s - grid.first_bar) / grid.bar / levels.length
          return at < 0.97 && <span key={s} className="absolute" style={{ left: `${Math.max(0, at) * 100}%` }}>{clock(s)}</span>
        })}
      </div>
    </div>
  )
}
