import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, Bike, Bus, Car, Download, FileSpreadsheet, Play, Truck, X } from 'lucide-react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, type Alert, type CrossingEvent, type SessionDetail } from '../api'
import { Flap } from '../components/Flap'
import { LivePanel } from '../components/LivePanel'
import { NONE, classLabel, clock, duration, isActive, markSeen, ordinal, pad3, speed, usePoll } from '../lib'

const TABS = ['Synthèse', 'Trajets', "Files d'attente", 'Événements', 'Fichiers'] as const
type Tab = (typeof TABS)[number]

const CLASS_ICONS: Record<string, typeof Car> = { car: Car, motorcycle: Bike, bus: Bus, truck: Truck }
const AXIS = { stroke: '#A2A5AA', fontSize: 13, tickLine: false, axisLine: { stroke: '#24262A' } }
const TOOLTIP = { contentStyle: { background: '#18191C', border: '1px solid #24262A', borderRadius: 4, color: '#F2F2F2' }, cursor: { fill: 'rgba(255,255,255,0.06)' } }

export function AnalysisPage() {
  const { id = '' } = useParams()
  const detail = usePoll(() => api.session(id), 1500, [id])
  const s = detail.data
  const active = s ? isActive(s) || s.status === 'queued' : true
  const [tab, setTab] = useState<Tab>('Synthèse')

  useEffect(() => { if (s && !active) markSeen(s.id) }, [s, active])

  if (detail.error && !s) return <main className="page"><div className="notice error" role="alert"><AlertTriangle />{detail.error}</div></main>
  if (!s) return <main className="page"><p className="muted">Chargement…</p></main>

  return (
    <main className="page">
      <div className="page-head">
        <h1 className="page-title" style={{ display: 'flex', gap: 18, alignItems: 'center', flexWrap: 'wrap' }}>
          <span className="board" style={{ padding: 6, borderWidth: 3 }}><Flap value={`N${pad3(s.number)}`} size="sm" label={`Analyse numéro ${s.number}`} /></span>
          <span>{s.video}<small>{s.status === 'queued' ? 'En attente dans la file' : s.started_at ? `Lancée le ${new Date(s.started_at).toLocaleString('fr-FR')}, méthode ${s.method === 'classical' ? 'classique (MOG2)' : 'YOLOv8'}` : ''}</small></span>
        </h1>
        {s.status === 'queued' && <button className="btn btn-danger" onClick={() => api.stop(s.id).then(detail.reload)}><X />Retirer de la file</button>}
      </div>

      {s.status === 'queued' && (
        <section className="board"><div className="board-empty">
          En file, {ordinal(s.queue_position ?? 1)} position. Elle démarrera automatiquement à la fin de l'analyse en cours.
        </div></section>
      )}
      {isActive(s) && <LivePanel session={s} tick={Math.floor(Date.now() / 1500)} />}
      {!active && <Results s={s} tab={tab} setTab={setTab} />}
    </main>
  )
}

function Results({ s, tab, setTab }: { s: SessionDetail; tab: Tab; setTab: (t: Tab) => void }) {
  const estimate = s.speed_is_estimate !== 0
  return (
    <>
      {s.status === 'error' && <div className="notice error" role="alert"><AlertTriangle /><div><strong>L'analyse a échoué.</strong> {s.error}</div></div>}
      {s.status === 'stopped' && <div className="notice warn"><AlertTriangle />Analyse arrêtée avant la fin : {s.frames_done ?? 0} images analysées sur {s.total_frames ?? '?'}. Les résultats portent sur cette partie.</div>}

      <section className="board" aria-label="Totaux">
        <div className="strip">
          <div><label>Entrées</label><Flap value={s.stats.total_in} cells={3} size="md" /></div>
          <div><label>Sorties</label><Flap value={s.stats.total_out} cells={3} size="md" /></div>
          <div><label>Vitesse au passage{estimate ? ', estimée' : ''}</label><Flap value={s.stats.avg_speed != null ? `${Math.round(s.stats.avg_speed)}` : '--'} cells={3} size="md" label={speed(s.stats.avg_speed, estimate)} /><span className="st-soft" style={{ marginLeft: 8, fontFamily: 'var(--font-board)' }}>KM/H</span></div>
          <div><label>Alertes</label><Flap value={s.alerts} cells={2} size="md" className={s.alerts ? 'st-amber' : ''} /></div>
        </div>
      </section>

      <div className="tabs" role="tablist" aria-label="Résultats">
        {TABS.map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}>
            {t}{t === 'Événements' && s.alerts > 0 && <span className="badge" aria-label={`${s.alerts} alertes`}>{s.alerts}</span>}
          </button>
        ))}
      </div>
      <div role="tabpanel" aria-label={tab}>
        {tab === 'Synthèse' && <Summary s={s} />}
        {tab === 'Trajets' && <Trips s={s} />}
        {tab === "Files d'attente" && <QueuesTab s={s} />}
        {tab === 'Événements' && <Events s={s} />}
        {tab === 'Fichiers' && <Files s={s} />}
      </div>
    </>
  )
}

