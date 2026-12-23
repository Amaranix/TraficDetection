import { useMemo, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type CrossingEvent, type SessionDetail } from '../api'
import { Flap } from '../components/Flap'
import { NONE, clock, duration, isFinished, pad3, speed, usePoll } from '../lib'

const COLORS = ['#F2F2F2', '#8B9096']
const MIN_SECONDS = 10 // en dessous, une seule tranche : pas de courbe
const seconds = (s: SessionDetail) => (s.fps ? (s.frames_done ?? 0) / s.fps : 0)
const AXIS = { stroke: '#A2A5AA', fontSize: 13, tickLine: false, axisLine: { stroke: '#24262A' } }

export function ComparePage() {
  const sessions = (usePoll(api.sessions, 0, []).data ?? NONE).filter((s) => isFinished(s) && s.status !== 'error')
  const [ids, setIds] = useState<[string, string]>(['', ''])
  const a = usePoll(() => (ids[0] ? api.session(ids[0]) : Promise.resolve(null)), 0, [ids[0]]).data
  const b = usePoll(() => (ids[1] ? api.session(ids[1]) : Promise.resolve(null)), 0, [ids[1]]).data
  const ea = usePoll(() => (ids[0] ? api.events(ids[0]) : Promise.resolve([])), 0, [ids[0]]).data ?? NONE
  const eb = usePoll(() => (ids[1] ? api.events(ids[1]) : Promise.resolve([])), 0, [ids[1]]).data ?? NONE
  const label = (s: SessionDetail) => `N° ${pad3(s.number)} ${s.video}`

  const longest = Math.max(a ? seconds(a) : 0, b ? seconds(b) : 0)
  // Tranches adaptées à la durée (5 s pour une vidéo de 10 s, 1 min pour 20 min) ; débit ramené à la minute
  const bucket = [5, 10, 15, 30, 60, 120, 300].find((t) => longest / t <= 20) ?? 600

  const perBucket = useMemo(() => {
    const rows = new Map<number, Record<string, number>>()
    const add = (s: SessionDetail, events: CrossingEvent[]) => {
      const key = label(s)
      const last = Math.max(0, Math.ceil(seconds(s) / bucket) - 1)
      for (let i = 0; i <= last; i++) rows.set(i * bucket, { t: i * bucket, ...rows.get(i * bucket), [key]: 0 })
      for (const e of events) {
        const r = rows.get(Math.floor(e.timestamp_s / bucket) * bucket)
        // La dernière tranche peut être incomplète : débit calculé sur sa durée réelle
        if (r) r[key] += 60 / Math.min(bucket, seconds(s) - r.t)
      }
    }
    if (a) add(a, ea)
    if (b) add(b, eb)
    return [...rows.values()].sort((x, y) => x.t - y.t)
  }, [a, b, ea, eb, bucket])

  return (
    <main className="page">
      <div className="page-head">
        <h1 className="page-title">Comparer deux analyses
          <small>Même carrefour à deux heures différentes, ou deux carrefours : les débits sont ramenés à la minute.</small>
        </h1>
      </div>

      {sessions.length < 2 ? (
        <div className="notice">Il faut au moins deux analyses terminées pour comparer.</div>
      ) : (
        <div className="grid-2">
          {[0, 1].map((k) => {
            const s = k === 0 ? a : b
            const minutes = s?.fps ? (s.frames_done ?? 0) / s.fps / 60 : 0
            const total = s ? s.stats.total_in + s.stats.total_out : 0
            return (
              <section key={k} className="stack" style={{ gap: 12 }}>
                <label className="field"><span>Analyse {k === 0 ? 'A' : 'B'}</span>
                  <select className="select" value={ids[k]} onChange={(e) => setIds(k === 0 ? [e.target.value, ids[1]] : [ids[0], e.target.value])}>
                    <option value="">Choisir une analyse</option>
                    {sessions.map((x) => <option key={x.id} value={x.id} disabled={x.id === ids[1 - k]}>N° {pad3(x.number)} {x.video}</option>)}
                  </select>
                </label>
                {s && (
                  <div className="board">
                    <div className="strip">
                      <div><label>Passages / min</label><Flap value={minutes ? (total / minutes).toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) : '--'} size="md" /></div>
                      <div><label>Entrées</label><Flap value={s.stats.total_in} size="md" /></div>
                      <div><label>Sorties</label><Flap value={s.stats.total_out} size="md" /></div>
                    </div>
                    <p className="st-soft" style={{ marginTop: 12, fontFamily: 'var(--font-board)', letterSpacing: '0.1em', textTransform: 'uppercase' }}>
                      {duration(minutes * 60)} analysées, vitesse au passage {speed(s.stats.avg_speed, s.speed_is_estimate !== 0)}
                    </p>
                  </div>
                )}
              </section>
            )
          })}
        </div>
      )}

      {a && b && longest < MIN_SECONDS && (
        <div className="notice">Moins de 10 secondes de vidéo analysées : la courbe des débits apparaît à partir de 10 secondes.</div>
      )}

      {a && b && longest >= MIN_SECONDS && (
        <section className="board">
          <div className="board-title"><span>Débit en passages par minute, par tranche de {duration(bucket)}</span></div>
          <div className="chart"><ResponsiveContainer>
            <LineChart data={perBucket} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
              <CartesianGrid stroke="#24262A" vertical={false} />
              <XAxis dataKey="t" tickFormatter={clock} {...AXIS} />
              <YAxis {...AXIS} />
              <Tooltip contentStyle={{ background: '#18191C', border: '1px solid #24262A', color: '#F2F2F2' }} labelFormatter={(t) => `À partir de ${clock(Number(t))}`} formatter={(v) => [`${Number(v).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} / min`]} />
              <Legend wrapperStyle={{ color: '#A2A5AA' }} />
              {[a, b].map((s, i) => <Line key={s.id} type="monotone" dataKey={label(s)} stroke={COLORS[i]} strokeWidth={2.5} dot={{ r: 3 }} connectNulls />)}
            </LineChart>
          </ResponsiveContainer></div>
        </section>
      )}
    </main>
  )
}
