import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AlertTriangle, ArrowLeftRight, Play, Trash2, Upload, Video as VideoIcon } from 'lucide-react'
import { ApiError, api, uploadVideo, type Defaults, type Method, type VideoInfo } from '../api'
import { Editor, type Layout, type Selection } from '../components/Editor'
import { dateTime, duration, usePoll } from '../lib'

export function NewAnalysisPage() {
  const [params, setParams] = useSearchParams()
  const video = params.get('video')
  return video
    ? <Setup video={video} onChangeVideo={() => setParams({})} />
    : <VideoPicker onPick={(name) => setParams({ video: name })} />
}

function VideoPicker({ onPick }: { onPick: (name: string) => void }) {
  const videos = usePoll(api.videos, 0, [])
  const [over, setOver] = useState(false)
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  const send = async (file: File | undefined) => {
    if (!file) return
    setError(null)
    setProgress(0)
    try {
      const { name } = await uploadVideo(file, setProgress)
      onPick(name)
    } catch (e) {
      setError((e as Error).message)
      setProgress(null)
    }
  }

  return (
    <main className="page">
      <div className="page-head">
        <h1 className="page-title">Nouvelle analyse
          <small>Choisissez la vidéo à analyser. Une caméra fixe, filmée en hauteur, donne les meilleurs résultats.</small>
        </h1>
      </div>

      <label className={`dropzone${over ? ' over' : ''}`}
             onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
             onDrop={(e) => { e.preventDefault(); setOver(false); send(e.dataTransfer.files[0]) }}>
        <Upload />
        {progress === null ? (
          <>
            <strong>Déposez une vidéo ici, ou cliquez pour la choisir</strong>
            <span className="muted">MP4, AVI, MOV ou MKV, jusqu'à 4 Go</span>
          </>
        ) : (
          <>
            <strong>Envoi en cours : {Math.round(progress * 100)} %</strong>
            <div className="cells" style={{ width: 'min(480px, 80vw)' }} aria-hidden="true">
              {Array.from({ length: 24 }, (_, i) => <i key={i} className={i < Math.round(progress * 24) ? 'on' : ''} />)}
            </div>
          </>
        )}
        <input type="file" accept=".mp4,.avi,.mov,.mkv,video/*" hidden onChange={(e) => send(e.target.files?.[0])} />
      </label>
      {error && <div className="notice error" role="alert"><AlertTriangle />{error}</div>}

      <section className="board" aria-labelledby="videos">
        <div className="board-title"><span id="videos">Vidéos déjà ajoutées</span></div>
        {videos.data?.length === 0 && <div className="board-empty">Aucune vidéo pour l'instant</div>}
        {!!videos.data?.length && (
          <table className="board-table">
            <thead><tr><th>Vidéo</th><th className="num">Taille</th><th className="hide-sm">Ajoutée le</th></tr></thead>
            <tbody>
              {videos.data.map((v) => (
                <tr key={v.name} className="link" tabIndex={0} onClick={() => onPick(v.name)} onKeyDown={(e) => e.key === 'Enter' && onPick(v.name)}>
                  <td className="text"><span className="row"><VideoIcon size={18} />{v.name}</span></td>
                  <td className="num">{v.size_mb} Mo</td>
                  <td className="hide-sm">{dateTime(v.modified)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </main>
  )
}

function Setup({ video, onChangeVideo }: { video: string; onChangeVideo: () => void }) {
  const navigate = useNavigate()
  const [info, setInfo] = useState<VideoInfo | null>(null)
  const [defaults, setDefaults] = useState<Defaults | null>(null)
  const [layout, setLayout] = useState<Layout | null>(null)
  const [selection, setSelection] = useState<Selection>(null)
  const [settings, setSettings] = useState({ confidence: 0.3, speed_limit: 50 as number | null, blur_plates: true, blur_people: true, method: 'yolo' as Method })
  const [errors, setErrors] = useState<string[]>([])
  const [sending, setSending] = useState(false)

  useEffect(() => {
    let alive = true
    Promise.all([api.videoInfo(video), api.defaults()]).then(([i, d]) => {
      if (!alive) return
      setInfo(i)
      setDefaults(d)
      setLayout({ lines: d.lines, zones: d.zones, roi: d.roi })
      setSettings({ confidence: d.confidence, speed_limit: d.speed_limit, blur_plates: d.blur_plates, blur_people: d.blur_people, method: d.method })
    }, (e: Error) => alive && setErrors([e.message]))
    return () => { alive = false }
  }, [video])

  if (!info || !layout || !defaults) {
    return (
      <main className="page">
        {errors.length ? <div className="notice error" role="alert"><AlertTriangle />{errors.join(' ')}</div> : <p className="muted">Chargement de la vidéo…</p>}
        <div><button className="btn" onClick={onChangeVideo}>Choisir une autre vidéo</button></div>
      </main>
    )
  }

  const setLine = (i: number, patch: Partial<Layout['lines'][number]>) =>
    setLayout({ ...layout, lines: layout.lines.map((l, j) => (j === i ? { ...l, ...patch } : l)) })
  const setZone = (i: number, name: string) =>
    setLayout({ ...layout, zones: layout.zones.map((z, j) => (j === i ? { ...z, name } : z)) })

  const launch = async () => {
    setSending(true)
    setErrors([])
    try {
      const s = await api.createSession({ video, ...layout, ...settings })
      navigate(`/analyses/${s.id}`)
    } catch (e) {
      setErrors(e instanceof ApiError ? e.messages : [(e as Error).message])
      setSending(false)
    }
  }

  return (
    <main className="page">
      <div className="page-head">
        <h1 className="page-title">Nouvelle analyse
          <small>{video} : {info.width} x {info.height} px analysés, {Math.round(info.fps)} images/s, {duration(info.duration_s)}</small>
        </h1>
        <button className="btn" onClick={onChangeVideo}>Changer de vidéo</button>
      </div>

      <div className="editor">
        <Editor frameUrl={api.frameUrl(video)} width={info.width} height={info.height}
                layout={layout} onChange={setLayout} selection={selection} onSelect={setSelection} />

        <aside className="stack">
          <section className="panel" aria-labelledby="lines-title">
            <h3 id="lines-title">Lignes de comptage</h3>
            {layout.lines.length === 0 && <p className="muted">Aucune ligne. Tracez-en au moins une sur l'image pour compter les passages.</p>}
            {layout.lines.map((l, i) => (
              <div key={i} className={`item${selection?.kind === 'line' && selection.index === i ? ' selected' : ''}`} onFocus={() => setSelection({ kind: 'line', index: i })}>
                <div className="stack" style={{ gap: 8 }}>
                  <input className="input" value={l.name} aria-label="Nom de la ligne" onChange={(e) => setLine(i, { name: e.target.value })} />
                  <select className="select" value={l.expected_direction ?? ''} aria-label="Sens autorisé"
                          onChange={(e) => setLine(i, { expected_direction: (e.target.value || null) as 'IN' | 'OUT' | null })}>
                    <option value="">Les deux sens sont autorisés</option>
                    <option value="IN">Seulement IN (contresens signalé)</option>
                    <option value="OUT">Seulement OUT (contresens signalé)</option>
                  </select>
                </div>
                <div className="stack" style={{ gap: 4 }}>
                  <button className="icon-btn" title="Inverser le sens IN/OUT" aria-label={`Inverser le sens de ${l.name}`}
                          onClick={() => setLine(i, { start: l.end, end: l.start })}><ArrowLeftRight /></button>
                  <button className="icon-btn" title="Supprimer" aria-label={`Supprimer ${l.name}`}
                          onClick={() => { setLayout({ ...layout, lines: layout.lines.filter((_, j) => j !== i) }); setSelection(null) }}><Trash2 /></button>
                </div>
              </div>
            ))}
          </section>

          <section className="panel" aria-labelledby="zones-title">
            <h3 id="zones-title">Zones d'attente</h3>
            {layout.zones.length === 0
              ? <p className="muted">Facultatif. Dessinez une zone avant un feu pour mesurer la file et le temps d'attente.</p>
              : layout.zones.map((z, i) => (
                <div key={i} className={`item${selection?.kind === 'zone' && selection.index === i ? ' selected' : ''}`}>
                  <input className="input" value={z.name} aria-label="Nom de la zone" onChange={(e) => setZone(i, e.target.value)} onFocus={() => setSelection({ kind: 'zone', index: i })} />
                  <button className="icon-btn" aria-label={`Supprimer ${z.name}`}
                          onClick={() => { setLayout({ ...layout, zones: layout.zones.filter((_, j) => j !== i) }); setSelection(null) }}><Trash2 /></button>
                </div>
              ))}
          </section>

          <section className="panel" aria-labelledby="roi-title">
            <h3 id="roi-title">Zone analysée</h3>
            {layout.roi.length === 4 && layout.roi.every(([x, y]) => (x === 0 || x === 1) && (y === 0 || y === 1))
              ? <p className="muted">Toute l'image est analysée. Choisissez l'outil « Zone analysée » pour l'en restreindre.</p>
              : <>
                  <p className="muted">Polygone de {layout.roi.length} points : les véhicules en dehors sont ignorés.</p>
                  <button className="btn" onClick={() => setLayout({ ...layout, roi: [[0, 0], [1, 0], [1, 1], [0, 1]] })}>Analyser toute l'image</button>
                </>}
          </section>

          <section className="panel" aria-labelledby="settings-title">
            <h3 id="settings-title">Réglages</h3>
            <label className="field">
              <span>Méthode de détection</span>
              <select className="select" value={settings.method} onChange={(e) => setSettings({ ...settings, method: e.target.value as Method })}>
                <option value="yolo">YOLOv8 (apprentissage profond)</option>
                <option value="classical">Classique : soustraction de fond MOG2</option>
              </select>
              <small>{settings.method === 'yolo'
                ? 'Détecte et classe chaque véhicule (voiture, moto, bus, camion), même à l\'arrêt.'
                : 'Méthode du cahier des charges : isole ce qui bouge, sans type de véhicule. Plus rapide, mais confond les véhicules collés et ignore ceux à l\'arrêt.'}</small>
            </label>
            <label className="field">
              <span>Seuil de détection : {settings.confidence.toFixed(2)}</span>
              <input type="range" min={0.1} max={0.9} step={0.05} value={settings.confidence}
                     onChange={(e) => setSettings({ ...settings, confidence: +e.target.value })} />
              <small>Plus haut : moins de fausses détections, mais des véhicules peuvent être manqués.</small>
            </label>
            <label className="field">
              <span>Alerte au-delà de (km/h)</span>
              <input className="input" type="number" min={0} max={250} value={settings.speed_limit ?? 0}
                     onChange={(e) => setSettings({ ...settings, speed_limit: +e.target.value || null })} />
              <small>0 pour ne pas signaler les excès de vitesse. Les vitesses sont estimées (environ 25 % d'écart).</small>
            </label>
            <label className="check"><input type="checkbox" checked={settings.blur_plates} onChange={(e) => setSettings({ ...settings, blur_plates: e.target.checked })} />Flouter les plaques</label>
            <label className="check"><input type="checkbox" checked={settings.blur_people} onChange={(e) => setSettings({ ...settings, blur_people: e.target.checked })} />Flouter les piétons</label>
          </section>

          {errors.length > 0 && <div className="notice error" role="alert"><AlertTriangle /><div>{errors.map((m) => <p key={m}>{m}</p>)}</div></div>}
          <button className="btn btn-primary" onClick={launch} disabled={sending || layout.lines.length === 0} style={{ justifyContent: 'center' }}>
            <Play />{sending ? 'Lancement…' : "Lancer l'analyse"}
          </button>
        </aside>
      </div>
    </main>
  )
}