function Summary({ s }: { s: SessionDetail }) {
  const events = usePoll(() => api.events(s.id), 0, [s.id]).data ?? NONE
  const samples = usePoll(() => api.samples(s.id), 0, [s.id]).data ?? NONE
  const seconds = s.fps ? (s.frames_done ?? 0) / s.fps : 0
  const bucket = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600].find((b) => seconds / b <= 24) ?? 900

  const perTime = useMemo(() => {
    const rows = new Map<number, { t: number; IN: number; OUT: number }>()
    for (let t = 0; t <= seconds; t += bucket) rows.set(t, { t, IN: 0, OUT: 0 })
    for (const e of events) {
      const t = Math.floor(e.timestamp_s / bucket) * bucket
      const r = rows.get(t) ?? { t, IN: 0, OUT: 0 }
      r[e.direction]++
      rows.set(t, r)
    }
    return [...rows.values()].sort((a, b) => a.t - b.t)
  }, [events, bucket, seconds])

  const speeds = useMemo(() => {
    const bins = new Map<number, number>()
    for (const e of events) if (e.speed_kmh != null) bins.set(Math.floor(e.speed_kmh / 10) * 10, (bins.get(Math.floor(e.speed_kmh / 10) * 10) ?? 0) + 1)
    return [...bins.entries()].sort((a, b) => a[0] - b[0]).map(([v, n]) => ({ tranche: `${v}-${v + 10}`, n }))
  }, [events])

  return (
    <div className="stack">
      <div className="grid-2">
        <section className="board">
          <div className="board-title"><span>Par ligne</span></div>
          <table className="board-table">
            <thead><tr><th>Ligne</th><th className="num">IN</th><th className="num">OUT</th><th className="num">Total</th></tr></thead>
            <tbody>{s.lines.map((name) => {
              const c = s.per_line[name] ?? { IN: 0, OUT: 0 }
              return <tr key={name}><td>{name}</td><td className="num">{c.IN}</td><td className="num">{c.OUT}</td><td className="num">{c.IN + c.OUT}</td></tr>
            })}</tbody>
          </table>
        </section>
        <section className="board">
          <div className="board-title"><span>Par type de véhicule</span></div>
          {Object.keys(s.per_class).length === 0 ? <div className="board-empty">Aucun passage</div> : (
            <table className="board-table">
              <thead><tr><th>Type</th><th className="num">IN</th><th className="num">OUT</th></tr></thead>
              <tbody>{Object.entries(s.per_class).map(([c, v]) => {
                const Icon = CLASS_ICONS[c] ?? Car
                return <tr key={c}><td><span className="row"><Icon size={20} />{classLabel(c)}</span></td><td className="num">{v.IN}</td><td className="num">{v.OUT}</td></tr>
              })}</tbody>
            </table>
          )}
        </section>
      </div>

      <section className="board">
        <div className="board-title"><span>Passages par tranche de {duration(bucket)}</span><span className="legend"><span style={{ color: '#F2F2F2' }}>IN</span><span style={{ color: '#8B9096' }}>OUT</span></span></div>
        <div className="chart"><ResponsiveContainer>
          <BarChart data={perTime} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
            <CartesianGrid stroke="#24262A" vertical={false} />
            <XAxis dataKey="t" tickFormatter={clock} {...AXIS} />
            <YAxis allowDecimals={false} {...AXIS} />
            <Tooltip {...TOOLTIP} labelFormatter={(t) => `À partir de ${clock(Number(t))}`} />
            <Bar dataKey="IN" stackId="d" fill="#F2F2F2" />
            <Bar dataKey="OUT" stackId="d" fill="#8B9096" />
          </BarChart>
        </ResponsiveContainer></div>
      </section>

      <div className="grid-2">
        <section className="board">
          <div className="board-title"><span>Véhicules dans la zone</span><span className="legend"><span className="st-green">Fluide</span><span className="st-amber">Dense</span><span className="st-red">Bouché</span></span></div>
          <div className="chart"><ResponsiveContainer>
            <AreaChart data={samples} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
              <defs>
                <linearGradient id="levels" x1="0" x2="1" y1="0" y2="0">
                  {levelStops(samples).map((st, i) => <stop key={i} offset={`${st.offset}%`} stopColor={st.color} />)}
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#24262A" vertical={false} />
              <XAxis dataKey="t_s" tickFormatter={clock} {...AXIS} />
              <YAxis allowDecimals={false} {...AXIS} />
              <Tooltip {...TOOLTIP} labelFormatter={(t) => clock(Number(t))} formatter={(v, _n, p) => [`${v} véhicules, ${p.payload.level}`, '']} />
              <Area type="stepAfter" dataKey="vehicles" stroke="url(#levels)" fill="url(#levels)" fillOpacity={0.25} strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer></div>
        </section>
        <section className="board">
          <div className="board-title"><span>Vitesse au passage{s.speed_is_estimate !== 0 ? ', estimée' : ''}</span><span>km/h</span></div>
          {speeds.length === 0 ? <div className="board-empty">Aucune vitesse mesurée</div> : (
            <div className="chart"><ResponsiveContainer>
              <BarChart data={speeds} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
                <CartesianGrid stroke="#24262A" vertical={false} />
                <XAxis dataKey="tranche" {...AXIS} />
                <YAxis allowDecimals={false} {...AXIS} />
                <Tooltip {...TOOLTIP} formatter={(v) => [`${v} véhicules`, '']} />
                <Bar dataKey="n" fill="#F2F2F2" />
              </BarChart>
            </ResponsiveContainer></div>
          )}
        </section>
      </div>
    </div>
  )
}

