import { ChevronLeft, ChevronRight, Pause, Play, Plus, TriangleAlert } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { ExportDialog } from '@/components/ExportDialog'
import { Preview } from '@/components/Preview'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Slider } from '@/components/ui/slider'
import { Switch } from '@/components/ui/switch'
import { Waveform } from '@/components/Waveform'
import { clock, get, message, send, type ExportJob, type Layout, type Look, type Pick, type Project, type Settings } from '@/lib/api'
import { cn } from '@/lib/utils'

type Props = { project: Project; settings: Settings; gear: ReactNode; onNew: () => void; onProject: (project: Project) => void; onLayout: (layout: Layout) => void }
type Frame = { layout: Layout; shift: number }

function Segmented<T extends string | number>({ label, value, options, onChange }: { label: string; value: T; options: [T, string][]; onChange: (value: T) => void }) {
  return (
    <div role="radiogroup" aria-label={label} className="flex rounded-lg bg-muted p-1">
      {options.map(([option, text]) => (
        <button
          key={option} type="button" role="radio" aria-checked={value === option} onClick={() => onChange(option)}
          className={cn(
            'h-8 flex-1 rounded-md px-3 text-sm whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none',
            value === option && 'bg-card font-medium text-foreground shadow-xs dark:bg-input',
          )}
        >
          {text}
        </button>
      ))}
    </div>
  )
}

