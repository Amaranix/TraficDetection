import { useEffect, useRef, useState } from 'react'
import { Grid3x3, Hourglass, Minus, Scan } from 'lucide-react'
import type { LineSpec, Point, ZoneSpec } from '../api'

export type Tool = 'line' | 'zone' | 'roi'
export type Selection = { kind: 'line' | 'zone'; index: number } | { kind: 'roi' } | null
type Drag = { kind: 'line'; index: number; end: 0 | 1 } | { kind: 'zone'; index: number; point: number } | { kind: 'roi'; point: number }

export interface Layout { lines: LineSpec[]; zones: ZoneSpec[]; roi: Point[] }

interface Props {
  frameUrl: string
  width: number
  height: number
  layout: Layout
  onChange: (layout: Layout) => void
  selection: Selection
  onSelect: (s: Selection) => void
}

const GRID = 0.025
const CLOSE_DISTANCE = 0.02
const clamp = (v: number) => Math.min(1, Math.max(0, v))

function uniqueName(base: string, taken: string[]): string {
  let i = 1
  while (taken.includes(`${base} ${i}`)) i++
  return `${base} ${i}`
}

/** Éditeur sur la première image : lignes de comptage, zones d'attente, zone analysée. */
export function Editor({ frameUrl, width, height, layout, onChange, selection, onSelect }: Props) {
  const svgRef = useRef<SVGSVGElement>(null)
  const [tool, setTool] = useState<Tool>('line')
  const [snap, setSnap] = useState(true)
  const [draftLine, setDraftLine] = useState<[Point, Point] | null>(null)
  const [draftPoly, setDraftPoly] = useState<Point[]>([])
  const [hover, setHover] = useState<Point | null>(null)
  const drag = useRef<Drag | null>(null)

  const toNorm = (e: { clientX: number; clientY: number }): Point => {
    const r = svgRef.current!.getBoundingClientRect()
    let x = clamp((e.clientX - r.left) / r.width)
    let y = clamp((e.clientY - r.top) / r.height)
    if (snap) { x = Math.round(x / GRID) * GRID; y = Math.round(y / GRID) * GRID }
    return [+x.toFixed(4), +y.toFixed(4)]
  }
  const px = ([x, y]: Point) => [x * width, y * height] as const

  const finishPolygon = (points: Point[]) => {
    if (points.length < 3) return
    if (tool === 'roi') {
      onChange({ ...layout, roi: points })
      onSelect({ kind: 'roi' })
    } else {
      const name = uniqueName("Zone d'attente", layout.zones.map((z) => z.name))
      onChange({ ...layout, zones: [...layout.zones, { name, points }] })
      onSelect({ kind: 'zone', index: layout.zones.length })
    }
    setDraftPoly([])
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest('input, select, textarea')) return
      if (e.key === 'Escape') { setDraftLine(null); setDraftPoly([]); onSelect(null) }
      if (e.key === 'Enter' && draftPoly.length >= 3) finishPolygon(draftPoly)
      if ((e.key === 'Delete' || e.key === 'Backspace') && selection) {
        if (selection.kind === 'line') onChange({ ...layout, lines: layout.lines.filter((_, i) => i !== selection.index) })
        if (selection.kind === 'zone') onChange({ ...layout, zones: layout.zones.filter((_, i) => i !== selection.index) })
        if (selection.kind === 'roi') onChange({ ...layout, roi: [[0, 0], [1, 0], [1, 1], [0, 1]] })
        onSelect(null)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  const onPointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    const target = e.target as SVGElement
    const handle = target.dataset.handle
    if (handle) {
      drag.current = JSON.parse(handle) as Drag
      svgRef.current!.setPointerCapture(e.pointerId)
      return
    }
    const pick = target.dataset.pick
    if (pick && !draftPoly.length) { onSelect(JSON.parse(pick)); return }
    const p = toNorm(e)
    if (tool === 'line') {
      setDraftLine([p, p])
      svgRef.current!.setPointerCapture(e.pointerId)
    } else {
      const first = draftPoly[0]
      if (first && draftPoly.length >= 3 && Math.hypot(first[0] - p[0], first[1] - p[1]) < CLOSE_DISTANCE) finishPolygon(draftPoly)
      else setDraftPoly([...draftPoly, p])
    }
  }

  const onPointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const p = toNorm(e)
    setHover(p)
    const d = drag.current
    if (d?.kind === 'line') {
      const lines = layout.lines.map((l, i) => (i === d.index ? { ...l, [d.end === 0 ? 'start' : 'end']: p } : l))
      onChange({ ...layout, lines })
    } else if (d?.kind === 'zone') {
      const zones = layout.zones.map((z, i) => (i === d.index ? { ...z, points: z.points.map((q, j) => (j === d.point ? p : q)) } : z))
      onChange({ ...layout, zones })
    } else if (d?.kind === 'roi') {
      onChange({ ...layout, roi: layout.roi.map((q, j) => (j === d.point ? p : q)) })
    } else if (draftLine) {
      setDraftLine([draftLine[0], p])
    }
  }

  const onPointerUp = () => {
    drag.current = null
    if (draftLine) {
      const [a, b] = draftLine
      if (Math.hypot(a[0] - b[0], a[1] - b[1]) > 0.03) {
        const name = uniqueName('Ligne', layout.lines.map((l) => l.name))
        onChange({ ...layout, lines: [...layout.lines, { name, start: a, end: b, expected_direction: null }] })
        onSelect({ kind: 'line', index: layout.lines.length })
      }
      setDraftLine(null)
    }
  }

  const fullRoi = layout.roi.length === 4 && layout.roi.every(([x, y]) => (x === 0 || x === 1) && (y === 0 || y === 1))
  const roiPath = layout.roi.map((p, i) => `${i ? 'L' : 'M'}${px(p).join(' ')}`).join(' ') + ' Z'
  const scale = width / 960 // tailles de trait constantes quelle que soit la résolution analysée
  const toolHelp: Record<Tool, string> = {
    line: "Cliquez-glissez sur l'image pour tracer une ligne. La flèche indique le sens compté comme entrée (IN).",
    zone: "Cliquez pour poser les coins d'une zone d'attente (par exemple avant un feu), puis cliquez sur le premier point ou appuyez sur Entrée pour la fermer.",
    roi: 'Cliquez pour poser les coins de la zone analysée ; les véhicules en dehors sont ignorés. Entrée pour fermer.',
  }

  return (
    <div>
      <div className="row" style={{ marginBottom: 12, justifyContent: 'space-between' }}>
        <div className="segmented" role="group" aria-label="Outil de dessin">
          <button aria-pressed={tool === 'line'} onClick={() => { setTool('line'); setDraftPoly([]) }}><Minus />Ligne de comptage</button>
          <button aria-pressed={tool === 'zone'} onClick={() => { setTool('zone'); setDraftPoly([]) }}><Hourglass />Zone d'attente</button>
          <button aria-pressed={tool === 'roi'} onClick={() => { setTool('roi'); setDraftPoly([]) }}><Scan />Zone analysée</button>
        </div>
        <label className="check"><input type="checkbox" checked={snap} onChange={(e) => setSnap(e.target.checked)} /><Grid3x3 size={18} />Grille aimantée</label>
      </div>

      <div className="canvas">
        <img src={frameUrl} alt="Première image de la vidéo" draggable={false} />
        <svg ref={svgRef} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none"
             onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp}
             onPointerLeave={() => setHover(null)} onDoubleClick={() => finishPolygon(draftPoly)}
             style={{ cursor: 'crosshair' }} role="img" aria-label="Lignes et zones posées sur l'image">
          <defs>
            <pattern id="hatch" width={14 * scale} height={14 * scale} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width={6 * scale} height={14 * scale} fill="rgba(255,176,0,0.45)" />
            </pattern>
          </defs>

          {snap && Array.from({ length: 39 }, (_, i) => (i + 1) * GRID).map((g) => (
            <g key={g} stroke="rgba(255,255,255,0.08)" strokeWidth={scale}>
              <line x1={g * width} x2={g * width} y1={0} y2={height} />
              <line y1={g * height} y2={g * height} x1={0} x2={width} />
            </g>
          ))}

          {!fullRoi && <path d={`M0 0 H${width} V${height} H0 Z ${roiPath}`} fill="rgba(0,0,0,0.5)" fillRule="evenodd" pointerEvents="none" />}
          <path d={roiPath} fill="transparent" stroke="#F2F2F2" strokeWidth={2 * scale} strokeDasharray={`${12 * scale} ${8 * scale}`}
                data-pick={JSON.stringify({ kind: 'roi' })} style={{ pointerEvents: fullRoi ? 'none' : 'stroke' }} />
          {selection?.kind === 'roi' && layout.roi.map((p, j) => <Handle key={j} at={px(p)} scale={scale} drag={{ kind: 'roi', point: j }} />)}

          {layout.zones.map((z, i) => {
            const pts = z.points.map((p) => px(p).join(',')).join(' ')
            const sel = selection?.kind === 'zone' && selection.index === i
            const [lx, ly] = px([Math.min(...z.points.map((p) => p[0])), Math.min(...z.points.map((p) => p[1]))])
            return (
              <g key={`z${i}`}>
                <polygon points={pts} fill="url(#hatch)" stroke="#FFB000" strokeWidth={(sel ? 4 : 2.5) * scale} data-pick={JSON.stringify({ kind: 'zone', index: i })} />
                <Label x={lx + 6 * scale} y={ly + 20 * scale} scale={scale} color="#FFB000">{z.name}</Label>
                {sel && z.points.map((p, j) => <Handle key={j} at={px(p)} scale={scale} drag={{ kind: 'zone', index: i, point: j }} />)}
              </g>
            )
          })}

          {layout.lines.map((l, i) => (
            <CountLine key={`l${i}`} line={l} a={px(l.start)} b={px(l.end)} scale={scale}
                       selected={selection?.kind === 'line' && selection.index === i} index={i} />
          ))}

          {draftLine && <line x1={px(draftLine[0])[0]} y1={px(draftLine[0])[1]} x2={px(draftLine[1])[0]} y2={px(draftLine[1])[1]}
                              stroke="#F2F2F2" strokeWidth={5 * scale} strokeDasharray={`${10 * scale} ${6 * scale}`} />}
          {draftPoly.length > 0 && (
            <polyline points={[...draftPoly, ...(hover ? [hover] : [])].map((p) => px(p).join(',')).join(' ')}
                      fill="none" stroke={tool === 'roi' ? '#F2F2F2' : '#FFB000'} strokeWidth={3 * scale} strokeDasharray={`${8 * scale} ${6 * scale}`} />
          )}
          {draftPoly.map((p, j) => <circle key={j} cx={px(p)[0]} cy={px(p)[1]} r={(j === 0 ? 9 : 6) * scale} fill="#0B0B0D" stroke="#FFB000" strokeWidth={3 * scale} />)}
        </svg>
      </div>
      <p className="canvas-help">{toolHelp[tool]} Échap annule, Suppr retire l'élément sélectionné.</p>
    </div>
  )
}