function Trips({ s }: { s: SessionDetail }) {
  const od = usePoll(() => api.od(s.id), 0, [s.id]).data
  const [cls, setCls] = useState('')
  if (!od) return <p className="muted">Chargement…</p>
  if (s.lines.length < 2) return <div className="notice"><AlertTriangle />Les trajets se mesurent entre plusieurs lignes : relancez une analyse avec au moins deux lignes, une sur chaque branche du carrefour.</div>
  const rows = od.filter((r) => !cls || r.class_name === cls)
  const count = (o: string, d: string) => rows.filter((r) => r.origin === o && r.destination === d).reduce((n, r) => n + r.count, 0)
  const max = Math.max(1, ...s.lines.flatMap((o) => s.lines.map((d) => count(o, d))))
  const classes = [...new Set(od.map((r) => r.class_name))]
  return (
    <div className="stack">
      <div className="row">
        <label className="field" style={{ width: 240 }}><span>Type de véhicule</span>
          <select className="select" value={cls} onChange={(e) => setCls(e.target.value)}>
            <option value="">Tous les types</option>
            {classes.map((c) => <option key={c} value={c}>{classLabel(c)}</option>)}
          </select>
        </label>
        <p className="muted prose">Chaque case compte les véhicules entrés par la ligne de la rangée et sortis par la ligne de la colonne. Un véhicule qui ne franchit qu'une ligne n'a pas de trajet connu.</p>
      </div>
      <section className="board" style={{ overflowX: 'auto' }}>
        <div className="board-title"><span>Origine, en rangée ; destination, en colonne</span></div>
        <table className="board-table od">
          <thead><tr><th>Depuis</th>{s.lines.map((d) => <th key={d}>{d}</th>)}</tr></thead>
          <tbody>{s.lines.map((o) => (
            <tr key={o}><td style={{ textAlign: 'left' }}>{o}</td>{s.lines.map((d) => {
              const n = count(o, d)
              return <td key={d} className={n ? undefined : 'zero'} style={n ? { color: '#F2F2F2', fontSize: 24, fontWeight: n === max ? 600 : 500 } : undefined}>{o === d ? '—' : n}</td>
            })}</tr>
          ))}</tbody>
        </table>
      </section>
    </div>
  )
}