export function Editor({ project, settings, gear, onNew, onProject, onLayout }: Props) {
  const [bars, setBars] = useState(8)
  const [picks, setPicks] = useState<Pick[]>([])
  const [selected, setSelected] = useState(0)
  const [moved, setMoved] = useState<Record<number, number>>({}) // momenti spostati a mano
  const [frames, setFrames] = useState<Record<number, Frame>>({}) // formato scelto per ogni reel
  const [baseFrame] = useState<Frame>({ layout: settings.layout, shift: 0.5 })
  const [texts, setTexts] = useState(() => {
    const { title, subtitle, footer } = project.texts
    return { title, subtitle, footer, wave: true }
  })
  const [caption, setCaption] = useState(project.texts.caption)
  const [playing, setPlaying] = useState(false)
  const [position, setPosition] = useState(0)
  const [job, setJob] = useState<ExportJob | null>(null)
  const [error, setError] = useState('')
  const [tempo, setTempo] = useState('')
  const [tempoOpen, setTempoOpen] = useState(false)
  const { grid, track } = project

  useEffect(() => {
    let active = true
    get<Pick[]>(`/projects/${project.id}/picks`, { bars }).then((list) => {
      if (!active) return
      setPicks(list); setSelected(0); setMoved({}); setFrames({}); setError('')
    }).catch((e) => active && setError(message(e)))
    return () => { active = false }
  }, [project.id, bars, grid.bpm])

  // se cambia la firma nelle impostazioni, si aggiornano i testi collegati
  useEffect(() => {
    setTexts((t) => ({ ...t, footer: project.texts.footer }))
    setCaption(project.texts.caption)
  }, [project.texts.footer, project.texts.caption])

  const startOf = useCallback((i: number) => moved[i] ?? picks[i]?.start_bar ?? 0, [moved, picks])
  const lookOf = (i: number): Look => ({ ...(frames[i] ?? baseFrame), ...texts })
  const frame = frames[selected] ?? baseFrame
  const look = useMemo<Look>(() => ({ ...frame, ...texts }), [frame, texts])
  const reframe = (change: Partial<Frame>) => setFrames((all) => ({ ...all, [selected]: { ...frame, ...change } }))
  const ready = picks.length > 0 && picks[0].bars === bars
  const start = startOf(selected)
  const time = (bar: number) => grid.first_bar + bar * grid.bar
  const move = (bar: number) => setMoved((m) => ({ ...m, [selected]: Math.min(grid.end_bar - bars, Math.max(0, bar)) }))
  const choose = (i: number) => {
    setPlaying(i !== selected || !playing)
    setSelected(i)
  }
  const text = (name: 'title' | 'subtitle' | 'footer') => ({
    id: name, value: texts[name], onChange: (e: React.ChangeEvent<HTMLInputElement>) => setTexts({ ...texts, [name]: e.target.value }),
  })

  useEffect(() => {
    const space = (e: KeyboardEvent) => {
      if (e.code !== 'Space' || (e.target as HTMLElement).closest('input, textarea, button, [role=dialog]')) return
      e.preventDefault()
      setPlaying((p) => !p)
    }
    window.addEventListener('keydown', space)
    return () => window.removeEventListener('keydown', space)
  }, [])

  const run = async (indexes: number[]) => {
    setPlaying(false)
    setError('')
    try {
      const reels = indexes.map((i) => ({ ...lookOf(i), start_bar: startOf(i), bars }))
      setJob(await send<ExportJob>('POST', `/projects/${project.id}/exports`, { reels, caption }))
    } catch (e) { setError(message(e)) }
  }
  const saveTempo = async (e: FormEvent) => {
    e.preventDefault()
    try {
      onProject(await send<Project>('PUT', `/projects/${project.id}/tempo`, { bpm: Number(tempo.replace(',', '.')) }))
      setTempoOpen(false)
    } catch { setError('Scrivi un BPM tra 50 e 220.') }
  }

  return (
    <>
      <header className="flex h-14 shrink-0 items-center gap-4 border-b px-5">
        <span className="wide text-lg">Beatreel</span>
        <div className="flex min-w-0 flex-1 items-baseline gap-2.5 border-l pl-4">
          <h1 className="truncate font-semibold">{track.name}</h1>
          <span className="truncate text-sm text-muted-foreground">{[track.artists, track.key].filter(Boolean).join(' · ')}</span>
          <Popover open={tempoOpen} onOpenChange={(open) => { setTempoOpen(open); setTempo(String(Math.round(grid.bpm * 100) / 100)) }}>
            <PopoverTrigger asChild>
              <Button variant="ghost" size="sm" className={cn('text-muted-foreground tabular-nums', !grid.declared_ok && 'text-destructive')}>
                {!grid.declared_ok && <TriangleAlert />}{Math.round(grid.bpm * 100) / 100} BPM
              </Button>
            </PopoverTrigger>
            <PopoverContent className="w-64" align="start">
              <form onSubmit={saveTempo} className="grid gap-2">
                <Label htmlFor="bpm">Correggi il tempo</Label>
                <div className="flex gap-2"><Input id="bpm" inputMode="decimal" value={tempo} onChange={(e) => setTempo(e.target.value)} /><Button type="submit">Applica</Button></div>
                <p className="text-sm text-muted-foreground">
                  {grid.declared_ok ? 'Le barre si ricalcolano su questo valore.' : `Nel video c'è scritto ${grid.declared_bpm} BPM, ma l'audio va a ${Math.round(grid.bpm)}.`}
                </p>
              </form>
            </PopoverContent>
          </Popover>
        </div>
        <Button variant="outline" onClick={() => { setPlaying(false); onNew() }}><Plus />Nuovo video</Button>
        {gear}
      </header>

      <main className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)_auto] gap-8 px-6 pt-5">
        <div className="@container flex min-h-0 min-w-0 flex-col overflow-x-hidden overflow-y-auto px-1 pb-5">
          <Waveform project={project} start={start} bars={bars} position={position} starts={picks.map((_, i) => startOf(i))} selected={selected} onStart={move} onPick={setSelected} />

          <ol className="mt-4 divide-y border-y" aria-label="Momenti consigliati">
            {picks.map((pick, i) => {
              const active = i === selected
              const from = time(startOf(i))
              const why = startOf(i) === pick.start_bar ? pick.reasons.join(', ') : 'Scelto da te'
              return (
                <li key={pick.start_bar} className={cn('flex items-center gap-3 px-2 transition-colors', active ? 'bg-primary/8' : 'hover:bg-muted/60')}>
                  <button type="button" onClick={() => choose(i)} aria-current={active} className="flex h-12 min-w-0 flex-1 items-center gap-3 text-left focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
                    {active && playing ? <Pause className="size-4 shrink-0 fill-current text-primary" /> : <Play className={cn('size-4 shrink-0 fill-current', active ? 'text-primary' : 'text-muted-foreground')} />}
                    <span className="w-4 text-sm text-muted-foreground tabular-nums">{i + 1}</span>
                    <span className="min-w-0 flex-1 truncate" title={why}>{why}</span>
                  </button>
                  {active && (
                    <span className="flex items-center">
                      <Button variant="ghost" size="icon" aria-label="Sposta indietro di una barra" onClick={() => move(start - 1)}><ChevronLeft /></Button>
                      <Button variant="ghost" size="icon" aria-label="Sposta avanti di una barra" onClick={() => move(start + 1)}><ChevronRight /></Button>
                    </span>
                  )}
                  <span className="w-24 text-right text-sm text-muted-foreground tabular-nums">{clock(from)} – {clock(from + bars * grid.bar)}</span>
                </li>
              )
            })}
          </ol>

          <div className="mt-5 grid gap-x-6 gap-y-4 @lg:grid-cols-2">
            <div className="grid content-start gap-1.5"><span className="text-sm font-medium">Durata in barre</span>
              <Segmented label="Durata in barre" value={bars} onChange={setBars} options={[[4, '4'], [8, '8'], [12, '12'], [16, '16']]} />
            </div>
            {project.has_video && (
              <div className="grid content-start gap-1.5"><span className="text-sm font-medium">Formato del reel {selected + 1}</span>
                <Segmented<Layout> label="Formato" value={frame.layout} onChange={(layout) => { reframe({ layout }); onLayout(layout) }} options={[['full', 'Video intero'], ['crop', 'Pieno schermo']]} />
                {frame.layout === 'crop' && (
                  <label className="mt-2 flex items-center gap-3 text-sm text-muted-foreground">Inquadratura
                    <Slider aria-label="Inquadratura, da sinistra a destra" min={0} max={100} step={1} value={[frame.shift * 100]} onValueChange={([v]) => reframe({ shift: v / 100 })} />
                  </label>
                )}
              </div>
            )}
            <div className="grid gap-1.5"><Label htmlFor="title">Titolo</Label><Input maxLength={80} className="h-9 bg-card" {...text('title')} /></div>
            <div className="grid gap-1.5"><Label htmlFor="subtitle">Sottotitolo</Label><Input maxLength={120} className="h-9 bg-card" {...text('subtitle')} /></div>
            <div className="grid gap-1.5"><Label htmlFor="footer">Firma</Label><Input maxLength={120} className="h-9 bg-card" {...text('footer')} /></div>
            <Label className="flex h-9 items-center gap-3 self-end"><Switch checked={texts.wave} onCheckedChange={(wave) => setTexts({ ...texts, wave })} />Onda animata</Label>
          </div>
          {error && <p role="alert" className="mt-4 text-sm text-destructive">{error}</p>}
        </div>

        {/* larghezza ricavata dall'altezza libera: finestra meno testata, piede e margini */}
        <aside className="w-[min(38vw,calc((100dvh-10rem)*9/16))]" aria-label="Anteprima del reel">
          <div>
            {ready && <Preview project={project} look={look} color={settings.color} start={start} bars={bars} playing={playing} onPlaying={setPlaying} onPosition={setPosition} />}
          </div>
        </aside>
      </main>

      <footer className="flex h-16 shrink-0 items-center justify-end gap-2 border-t bg-card px-6">
        {picks.length > 1 && <Button variant="outline" size="lg" className="px-4" onClick={() => run([0, 1])}>Esporta i 2 migliori</Button>}
        <Button size="lg" className="px-4" disabled={!ready} onClick={() => run([selected])}>Esporta questo reel</Button>
      </footer>
      <ExportDialog job={job} caption={caption} onCaption={setCaption} onClose={() => setJob(null)} onJob={setJob} />
    </>
  )
}
