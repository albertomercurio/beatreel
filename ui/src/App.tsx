import { Settings2 } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { SettingsDialog } from '@/components/SettingsDialog'
import { Button } from '@/components/ui/button'
import { get, message, opened, send, upload, type Layout, type Project, type Settings } from '@/lib/api'
import { Editor } from '@/screens/Editor'
import { Home } from '@/screens/Home'
import { Working } from '@/screens/Working'

export default function App() {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [project, setProject] = useState<Project | null>(null)
  const [uploading, setUploading] = useState<number | null>(null)
  const [error, setError] = useState('')
  const current = useRef('') // un progetto abbandonato non deve tornare a galla

  useEffect(() => {
    get<Settings>('/settings').then((s) => {
      setSettings(s)
      if (!s.configured) setSettingsOpen(true)
    }).catch((e) => setError(message(e)))
  }, [])

  const refresh = useCallback(async (id: string) => {
    const state = await get<Project>(`/projects/${id}`)
    if (current.current !== id) return
    if (state.stage === 'error') {
      current.current = ''
      setProject(null)
      setError(state.error ?? 'Analisi non riuscita.')
    } else setProject(state)
  }, [])

  // la prova automatica apre la finestra su un pezzo già analizzato
  useEffect(() => {
    if (!opened) return
    current.current = opened
    refresh(opened).catch((e) => setError(message(e)))
  }, [refresh])

  const waiting = project && (project.stage !== 'ready' || (!project.proxy && !project.proxy_error))
  useEffect(() => {
    if (!project || !waiting) return
    const timer = setTimeout(() => refresh(project.id).catch((e) => setError(message(e))), 400)
    return () => clearTimeout(timer)
  }, [project, waiting, refresh])

  const start = useCallback(async (source: string | File) => {
    setError('')
    const ticket = (current.current = crypto.randomUUID())
    try {
      let path = source
      if (path instanceof File) {
        setUploading(0)
        path = await upload(path, setUploading)
        setUploading(null)
      }
      const { id } = await send<{ id: string }>('POST', '/projects', { source: path })
      if (current.current !== ticket) return
      current.current = id
      await refresh(id)
    } catch (e) {
      setUploading(null)
      setError(message(e))
    }
  }, [refresh])

  const reset = () => {
    current.current = ''
    setProject(null)
    setUploading(null)
    setError('')
  }

  const saveSettings = async (next: Settings) => {
    setSettings(await send<Settings>('PUT', '/settings', next))
    setSettingsOpen(false)
    if (project?.stage === 'ready') await refresh(project.id)
  }

  // il prossimo video parte dall'ultimo formato usato
  const rememberLayout = (layout: Layout) => {
    if (settings) send<Settings>('PUT', '/settings', { ...settings, layout }).then(setSettings).catch(() => {})
  }

  const gear = (
    <Button variant="ghost" size="icon-lg" aria-label="Impostazioni" onClick={() => setSettingsOpen(true)}>
      <Settings2 />
    </Button>
  )

  return (
    <div className="flex h-dvh flex-col">
      {project?.stage === 'ready' && settings ? (
        <Editor key={project.id} project={project} settings={settings} gear={gear} onNew={reset} onProject={setProject} onLayout={rememberLayout} />
      ) : project || uploading !== null ? (
        <Working project={project} uploading={uploading} onCancel={reset} />
      ) : (
        <Home gear={gear} error={error} onStart={start} />
      )}
      {settings && (
        <SettingsDialog open={settingsOpen} onOpenChange={setSettingsOpen} settings={settings} onSave={saveSettings} />
      )}
    </div>
  )
}
