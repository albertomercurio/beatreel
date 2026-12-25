import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import type { Project } from '@/lib/api'

const TEXT: Record<string, [string, string]> = {
  queued: ['One moment', 'Getting things ready.'],
  upload: ['Loading the video', 'Everything stays on your computer.'],
  download: ['Downloading the video', 'It depends on your connection, usually less than a minute.'],
  audio: ['Reading the audio', 'Separating it from the video.'],
  beats: ['Listening to the beat', 'Looking for the tempo, the bars and the strongest moments.'],
}

export function Working({ project, uploading, onCancel }: { project: Project | null; uploading: number | null; onCancel: () => void }) {
  const [title, detail] = TEXT[uploading !== null ? 'upload' : (project?.stage ?? 'queued')] ?? TEXT.queued
  const value = uploading ?? project?.progress ?? null
  return (
    <main className="grid flex-1 place-items-center px-6 pb-16" aria-live="polite">
      <div className="w-full max-w-md">
        <h1 className="wide text-4xl">{title}</h1>
        <p className="mt-2 text-muted-foreground">{detail}</p>
        <div className="mt-8 h-1.5">
          {value === null ? (
            <div className="h-1.5 overflow-hidden rounded-full bg-muted" role="progressbar" aria-label={title}>
              <div className="h-full w-1/3 animate-[slide_1.3s_ease-in-out_infinite] rounded-full bg-primary" />
            </div>
          ) : (
            <Progress value={value * 100} className="h-1.5" aria-label={title} />
          )}
        </div>
        <Button variant="ghost" className="mt-8 -ml-2.5" onClick={onCancel}>Cancel</Button>
      </div>
    </main>
  )
}
