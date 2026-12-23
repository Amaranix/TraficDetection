// Client de l'API FastAPI (src/api.py). Toutes les coordonnées sont normalisées entre 0 et 1.

export type Point = [number, number]
export type Direction = 'IN' | 'OUT'
export type Method = 'yolo' | 'classical'
export type Status = 'queued' | 'running' | 'stopping' | 'stopped' | 'done' | 'error'

export interface LineSpec {
  name: string
  start: Point
  end: Point
  expected_direction: Direction | null
  crossing_cooldown_frames?: number
}
export interface ZoneSpec { name: string; points: Point[] }

export interface Defaults {
  lines: LineSpec[]
  roi: Point[]
  zones: ZoneSpec[]
  confidence: number
  speed_limit: number | null
  blur_plates: boolean
  blur_people: boolean
  method: Method
}

export interface Video { name: string; size_mb: number; modified: string }
export interface VideoInfo { name: string; width: number; height: number; fps: number; frames: number; duration_s: number }

export interface Session {
  id: string
  number: number
  video: string
  status: Status
  progress: number | null
  frames_done: number | null
  total_frames: number | null
  fps: number | null
  speed_is_estimate: number | null
  started_at: string | null
  finished_at: string | null
  error: string | null
  total_in?: number | null
  total_out?: number | null
  queue_position?: number | null
}

export interface InOut { IN: number; OUT: number }
export interface SessionDetail extends Session {
  stats: { total_in: number; total_out: number; total_events: number; avg_speed: number | null }
  per_line: Record<string, InOut>
  per_class: Record<string, InOut>
  level: Level | null
  alerts: number
  eta_s: number | null
  files: string[]
  lines: string[]
  zones: string[]
  method: Method
}

export type Level = 'fluide' | 'dense' | 'bouché'
export interface CrossingEvent {
  frame_id: number; timestamp_s: number; track_id: number; class_name: string
  direction: Direction; speed_kmh: number | null; line_name: string
}
export interface Alert { t_s: number; kind: 'vitesse' | 'contresens' | 'congestion'; track_id: number | null; line_name: string | null; detail: string }
export interface Sample { t_s: number; vehicles: number; occupancy: number; mean_speed: number | null; level: Level }
export interface OdRow { origin: string; destination: string; class_name: string; count: number }
export interface QueueSummary { max_stopped: number; vehicles_waited: number; mean_wait_s: number | null; max_wait_s: number | null }
export interface Queues {
  summary: Record<string, QueueSummary>
  samples: { t_s: number; zone: string; stopped: number }[]
  waits: { zone: string; track_id: number; class_name: string; start_s: number; wait_s: number }[]
}

export interface NewSession {
  video: string
  lines: LineSpec[]
  roi: Point[]
  zones: ZoneSpec[]
  confidence: number
  speed_limit: number | null
  blur_plates: boolean
  blur_people: boolean
  method: Method
}

export class ApiError extends Error {
  readonly messages: string[]
  constructor(messages: string[]) {
    super(messages.join(' '))
    this.messages = messages
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, init)
  } catch {
    throw new ApiError(["Le serveur Vigie ne répond pas. Vérifiez qu'il est lancé."])
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    const detail = body?.detail
    throw new ApiError(Array.isArray(detail) ? detail.map(String) : [detail ? String(detail) : `Erreur ${res.status}`])
  }
  return res.json() as Promise<T>
}

const json = (body: unknown): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export const api = {
  videos: () => request<Video[]>('/api/videos'),
  videoInfo: (name: string) => request<VideoInfo>(`/api/videos/${encodeURIComponent(name)}/info`),
  frameUrl: (name: string) => `/api/videos/${encodeURIComponent(name)}/frame.jpg`,
  defaults: () => request<Defaults>('/api/defaults'),
  sessions: () => request<Session[]>('/api/sessions'),
  session: (id: string) => request<SessionDetail>(`/api/sessions/${id}`),
  createSession: (body: NewSession) => request<SessionDetail>('/api/sessions', json(body)),
  stop: (id: string) => request<SessionDetail>(`/api/sessions/${id}/stop`, { method: 'POST' }),
  events: (id: string) => request<CrossingEvent[]>(`/api/sessions/${id}/events`),
  alerts: (id: string) => request<Alert[]>(`/api/sessions/${id}/alerts`),
  samples: (id: string) => request<Sample[]>(`/api/sessions/${id}/samples`),
  od: (id: string) => request<OdRow[]>(`/api/sessions/${id}/od`),
  queues: (id: string) => request<Queues>(`/api/sessions/${id}/queues`),
  fileUrl: (id: string, key: string) => `/api/sessions/${id}/files/${key}`,
}

/** Envoi d'une vidéo avec suivi de progression (fetch ne donne pas l'avancement de l'envoi). */
export function uploadVideo(file: File, onProgress: (ratio: number) => void): Promise<{ name: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    const form = new FormData()
    form.append('file', file)
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total)
    xhr.onload = () => {
      const body = JSON.parse(xhr.responseText || '{}')
      if (xhr.status >= 200 && xhr.status < 300) resolve(body)
      else reject(new ApiError([String(body.detail ?? `Erreur ${xhr.status}`)]))
    }
    xhr.onerror = () => reject(new ApiError(["L'envoi a échoué : connexion au serveur perdue."]))
    xhr.open('POST', '/api/videos')
    xhr.send(form)
  })
}
