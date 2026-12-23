import { useEffect, useRef, useState } from 'react'
import type { Session, Status } from './api'

export const CLASS_LABELS: Record<string, string> = { car: 'Voiture', motorcycle: 'Moto', bus: 'Bus', truck: 'Camion', vehicle: 'Véhicule' }
export const classLabel = (c: string) => CLASS_LABELS[c] ?? c

/** Libellé de statut façon tableau des départs, et sa couleur. */
export function statusText(s: Session): { text: string; tone: 'amber' | 'red' | 'soft' | '' } {
  const st: Status = s.status
  if (st === 'running') return { text: `En cours ${Math.round((s.progress ?? 0) * 100)} %`, tone: 'amber' }
  if (st === 'stopping') return { text: 'Arrêt demandé', tone: 'amber' }
  if (st === 'queued') return { text: s.queue_position ? `En file, ${ordinal(s.queue_position)}` : 'En file', tone: 'amber' }
  if (st === 'done') return { text: 'Terminée', tone: '' }
  if (st === 'stopped') return { text: 'Arrêtée', tone: 'soft' }
  return { text: 'Erreur', tone: 'red' }
}

export const isActive = (s: { status: Status }) => s.status === 'running' || s.status === 'stopping'
export const isFinished = (s: { status: Status }) => s.status === 'done' || s.status === 'stopped' || s.status === 'error'

export const ordinal = (n: number) => (n === 1 ? '1re' : `${n}e`)
export const pad3 = (n: number) => String(n).padStart(3, '0')

export function duration(seconds: number | null | undefined): string {
  if (seconds == null) return '—'
  const s = Math.round(seconds)
  if (s < 60) return `${s} s`
  const m = Math.floor(s / 60)
  return `${m} min ${String(s % 60).padStart(2, '0')} s`
}

/** Instant dans la vidéo, 83.4 -> « 1:23 ». */
export function clock(seconds: number): string {
  const s = Math.floor(seconds)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

export function dateTime(iso: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}

export const videoSeconds = (s: Session) => (s.fps ? (s.frames_done ?? 0) / s.fps : null)

export function speed(v: number | null | undefined, estimate: boolean): string {
  if (v == null) return 'Vitesse non mesurée'
  return `${estimate ? '≈ ' : ''}${Math.round(v)} km/h`
}

/** Appelle `load` tout de suite puis toutes les `ms` millisecondes (0 = une seule fois). */
export function usePoll<T>(load: () => Promise<T>, ms: number, deps: unknown[]): { data: T | null; error: string | null; reload: () => void } {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tick, setTick] = useState(0)
  const loadRef = useRef(load)
  loadRef.current = load

  useEffect(() => {
    let alive = true
    const run = () =>
      loadRef.current().then(
        (d) => { if (alive) { setData(d); setError(null) } },
        (e: Error) => { if (alive) setError(e.message) },
      )
    run()
    const timer = ms > 0 ? window.setInterval(run, ms) : undefined
    return () => { alive = false; window.clearInterval(timer) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, ms, tick])

  return { data, error, reload: () => setTick((t) => t + 1) }
}

/** Analyses terminées pas encore ouvertes : elles restent signalées jusqu'à ce qu'on les voie. */
const SEEN_KEY = 'vigie.seen'
export function seenIds(): Set<string> {
  try { return new Set(JSON.parse(localStorage.getItem(SEEN_KEY) ?? '[]')) } catch { return new Set() }
}
export function markSeen(id: string) {
  try {
    const ids = seenIds()
    ids.add(id)
    localStorage.setItem(SEEN_KEY, JSON.stringify([...ids]))
  } catch { /* stockage indisponible : le signal reste, sans gravité */ }
}

/** Tableau vide stable : évite de recalculer les mémos à chaque rendu tant que rien n'est chargé. */
export const NONE: never[] = []