function QueuesTab({ s }: { s: SessionDetail }) {
  const q = usePoll(() => api.queues(s.id), 0, [s.id]).data
  if (!q) return <p className="muted">Chargement…</p>
  if (s.zones.length === 0) return <div className="notice"><AlertTriangle />Aucune zone d'attente pour cette analyse. Dessinez une zone avant un feu dans une nouvelle analyse pour mesurer la file et le temps d'attente.</div>
  const series = seriesByZone(q.samples, s.zones)
  return (
    <div className="stack">
      <section className="board">
        <table className="board-table">
          <thead><tr><th>Zone</th><th className="num">File maximale</th><th className="num">Véhicules arrêtés</th><th className="num">Attente moyenne</th><th className="num">Attente maximale</th></tr></thead>
          <tbody>{s.zones.map((z) => {
            const v = q.summary[z]
            return <tr key={z}><td>{z}</td><td className="num">{v?.max_stopped ?? 0} véh.</td><td className="num">{v?.vehicles_waited ?? 0}</td><td className="num">{duration(v?.mean_wait_s)}</td><td className="num">{duration(v?.max_wait_s)}</td></tr>
          })}</tbody>
        </table>
      </section>
      <section className="board">
        <div className="board-title"><span>Véhicules arrêtés dans chaque zone</span></div>
        <div className="chart"><ResponsiveContainer>
          <LineChart data={series} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
            <CartesianGrid stroke="#24262A" vertical={false} />
            <XAxis dataKey="t" tickFormatter={clock} {...AXIS} />
            <YAxis allowDecimals={false} {...AXIS} />
            <Tooltip {...TOOLTIP} labelFormatter={(t) => clock(Number(t))} />
            {s.zones.map((z, i) => <Line key={z} type="stepAfter" dataKey={z} dot={false} strokeWidth={2} stroke={['#F2F2F2', '#8B9096', '#C9CCD1', '#5B5E63'][i % 4]} />)}
          </LineChart>
        </ResponsiveContainer></div>
      </section>
    </div>
  )
}

const LEVEL_COLOR = { fluide: '#3DBE6E', dense: '#FFB000', 'bouché': '#F04444' } as const

/** Arrêts de dégradé doublés à chaque changement de niveau : des aplats nets, sans mélange de couleurs. */
function levelStops(samples: { level: keyof typeof LEVEL_COLOR }[]) {
  const n = Math.max(samples.length - 1, 1)
  const stops: { offset: number; color: string }[] = []
  samples.forEach((p, i) => {
    const color = LEVEL_COLOR[p.level]
    const offset = (i / n) * 100
    if (i > 0 && samples[i - 1].level !== p.level) stops.push({ offset, color: LEVEL_COLOR[samples[i - 1].level] })
    stops.push({ offset, color })
  })
  return stops
}

function seriesByZone(samples: { t_s: number; zone: string; stopped: number }[], zones: string[]) {
  const rows = new Map<number, Record<string, number>>()
  for (const r of samples) rows.set(r.t_s, { ...(rows.get(r.t_s) ?? { t: r.t_s }), [r.zone]: r.stopped })
  return [...rows.values()].map((r) => ({ ...Object.fromEntries(zones.map((z) => [z, 0])), ...r }))
}