function Handle({ at, scale, drag }: { at: readonly [number, number]; scale: number; drag: Drag }) {
  return <circle cx={at[0]} cy={at[1]} r={9 * scale} fill="#F2F2F2" stroke="#0B0B0D" strokeWidth={3 * scale}
                 data-handle={JSON.stringify(drag)} style={{ cursor: 'grab' }} />
}

function Label({ x, y, scale, color, children }: { x: number; y: number; scale: number; color: string; children: string }) {
  return (
    <text x={x} y={y} fill={color} fontFamily="Oswald, sans-serif" fontWeight={500} fontSize={18 * scale}
          letterSpacing={1.5 * scale} paintOrder="stroke" stroke="#0B0B0D" strokeWidth={4 * scale} pointerEvents="none">
      {children.toUpperCase()}
    </text>
  )
}

/** Ligne de comptage peinte, avec la flèche du sens IN (même convention que le moteur : normale (vy, -vx)). */
function CountLine({ line, a, b, scale, selected, index }: { line: LineSpec; a: readonly [number, number]; b: readonly [number, number]; scale: number; selected: boolean; index: number }) {
  const [vx, vy] = [b[0] - a[0], b[1] - a[1]]
  const len = Math.hypot(vx, vy) || 1
  const [nx, ny] = [vy / len, -vx / len]
  const [mx, my] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
  const tip = [mx + nx * 46 * scale, my + ny * 46 * scale]
  const head = 12 * scale
  const back = [tip[0] - nx * head, tip[1] - ny * head]
  const side = [-ny * head * 0.7, nx * head * 0.7]
  const out = [mx - nx * 40 * scale, my - ny * 40 * scale]
  return (
    <g>
      <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke="#0B0B0D" strokeWidth={10 * scale} strokeLinecap="round" />
      <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={selected ? '#FFB000' : '#F2F2F2'} strokeWidth={5 * scale} strokeLinecap="round"
            data-pick={JSON.stringify({ kind: 'line', index })} style={{ cursor: 'pointer' }} />
      <line x1={mx} y1={my} x2={back[0]} y2={back[1]} stroke="#F2F2F2" strokeWidth={4 * scale} pointerEvents="none" />
      <polygon points={`${tip[0]},${tip[1]} ${back[0] + side[0]},${back[1] + side[1]} ${back[0] - side[0]},${back[1] - side[1]}`} fill="#F2F2F2" stroke="#0B0B0D" strokeWidth={1.5 * scale} pointerEvents="none" />
      <Label x={tip[0] + 8 * scale} y={tip[1] + 6 * scale} scale={scale} color="#F2F2F2">IN</Label>
      <Label x={out[0] - 14 * scale} y={out[1] + 6 * scale} scale={scale} color="#8B9096">OUT</Label>
      <Label x={a[0] + 8 * scale} y={a[1] - 12 * scale} scale={scale} color={selected ? '#FFB000' : '#F2F2F2'}>{line.name}</Label>
      {selected && <>
        <Handle at={a} scale={scale} drag={{ kind: 'line', index, end: 0 }} />
        <Handle at={b} scale={scale} drag={{ kind: 'line', index, end: 1 }} />
      </>}
    </g>
  )
}
