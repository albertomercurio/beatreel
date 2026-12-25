import { useEffect, useState, type FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { message, send, type Settings } from '@/lib/api'
import { cn } from '@/lib/utils'

const COLORS = [['#ffffff', 'Bianco'], ['#ff5a36', 'Rosso'], ['#ffc83d', 'Giallo'], ['#3ddc84', 'Verde'], ['#4db5ff', 'Azzurro'], ['#ff7ac6', 'Rosa']]

type Props = { open: boolean; onOpenChange: (open: boolean) => void; settings: Settings; onSave: (settings: Settings) => Promise<void> }

export function SettingsDialog({ open, onOpenChange, settings, onSave }: Props) {
  const [draft, setDraft] = useState(settings)
  const [error, setError] = useState('')
  useEffect(() => { if (open) { setDraft(settings); setError('') } }, [open, settings])
  const field = (name: 'handle' | 'producer' | 'link' | 'hashtags') => ({
    id: name, value: draft[name], onChange: (e: React.ChangeEvent<HTMLInputElement>) => setDraft({ ...draft, [name]: e.target.value }),
  })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    onSave(draft).catch((e) => setError(message(e)))
  }
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="grid-cols-[minmax(0,1fr)] sm:max-w-md">
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle className="text-xl">{settings.configured ? 'Impostazioni' : 'Come firmiamo i reel?'}</DialogTitle>
            <DialogDescription>Lo scrivi una volta sola. Resta su questo computer e puoi lasciare vuoto quello che non ti serve.</DialogDescription>
          </DialogHeader>
          <div className="mt-5 grid grid-cols-[minmax(0,1fr)] gap-4">
            <div className="grid grid-cols-2 gap-3">
              <div className="grid gap-1.5"><Label htmlFor="handle">Profilo Instagram</Label><Input placeholder="@profilo" {...field('handle')} /></div>
              <div className="grid gap-1.5"><Label htmlFor="producer">Nome da producer</Label><Input placeholder="Dopo &quot;Prod.&quot;" {...field('producer')} /></div>
            </div>
            <div className="grid gap-1.5"><Label htmlFor="link">Link per le licenze</Label><Input placeholder="Per esempio la tua pagina BeatStars" {...field('link')} /></div>
            <div className="grid gap-1.5"><Label htmlFor="hashtags">Hashtag fissi</Label><Input {...field('hashtags')} /></div>
            <fieldset>
              <legend className="mb-2 text-sm font-medium">Colore dell'onda</legend>
              <div className="flex gap-2">
                {COLORS.map(([value, name]) => (
                  <button
                    key={value} type="button" aria-label={name} aria-pressed={draft.color === value} onClick={() => setDraft({ ...draft, color: value })}
                    style={{ background: value }}
                    className={cn('size-8 rounded-full border border-input focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none', draft.color === value && 'ring-2 ring-foreground ring-offset-2 ring-offset-popover')}
                  />
                ))}
              </div>
            </fieldset>
            <div className="flex items-center justify-between gap-3 text-sm">
              <span className="min-w-0"><span className="block font-medium">Cartella dei reel</span><span className="block truncate text-muted-foreground" title={draft.output}>{draft.output}</span></span>
              <Button type="button" variant="outline" onClick={() => send('POST', '/open', { path: draft.output }).catch((e) => setError(message(e)))}>Apri</Button>
            </div>
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          </div>
          <DialogFooter className="mt-6"><Button type="submit" size="lg">{settings.configured ? 'Salva' : 'Salva e inizia'}</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
