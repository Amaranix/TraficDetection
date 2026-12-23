import { useState } from 'react'
import { Square } from 'lucide-react'
import { api, type SessionDetail } from '../api'
import { Flap } from './Flap'
import { duration, speed } from '../lib'

const LEVEL_TONE: Record<string, string> = { fluide: 'st-green', dense: 'st-amber', 'bouché': 'st-red' }

/** Analyse en cours : image annotée en direct, compteurs à palettes par ligne, progression. */
export function LivePanel({ session, tick }: { session: SessionDetail; tick: number }) {
  const [stopping, setStopping] = useState(false)
  const estimate = session.speed_is_estimate !== 0
  const lines = session.lines.length ? session.lines : Object.keys(session.per_line)
  const progress = session.progress ?? 0
  const lit = Math.round(progress * 24)
  const hasPreview = session.files.includes('preview')

  const stop = async () => {
    setStopping(true)
    try { await api.stop(session.id) } finally { setStopping(false) }
  }

  return (
    <section className="live" aria-label="Analyse en cours">
      <div className="screen">
        {hasPreview ? (
          <img src={`${api.fileUrl(session.id, 'preview')}?t=${tick}`} alt={`Image annotée en cours d'analyse, ${session.video}`} />
        ) : (
          <div className="board-empty" style={{ aspectRatio: '16 / 9', display: 'grid', placeItems: 'center' }}>Chargement du modèle de détection</div>
        )}
        <div className="screen-bar">
          <span>Image {session.frames_done ?? 0} / {session.total_frames ?? '…'}</span>
          <span>{session.eta_s != null ? `${duration(session.eta_s)} restantes` : 'Calcul du temps restant'}</span>
        </div>
      </div>

      <div className="board">
        <div className="board-title"><span>Passages par ligne</span><span>{Math.round(progress * 100)} %</span></div>
        <div className="cells" role="progressbar" aria-label="Progression de l'analyse" aria-valuenow={Math.round(progress * 100)} aria-valuemin={0} aria-valuemax={100}>
          {Array.from({ length: 24 }, (_, i) => <i key={i} className={i < lit ? 'on' : ''} />)}
        </div>
        <div style={{ marginTop: 18 }}>
          {lines.map((name) => {
            const c = session.per_line[name] ?? { IN: 0, OUT: 0 }
            return (
              <div className="counter-line" key={name}>
                <span className="counter-name">{name}</span>
                <div className="counter-pair">
                  <div><label>IN</label><Flap value={c.IN} cells={3} size="lg" label={`${c.IN} entrées`} /></div>
                  <div><label>OUT</label><Flap value={c.OUT} cells={3} size="lg" label={`${c.OUT} sorties`} /></div>
                </div>
              </div>
            )
          })}
          <div className="counter-line">
            <span className="counter-name">Trafic</span>
            <div className="traffic">
              <span className={session.level ? LEVEL_TONE[session.level] : 'st-soft'}>{session.level ?? 'En attente'}</span>
              <span className={session.stats.avg_speed == null ? 'st-soft' : undefined}>{speed(session.stats.avg_speed, estimate)}</span>
              <span className={session.alerts ? 'st-amber' : 'st-soft'}>{session.alerts} alerte{session.alerts > 1 ? 's' : ''}</span>
            </div>
          </div>
        </div>
        <div className="row" style={{ marginTop: 16 }}>
          {session.status === 'stopping' ? (
            <span className="st-amber" style={{ fontFamily: 'var(--font-board)', letterSpacing: '0.1em', textTransform: 'uppercase' }}>Arrêt en cours, les résultats obtenus sont conservés</span>
          ) : (
            <button className="btn btn-board" onClick={stop} disabled={stopping}><Square />Arrêter l'analyse</button>
          )}
        </div>
      </div>
    </section>
  )
}
