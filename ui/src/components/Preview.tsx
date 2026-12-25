import { LoaderCircle, Pause, Play } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { get, url, type Box, type Look, type Project, type Wave } from '@/lib/api'

type Props = {
  project: Project; look: Look; color: string; start: number; bars: number
  playing: boolean; onPlaying: (playing: boolean) => void; onPosition: (value: number) => void
}

const W = 1080, H = 1920
const place = (box: Box) => ({ left: `${(box.x / W) * 100}%`, top: `${(box.y / H) * 100}%`, width: `${(box.w / W) * 100}%`, height: `${(box.h / H) * 100}%` })

/** Il reel com'è davvero: scritte e onda arrivano dallo stesso codice che crea il video finale. */
export function Preview({ project, look, color, start, bars, playing, onPlaying, onPosition }: Props) {
  const video = useRef<HTMLVideoElement>(null)
  const backdrop = useRef<HTMLCanvasElement>(null)
  const strip = useRef<HTMLCanvasElement>(null)
  const [wave, setWave] = useState<Wave | null>(null)
  const [boxes, setBoxes] = useState<{ video: Box | null; wave: Box | null }>({ video: null, wave: null })
  const [overlay, setOverlay] = useState('')
  const { grid, id } = project
  const from = grid.first_bar + start * grid.bar
  const to = from + bars * grid.bar

  useEffect(() => {
    let active = true
    const timer = setTimeout(() => {
      const query = { ...look, v: `${color}${grid.bpm}` }
      const image = new Image()
      image.onload = () => active && setOverlay(image.src)
      image.src = url(`/projects/${id}/overlay.png`, query)
      get<{ video: Box | null; wave: Box | null }>(`/projects/${id}/layout`, query).then((b) => active && setBoxes(b)).catch(() => {})
    }, 120)
    return () => { active = false; clearTimeout(timer) }
  }, [id, look, color, grid.bpm])

  useEffect(() => {
    let active = true
    const timer = setTimeout(() => {
      get<Wave>(`/projects/${id}/wave`, { start_bar: start, bars }).then((w) => active && setWave(w)).catch(() => {})
    }, 120)
    return () => { active = false; clearTimeout(timer) }
  }, [id, start, bars, grid.bpm])

  useEffect(() => {
    const v = video.current
    if (!v || !project.proxy) return
    v.currentTime = from
    onPosition(0)
  }, [from, project.proxy, onPosition])

  useEffect(() => {
    const v = video.current
    if (!v || !project.proxy) return
    if (playing) v.play().catch(() => onPlaying(false))
    else v.pause()
  }, [playing, from, project.proxy, onPlaying])

  useEffect(() => {
    let frame = 0
    const draw = () => {
      frame = requestAnimationFrame(draw)
      const v = video.current
      if (!v) return
      if (!v.paused && (v.currentTime >= to || v.currentTime < from - 0.3)) v.currentTime = from
      const at = Math.min(1, Math.max(0, (v.currentTime - from) / (to - from)))
      if (!v.paused) onPosition(at)

      const back = backdrop.current?.getContext('2d')
      if (back && v.videoWidth) {
        const { width: w, height: h } = back.canvas
        const scale = Math.max(w / v.videoWidth, h / v.videoHeight)
        const dw = v.videoWidth * scale, dh = v.videoHeight * scale
        back.drawImage(v, (w - dw) / 2, (h - dh) / 2, dw, dh)
      }

      const pen = strip.current?.getContext('2d')
      if (pen && wave) {
        const { width: w, height: h } = pen.canvas
        const row = wave.levels[Math.min(wave.levels.length - 1, Math.floor(at * wave.levels.length))]
        pen.clearRect(0, 0, w, h)
        pen.fillStyle = color
        const step = w / row.length, bar = step * 0.5
        row.forEach((value, i) => {
          const half = Math.max(bar / 2, (value * h) / 2)
          pen.beginPath()
          pen.roundRect(i * step + (step - bar) / 2, h / 2 - half, bar, half * 2, bar / 2)
          pen.fill()
        })
      }
    }
    draw()
    return () => cancelAnimationFrame(frame)
  }, [from, to, wave, color, onPosition])

  const full = look.layout === 'full' && boxes.video
  return (
    <div className="relative aspect-9/16 w-full overflow-hidden rounded-2xl bg-[#17181a] text-white">
      {full && <canvas ref={backdrop} width={54} height={96} className="absolute inset-0 size-full scale-110 blur-xl brightness-75 saturate-115" aria-hidden />}
      <video
        ref={video} playsInline preload="auto" src={project.proxy ? url(`/projects/${id}/media`) : undefined}
        className="absolute object-cover" onEnded={() => onPlaying(false)}
        style={full ? place(boxes.video!) : { inset: 0, width: '100%', height: '100%', objectPosition: `${look.shift * 100}% 50%` }}
      />
      {overlay && <img src={overlay} alt="" className="pointer-events-none absolute inset-0 size-full" />}
      {look.wave && boxes.wave && <canvas ref={strip} width={640} height={110} className="pointer-events-none absolute" style={place(boxes.wave)} aria-hidden />}
      {project.proxy ? (
        <button
          type="button" aria-label={playing ? 'Pausa' : 'Ascolta il reel'} onClick={() => onPlaying(!playing)}
          className="group absolute inset-0 grid place-items-center focus-visible:ring-3 focus-visible:ring-ring focus-visible:outline-none focus-visible:ring-inset"
        >
          <span className={`grid size-14 place-items-center rounded-full bg-black/55 transition-opacity ${playing ? 'opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100' : ''}`}>
            {playing ? <Pause className="size-6 fill-current" /> : <Play className="ml-0.5 size-6 fill-current" />}
          </span>
        </button>
      ) : (
        <p className="absolute inset-x-4 top-1/2 flex -translate-y-1/2 items-center justify-center gap-2 text-sm">
          {project.proxy_error ? 'Anteprima non disponibile. Puoi esportare lo stesso.' : <><LoaderCircle className="size-4 animate-spin" /> Preparo l'anteprima</>}
        </p>
      )}
    </div>
  )
}
