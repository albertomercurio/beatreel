export type Layout = 'full' | 'crop'
export type Box = { x: number; y: number; w: number; h: number }

export type Pick = { start_bar: number; bars: number; start: number; end: number; score: number; reasons: string[] }

export type Project = {
  id: string
  stage: 'queued' | 'download' | 'audio' | 'beats' | 'ready' | 'error'
  progress: number | null
  error: string | null
  proxy: boolean
  proxy_error: string | null
  track: { name: string; artists: string; key: string | null; title: string }
  grid: { bpm: number; bar: number; first_bar: number; n_bars: number; end_bar: number; declared_bpm: number | null; declared_ok: boolean }
  levels: number[]
  has_video: boolean
  texts: { title: string; subtitle: string; footer: string; caption: string }
}

export type Look = { layout: Layout; shift: number; title: string; subtitle: string; footer: string; wave: boolean }
export type Wave = { fps: number; start: number; end: number; levels: number[][] }
export type ExportJob = {
  id: string; total: number; done: number; progress: number
  stage: 'running' | 'ready' | 'error'; error: string | null; folder: string; files: string[]
}
export type Settings = {
  handle: string; producer: string; link: string; hashtags: string
  color: string; layout: Layout; output: string; configured: boolean
}

// La chiave arriva nell'indirizzo all'avvio: la si toglie subito dalla vista.
const params = new URLSearchParams(location.search)
const key = params.get('k') ?? sessionStorage.getItem('k') ?? ''
sessionStorage.setItem('k', key)
export const opened = params.get('p')
if (params.has('k')) history.replaceState(null, '', location.pathname)

type Query = Record<string, string | number | boolean>

export function url(path: string, query: Query = {}) {
  const all = new URLSearchParams({ k: key })
  for (const [name, value] of Object.entries(query)) all.set(name, String(value))
  return `/api${path}?${all}`
}

async function read<T>(reply: Response): Promise<T> {
  const data = await reply.json().catch(() => null)
  if (reply.ok) return data as T
  const detail = data?.detail
  throw new Error(typeof detail === 'string' ? detail : 'Qualcosa non ha funzionato. Riprova.')
}

const headers = { 'X-Beatreel': key, 'Content-Type': 'application/json' }

export const get = <T>(path: string, query: Query = {}) => fetch(url(path, query)).then((r) => read<T>(r))
export const send = <T>(method: 'POST' | 'PUT', path: string, body: unknown) =>
  fetch(`/api${path}`, { method, headers, body: JSON.stringify(body) }).then((r) => read<T>(r))

export function upload(file: File, onProgress: (value: number) => void) {
  return new Promise<string>((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('POST', url('/upload', { name: file.name }))
    request.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total)
    request.onload = () => (request.status === 200 ? resolve(JSON.parse(request.responseText).path) : reject(new Error('Non riesco a leggere il file.')))
    request.onerror = () => reject(new Error('Non riesco a leggere il file.'))
    request.send(file)
  })
}

export const clock = (seconds: number) => {
  const s = Math.round(seconds)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
export const message = (error: unknown) => (error instanceof Error ? error.message : String(error))