function Events({ s }: { s: SessionDetail }) {
  const events = usePoll(() => api.events(s.id), 0, [s.id]).data ?? NONE
  const alerts = usePoll(() => api.alerts(s.id), 0, [s.id]).data ?? NONE
  const video = useRef<HTMLVideoElement>(null)
  const [mode, setMode] = useState<'passages' | 'alertes'>('passages')
  const [filters, setFilters] = useState({ cls: '', dir: '', line: '', min: '' })
  const estimate = s.speed_is_estimate !== 0
  const hasVideo = s.files.includes('video')

  const seek = (t: number) => {
    const v = video.current
    if (!v) return
    v.currentTime = Math.max(0, t - 1.5)
    v.play().catch(() => undefined)
  }

  const shown: CrossingEvent[] = events.filter((e) =>
    (!filters.cls || e.class_name === filters.cls) && (!filters.dir || e.direction === filters.dir) &&
    (!filters.line || e.line_name === filters.line) && (!filters.min || (e.speed_kmh ?? -1) >= +filters.min))

  return (
    <div className="live">
      <div className="screen" style={{ position: 'sticky', top: 88 }}>
        {hasVideo
          ? <video ref={video} src={api.fileUrl(s.id, 'video')} controls preload="metadata" />
          : <div className="board-empty" style={{ aspectRatio: '16 / 9', display: 'grid', placeItems: 'center' }}>Vidéo annotée indisponible</div>}
        <div className="screen-bar"><span>Cliquez un événement pour le revoir</span><span>{hasVideo ? 'Vidéo floutée et annotée' : ''}</span></div>
      </div>

      <div className="stack" style={{ gap: 16 }}>
        <div className="segmented" role="group" aria-label="Type d'événement">
          <button aria-pressed={mode === 'passages'} onClick={() => setMode('passages')}>Passages ({events.length})</button>
          <button aria-pressed={mode === 'alertes'} onClick={() => setMode('alertes')}>Alertes ({alerts.length})</button>
        </div>

        {mode === 'passages' && (
          <div className="row">
            <select className="select" style={{ width: 'auto' }} aria-label="Type de véhicule" value={filters.cls} onChange={(e) => setFilters({ ...filters, cls: e.target.value })}>
              <option value="">Tous les types</option>{Object.keys(s.per_class).map((c) => <option key={c} value={c}>{classLabel(c)}</option>)}
            </select>
            <select className="select" style={{ width: 'auto' }} aria-label="Sens" value={filters.dir} onChange={(e) => setFilters({ ...filters, dir: e.target.value })}>
              <option value="">Les deux sens</option><option value="IN">IN</option><option value="OUT">OUT</option>
            </select>
            {s.lines.length > 1 && (
              <select className="select" style={{ width: 'auto' }} aria-label="Ligne" value={filters.line} onChange={(e) => setFilters({ ...filters, line: e.target.value })}>
                <option value="">Toutes les lignes</option>{s.lines.map((l) => <option key={l}>{l}</option>)}
              </select>
            )}
            <input className="input" style={{ width: 150 }} type="number" min={0} placeholder="Vitesse min." aria-label="Vitesse minimale en km/h"
                   value={filters.min} onChange={(e) => setFilters({ ...filters, min: e.target.value })} />
          </div>
        )}

        <section className="board" style={{ maxHeight: 560, overflowY: 'auto', padding: 10 }}>
          {mode === 'alertes' ? (
            alerts.length === 0 ? <div className="board-empty">Aucune alerte</div> : (
              <table className="board-table"><tbody>{alerts.map((a: Alert, i) => (
                <EventRow key={i} t={a.t_s} onSeek={seek} cells={[
                  <span className={a.kind === 'congestion' ? 'st-red' : 'st-amber'}>{a.kind}</span>,
                  <span className="text">{a.detail}</span>,
                ]} />
              ))}</tbody></table>
            )
          ) : shown.length === 0 ? <div className="board-empty">Aucun passage ne correspond aux filtres</div> : (
            <table className="board-table"><tbody>{shown.map((e) => {
              const Icon = CLASS_ICONS[e.class_name] ?? Car
              return <EventRow key={`${e.frame_id}-${e.track_id}-${e.line_name}`} t={e.timestamp_s} onSeek={seek} cells={[
                <span className="row"><Icon size={18} />{classLabel(e.class_name)}</span>,
                <span>{e.line_name} {e.direction}</span>,
                <span className={e.speed_kmh == null ? 'st-soft' : undefined}>{speed(e.speed_kmh, estimate)}</span>,
              ]} />
            })}</tbody></table>
          )}
        </section>
      </div>
    </div>
  )
}

function EventRow({ t, onSeek, cells }: { t: number; onSeek: (t: number) => void; cells: React.ReactNode[] }) {
  return (
    <tr className="link" tabIndex={0} onClick={() => onSeek(t)} onKeyDown={(e) => e.key === 'Enter' && onSeek(t)} aria-label={`Revoir à ${clock(t)}`}>
      <td><span className="row"><Play size={14} />{clock(t)}</span></td>
      {cells.map((c, i) => <td key={i}>{c}</td>)}
    </tr>
  )
}

function Files({ s }: { s: SessionDetail }) {
  const items: [string, string, typeof Download][] = [
    ['report', 'Rapport Excel', FileSpreadsheet], ['video', 'Vidéo annotée (MP4)', Download],
    ['csv', 'Passages (CSV)', Download], ['json', 'Résumé (JSON)', Download],
  ]
  return (
    <div className="stack">
      <div className="row">
        {items.filter(([k]) => k === 'report' || s.files.includes(k)).map(([k, label, Icon]) => (
          <a key={k} className={`btn${k === 'report' ? ' btn-primary' : ''}`} href={api.fileUrl(s.id, k)} download><Icon />{label}</a>
        ))}
      </div>
      {s.files.includes('heatmap') && (
        <section className="board">
          <div className="board-title"><span>Zones les plus fréquentées</span><span>Rouge : souvent ; bleu : rarement</span></div>
          <img src={api.fileUrl(s.id, 'heatmap')} alt="Carte de chaleur des trajectoires des véhicules" style={{ width: '100%', borderRadius: 3 }} />
        </section>
      )}
      <p className="muted"><Link to="/comparer">Comparer cette analyse avec une autre</Link></p>
    </div>
  )
}
