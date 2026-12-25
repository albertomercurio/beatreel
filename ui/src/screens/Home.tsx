import { FileVideo, Link2 } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'

type Props = { gear: ReactNode; error: string; onStart: (source: string | File) => void }

export function Home({ gear, error, onStart }: Props) {
  const [link, setLink] = useState('')
  const [problem, setProblem] = useState('')
  const [dragging, setDragging] = useState(false)
  const picker = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const over = (e: DragEvent) => { e.preventDefault(); setDragging(true) }
    const leave = (e: DragEvent) => { if (!e.relatedTarget) setDragging(false) }
    const drop = (e: DragEvent) => {
      e.preventDefault()
      setDragging(false)
      const file = e.dataTransfer?.files[0]
      if (file) onStart(file)
    }
    window.addEventListener('dragover', over)
    window.addEventListener('dragleave', leave)
    window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragover', over)
      window.removeEventListener('dragleave', leave)
      window.removeEventListener('drop', drop)
    }
  }, [onStart])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const value = link.trim()
    if (!/^(https?:\/\/)?(www\.|m\.|music\.)?(youtube\.com|youtu\.be)\/\S+/i.test(value)) {
      setProblem(value ? 'Questo non sembra un link di YouTube.' : 'Incolla prima il link di un video.')
      return
    }
    onStart(/^https?:/i.test(value) ? value : `https://${value}`)
  }
  const shown = problem || error

  return (
    <>
      <header className="flex h-14 shrink-0 items-center justify-between px-5">
        <span className="wide text-lg">Beatreel</span>
        {gear}
      </header>
      <main className="grid flex-1 place-items-center px-6 pb-20">
        <div className="w-full max-w-xl">
          <h1 className="wide text-5xl leading-[1.02] text-balance">Quale beat diventa un reel?</h1>
          <form onSubmit={submit} className="mt-8 flex gap-2" noValidate>
            <div className="relative flex-1">
              <Link2 className="pointer-events-none absolute top-1/2 left-3.5 size-4.5 -translate-y-1/2 text-muted-foreground" aria-hidden />
              <Input
                autoFocus value={link} placeholder="Incolla il link di YouTube" aria-label="Link di YouTube"
                aria-invalid={!!problem} aria-describedby="problema" className="h-12 bg-card pl-10 text-base md:text-base"
                onChange={(e) => { setLink(e.target.value); setProblem('') }}
              />
            </div>
            <Button type="submit" className="h-12 px-5 text-base">Trova i momenti</Button>
          </form>
          <p id="problema" role="alert" className="mt-3 min-h-6 text-sm whitespace-pre-line text-destructive">{shown}</p>
          <button
            type="button" onClick={() => picker.current?.click()}
            className={cn(
              'mt-3 flex w-full items-center gap-4 rounded-xl border border-dashed border-input px-5 py-5 text-left transition-colors hover:border-foreground/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none',
              dragging && 'border-solid border-primary bg-primary/8',
            )}
          >
            <FileVideo className="size-6 shrink-0 text-muted-foreground" aria-hidden />
            <span>
              <span className="block font-medium">{dragging ? 'Lascialo qui' : 'Oppure usa il video originale'}</span>
              <span className="block text-sm text-muted-foreground">Trascinalo nella finestra o clicca per sceglierlo. La qualità è migliore di YouTube.</span>
            </span>
          </button>
          <input
            ref={picker} type="file" accept="video/*,audio/*,.mkv" hidden
            onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ''; if (file) onStart(file) }}
          />
        </div>
      </main>
    </>
  )
}
