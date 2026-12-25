import { Check, Copy, FolderOpen } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { Progress } from '@/components/ui/progress'
import { Textarea } from '@/components/ui/textarea'
import { get, message, send, type ExportJob } from '@/lib/api'

type Props = { job: ExportJob | null; caption: string; onCaption: (text: string) => void; onClose: () => void; onJob: (job: ExportJob) => void }

export function ExportDialog({ job, caption, onCaption, onClose, onJob }: Props) {
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!job || job.stage !== 'running') return
    const timer = setTimeout(() => get<ExportJob>(`/exports/${job.id}`).then(onJob).catch((e) => setError(message(e))), 300)
    return () => clearTimeout(timer)
  }, [job, onJob])

  const id = job?.id
  useEffect(() => {
    if (!id) return
    const timer = setTimeout(() => send('PUT', `/exports/${id}/caption`, { caption }).catch((e) => setError(message(e))), 400)
    return () => clearTimeout(timer)
  }, [id, caption])

  const copy = async () => {
    const area = document.getElementById('testo') as HTMLTextAreaElement
    try { await navigator.clipboard.writeText(caption) } catch { area.select(); document.execCommand('copy') }
    setCopied(true)
    setTimeout(() => setCopied(false), 1800)
  }
  const running = job?.stage === 'running'
  const many = (job?.total ?? 1) > 1
  return (
    <Dialog open={!!job} onOpenChange={(open) => !open && !running && onClose()}>
      <DialogContent className="grid-cols-[minmax(0,1fr)] sm:max-w-lg" showCloseButton={!running} onInteractOutside={(e) => running && e.preventDefault()}>
        <DialogHeader>
          <DialogTitle className="text-xl">
            {running ? (many ? `Creo il reel ${Math.min(job.done + 1, job.total)} di ${job.total}` : 'Creo il reel') : job?.stage === 'error' ? 'Il reel non è riuscito' : many ? 'Reel pronti' : 'Reel pronto'}
          </DialogTitle>
          <DialogDescription>
            {running ? 'Intanto puoi sistemare il testo del post.' : job?.stage === 'error' ? job.error : many ? 'Mandali sul telefono, caricali su Instagram e incolla il testo.' : 'Mandalo sul telefono, caricalo su Instagram e incolla il testo.'}
          </DialogDescription>
        </DialogHeader>
        {running && <Progress value={job.progress * 100} className="h-1.5" aria-label="Avanzamento" />}
        {job?.stage === 'ready' && (
          <ul className="divide-y rounded-lg border">
            {job.files.map((file) => (
              <li key={file} className="flex items-center gap-2 px-3 py-2 text-sm">
                <Check className="size-4 shrink-0 text-primary" aria-hidden />
                <span className="min-w-0 flex-1 truncate">{file.split(/[\\/]/).pop()}</span>
              </li>
            ))}
          </ul>
        )}
        {job?.stage !== 'error' && (
          <div className="grid gap-1.5">
            <Label htmlFor="testo">Testo del post</Label>
            <Textarea id="testo" rows={7} value={caption} onChange={(e) => onCaption(e.target.value)} className="resize-none" />
          </div>
        )}
        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
        {job?.stage === 'ready' && (
          <div className="flex justify-end gap-2">
            <Button size="lg" variant="outline" onClick={copy}>{copied ? <Check /> : <Copy />}{copied ? 'Copiato' : 'Copia il testo'}</Button>
            <Button size="lg" onClick={() => send('POST', '/open', { path: job.files.length === 1 ? job.files[0] : job.folder }).catch((e) => setError(message(e)))}>
              <FolderOpen />Apri la cartella
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
