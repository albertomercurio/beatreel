import { useEffect, useState, type FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { message, send, type Settings } from '@/lib/api'
import { cn } from '@/lib/utils'

const COLORS = [['#ffffff', 'White'], ['#ff5a36', 'Red'], ['#ffc83d', 'Yellow'], ['#3ddc84', 'Green'], ['#4db5ff', 'Blue'], ['#ff7ac6', 'Pink']]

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
            <DialogTitle className="text-xl">{settings.configured ? 'Settings' : 'How should we sign your reels?'}</DialogTitle>
            <DialogDescription>You only do this once. It stays on this computer, and you can leave blank anything you don't need.</DialogDescription>
          </DialogHeader>
          <div className="mt-5 grid grid-cols-[minmax(0,1fr)] gap-4">
            <div className="grid grid-cols-2 gap-3">
              <div className="grid gap-1.5"><Label htmlFor="handle">Instagram profile</Label><Input placeholder="@profile" {...field('handle')} /></div>
              <div className="grid gap-1.5"><Label htmlFor="producer">Producer name</Label><Input placeholder="After &quot;Prod.&quot;" {...field('producer')} /></div>
            </div>
            <div className="grid gap-1.5"><Label htmlFor="link">Link for licenses</Label><Input placeholder="For example, your BeatStars page" {...field('link')} /></div>
            <div className="grid gap-1.5"><Label htmlFor="hashtags">Your usual hashtags</Label><Input {...field('hashtags')} /></div>
            <fieldset>
              <legend className="mb-2 text-sm font-medium">Wave color</legend>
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
              <span className="min-w-0"><span className="block font-medium">Reels folder</span><span className="block truncate text-muted-foreground" title={draft.output}>{draft.output}</span></span>
              <Button type="button" variant="outline" onClick={() => send('POST', '/open', { path: draft.output }).catch((e) => setError(message(e)))}>Open</Button>
            </div>
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          </div>
          <DialogFooter className="mt-6"><Button type="submit" size="lg">{settings.configured ? 'Save' : 'Save and start'}</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
