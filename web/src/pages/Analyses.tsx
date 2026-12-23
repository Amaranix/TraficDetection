import { useMemo } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertTriangle, Plus } from 'lucide-react'
import { api } from '../api'
import { LivePanel } from '../components/LivePanel'
import { Flap } from '../components/Flap'
import { dateTime, duration, isActive, isFinished, pad3, seenIds, statusText, usePoll, videoSeconds } from '../lib'

export function AnalysesPage() {
  const navigate = useNavigate()
  const list = usePoll(api.sessions, 2000, [])
  const sessions = list.data ?? []
  const running = sessions.find(isActive)
  const live = usePoll(() => (running ? api.session(running.id) : Promise.resolve(null)), running ? 1500 : 0, [running?.id])
  const seen = useMemo(seenIds, [])
  const tick = Math.floor(Date.now() / 1500)

  return (
    <main className="page">
      <div className="page-head">
        <h1 className="page-title">Tableau des analyses
          <small>{running ? 'Une analyse tourne en ce moment. Les suivantes attendent leur tour.' : 'Aucune analyse en cours.'}</small>
        </h1>
        <Link to="/nouvelle" className="btn btn-primary"><Plus />Nouvelle analyse</Link>
      </div>

      {list.error && <div className="notice error" role="alert"><AlertTriangle />{list.error}</div>}

      {live.data && running && <LivePanel session={live.data} tick={tick} />}

      <section className="board" aria-labelledby="departs">
        <div className="board-title"><span id="departs">Départs</span><span>{sessions.length} analyse{sessions.length > 1 ? 's' : ''}</span></div>
        {list.data && sessions.length === 0 ? (
          <div className="board-empty">Aucune analyse pour l'instant. Ajoutez une vidéo pour lancer la première.</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table className="board-table">
              <thead>
                <tr>
                  <th className="hide-xs">N°</th><th>Vidéo</th><th>Statut</th>
                  <th className="num hide-sm">Entrées</th><th className="num hide-sm">Sorties</th>
                  <th className="num hide-sm">Durée analysée</th><th className="hide-sm">Début</th>
                </tr>
              </thead>
              <tbody>
                {sessions.map((s) => {
                  const st = statusText(s)
                  const fresh = isFinished(s) && !seen.has(s.id)
                  const open = () => navigate(`/analyses/${s.id}`)
                  return (
                    <tr key={s.id} className="link" tabIndex={0} onClick={open}
                        onKeyDown={(e) => e.key === 'Enter' && open()} aria-label={`Analyse ${s.number}, ${s.video}, ${st.text}`}>
                      <td className="hide-xs"><Flap value={pad3(s.number)} size="sm" className="flap-cell" /></td>
                      <td className="text video-cell">{s.video}</td>
                      <td>
                        <Flap value={st.text} size="sm" className={`flap-cell hide-xs${st.tone ? ` st-${st.tone}` : ''}`} />
                        <span className={`status-text show-xs${st.tone ? ` st-${st.tone}` : ''}`}>{st.text}</span>
                        {fresh && <span className="st-amber tag-new">Nouveau</span>}
                      </td>
                      <td className="num hide-sm"><Flap value={s.total_in ?? 0} cells={3} size="sm" className="flap-cell" /></td>
                      <td className="num hide-sm"><Flap value={s.total_out ?? 0} cells={3} size="sm" className="flap-cell" /></td>
                      <td className="num hide-sm">{duration(videoSeconds(s))}</td>
                      <td className="hide-sm">{dateTime(s.started_at)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  )
}
