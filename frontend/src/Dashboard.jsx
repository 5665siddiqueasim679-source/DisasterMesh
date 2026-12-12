import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { MapContainer, TileLayer, CircleMarker, Circle, Popup, useMap } from 'react-leaflet'
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts'
import { Siren, Users, ShieldAlert, Building2, CloudRain, Gauge, Thermometer, Droplets, Wind, Activity, CheckCircle2, Share2, Calendar } from 'lucide-react'

export const SEV = { low: '#22c55e', moderate: '#f59e0b', high: '#f97316', critical: '#ef4444' }
const RANK = { low: 0, moderate: 1, high: 2, critical: 3 }
const RADIUS = { low: 1000, moderate: 2000, high: 3500, critical: 5000 }
// Keyless OpenStreetMap tiles, darkened with CSS (see .leaflet-tile-pane in index.css).
// To use another provider, set VITE_TILE_URL in frontend/.env (e.g. a MapTiler/Stadia URL with your key).
const TILES = import.meta.env.VITE_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
export const QUAKE_URL = 'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson'
const BAR = ['#19c37d', '#f59e0b', '#38bdf8', '#a78bfa', '#f97316']

export function useJson(url) {
  const [data, setData] = useState(null)
  const [err, setErr] = useState(false)
  useEffect(() => {
    if (!url) { setData(null); return }
    let off = false
    setErr(false)
    fetch(url).then((r) => r.json()).then((j) => !off && setData(j)).catch(() => !off && setErr(true))
    return () => { off = true }
  }, [url])
  return [data, err]
}

const Panel = ({ title, right, children, className = '' }) => (
  <motion.section initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className={`glass p-4 ${className}`}>
    {(title || right) && <div className="mb-3 flex items-center justify-between"><h3 className="text-sm font-semibold text-white">{title}</h3>{right}</div>}
    {children}
  </motion.section>
)

const Kpi = ({ icon: Icon, label, value, sub, color = '#19c37d', subColor }) => (
  <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="glass flex items-center gap-3 p-4">
    <div className="rounded-xl p-3" style={{ background: color + '26', color }}><Icon size={22} /></div>
    <div className="min-w-0"><p className="text-xs text-slate-400">{label}</p>
      <p className="text-xl font-bold leading-tight text-white">{value}</p>
      {sub && <p className="text-xs" style={{ color: subColor || '#94a3b8' }}>{sub}</p>}</div>
  </motion.div>
)

const Ring = ({ value, max, label, color }) => {
  const r = 34, c = 2 * Math.PI * r, p = Math.min(1, Math.max(0, (value || 0) / max))
  return (
    <div className="flex flex-col items-center">
      <svg width="88" height="88" viewBox="0 0 88 88">
        <circle cx="44" cy="44" r={r} stroke="#ffffff14" strokeWidth="8" fill="none" />
        <circle cx="44" cy="44" r={r} stroke={color} strokeWidth="8" fill="none" strokeLinecap="round" strokeDasharray={`${c * p} ${c}`} transform="rotate(-90 44 44)" style={{ filter: `drop-shadow(0 0 4px ${color})` }} />
        <text x="44" y="49" textAnchor="middle" fill="#fff" fontSize="16" fontWeight="700">{value ?? '–'}</text>
      </svg>
      <p className="text-center text-xs text-slate-400">{label}</p>
    </div>
  )
}

const coords = (i) => (i.report.incident.latitude != null && i.report.incident.longitude != null ? [i.report.incident.latitude, i.report.incident.longitude] : null)
function Recenter({ center, zoom }) {
  const map = useMap()
  useEffect(() => { map.setView(center, zoom) }, [center[0], center[1], zoom])
  return null
}

export function MapPanel({ items, sel, layers, quakes, height = 440 }) {
  const withCoords = items.filter(coords)
  const selC = sel && coords(sel)
  const center = selC || (withCoords[0] && coords(withCoords[0])) || [30.4, 69.3]
  const zoom = selC ? 11 : withCoords.length ? 9 : 5
  const facilities = (sel ? [...sel.report.medical_assistance.facilities.map((f) => ({ ...f, c: '#19c37d', k: 'Hospital/clinic' })), ...sel.report.evacuation.shelters.map((f) => ({ ...f, c: '#22c55e', k: 'Shelter' }))] : []).filter((f) => f.latitude != null)
  return (
    <div className="relative overflow-hidden rounded-xl" style={{ height }}>
      <MapContainer center={center} zoom={zoom} className="h-full w-full">
        <TileLayer url={TILES} attribution="&copy; OpenStreetMap contributors" maxZoom={19} />
        <Recenter center={center} zoom={zoom} />
        {layers.risk && withCoords.map((i) => <Circle key={'z' + i.id} center={coords(i)} radius={RADIUS[i.report.detection.severity]} pathOptions={{ color: SEV[i.report.detection.severity], weight: 1, fillOpacity: 0.18 }} />)}
        {layers.incidents && withCoords.map((i) => (
          <CircleMarker key={i.id} center={coords(i)} radius={sel?.id === i.id ? 12 : 8} pathOptions={{ color: SEV[i.report.detection.severity], weight: sel?.id === i.id ? 4 : 2, fillOpacity: 0.7 }}>
            <Popup><b>{i.report.incident.location || 'Incident'}</b><br />{i.report.detection.category} · {i.report.detection.severity}<br />{i.report.incident.description}</Popup>
          </CircleMarker>))}
        {facilities.filter((f) => (f.k === 'Shelter' ? layers.shelters : layers.hospitals)).map((f, n) => (
          <CircleMarker key={'f' + n} center={[f.latitude, f.longitude]} radius={6} pathOptions={{ color: f.c, fillOpacity: 0.9 }}>
            <Popup>{f.name}<br />{f.k}{f.distance_m != null && ` · ${Math.round(f.distance_m)} m`}<br /><i>Availability not verified</i></Popup>
          </CircleMarker>))}
        {layers.quakes && quakes?.features?.map((q) => (
          <CircleMarker key={q.id} center={[q.geometry.coordinates[1], q.geometry.coordinates[0]]} radius={Math.max(3, q.properties.mag * 2)} pathOptions={{ color: '#fbbf24', weight: 1, fillOpacity: 0.35 }}>
            <Popup>M{q.properties.mag} · {q.properties.place}<br />USGS, past 24 h</Popup>
          </CircleMarker>))}
      </MapContainer>
      <div className="glass pointer-events-none absolute bottom-3 left-3 z-[1000] space-y-1 p-3 text-xs">
        <p className="font-semibold text-white">Legend</p>
        {Object.keys(SEV).map((s) => <p key={s}><span style={{ color: SEV[s] }}>●</span> {s} incident</p>)}
        <p><span className="text-electric">●</span> Hospital/clinic · <span className="text-green-400">●</span> Shelter</p>
        <p><span className="text-amber-400">●</span> Earthquake (USGS 24h)</p>
        <p className="max-w-[190px] text-[10px] text-slate-500">Shaded risk radius is illustrative by severity, not a hazard model.</p>
      </div>
    </div>
  )
}

export function Overview({ items, sel, setSel, layers, quakes, go }) {
  const [filter, setFilter] = useState('all')
  const [copied, setCopied] = useState(false)
  const shown = items.filter((i) => filter === 'all' || i.report.detection.severity === filter)
  const sc = sel && coords(sel)
  const [wx, wxErr] = useJson(sc ? `https://api.open-meteo.com/v1/forecast?latitude=${sc[0]}&longitude=${sc[1]}&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m&timezone=auto` : null)
  const cur = wx?.current
  const worst = shown.reduce((m, i) => (RANK[i.report.detection.severity] > RANK[m] ? i.report.detection.severity : m), 'low')
  const pending = shown.flatMap((i) => i.report.actions).filter((a) => a.status === 'pending_approval').length
  const people = shown.reduce((s, i) => s + (i.report.incident.affected_population || 0), 0)
  const facs = shown.reduce((s, i) => s + i.report.medical_assistance.facilities.length + i.report.evacuation.shelters.length, 0)
  const sevData = Object.keys(SEV).map((s) => ({ name: s, value: shown.filter((i) => i.report.detection.severity === s).length })).filter((d) => d.value)
  const resMap = {}; shown.forEach((i) => Object.entries(i.report.incident.available_resources || {}).forEach(([k, v]) => { resMap[k] = (resMap[k] || 0) + v }))
  const resData = Object.entries(resMap).map(([k, v]) => ({ k, v })), resMax = Math.max(1, ...resData.map((r) => r.v))
  const locMap = {}; shown.forEach((i) => { const k = i.report.incident.location || 'Unnamed'; locMap[k] = (locMap[k] || 0) + (i.report.incident.affected_population || 0) })
  const locData = Object.entries(locMap).map(([name, n]) => ({ name, n })).sort((a, b) => b.n - a.n).slice(0, 5)
  const share = async () => {
    const text = `DisasterMesh: ${shown.length} incidents, overall risk ${worst}, ${pending} actions awaiting human approval.`
    try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500) } catch { /* clipboard blocked */ }
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="text-2xl font-bold text-white">Disaster Intelligence Dashboard</h1>
          <p className="text-sm text-slate-400">AI-assisted situational awareness for emergency coordination · decision support, human approval required</p></div>
        <div className="flex items-center gap-2">
          <span className="glass flex items-center gap-2 px-3 py-2 text-sm"><Calendar size={14} />{new Date().toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}</span>
          <button onClick={share} className="glass flex items-center gap-2 px-3 py-2 text-sm hover:bg-white/10"><Share2 size={14} />{copied ? 'Copied' : 'Share'}</button>
          <select value={filter} onChange={(e) => setFilter(e.target.value)} className="glass bg-navy-900 px-3 py-2 text-sm outline-none">
            <option value="all">Filters: all severities</option>{Object.keys(SEV).map((s) => <option key={s} value={s}>{s}</option>)}</select>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
        <Kpi icon={Siren} label="Incidents" value={shown.length} sub="saved in database" color="#19c37d" />
        <Kpi icon={Users} label="People affected" value={people.toLocaleString()} sub="entered by reporter" color="#22c55e" />
        <Kpi icon={ShieldAlert} label="Pending approval" value={pending} sub={pending ? 'human review needed' : 'none pending'} color="#f59e0b" subColor={pending ? '#f59e0b' : undefined} />
        <Kpi icon={Building2} label="Facilities" value={facs} sub="OSM listings, unverified" color="#38bdf8" />
        <Kpi icon={CloudRain} label="Rainfall" value={cur ? `${cur.precipitation} mm` : '–'} sub={sc ? (wxErr ? 'weather unavailable' : cur ? `wind ${cur.wind_speed_10m} km/h` : 'loading…') : 'select incident'} color="#818cf8" />
        <Kpi icon={Gauge} label="Overall risk" value={shown.length ? worst[0].toUpperCase() + worst.slice(1) : '–'} sub="highest severity" color={SEV[worst]} subColor={SEV[worst]} />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Panel title="Live operations map" className="xl:col-span-2" right={<button className="text-xs text-electric" onClick={() => go('map')}>Full map →</button>}>
          <MapPanel items={shown} sel={sel} layers={layers} quakes={quakes} height={430} />
        </Panel>
        <div className="space-y-4">
          <Panel title="Seismic activity · USGS past 24h (M2.5+)" right={<span className="text-xs text-slate-500">{quakes?.features ? `${quakes.features.length} events` : '…'}</span>}>
            <div className="h-44 overflow-hidden rounded-xl">
              <MapContainer center={[25, 60]} zoom={1} minZoom={1} zoomControl={false} dragging={false} scrollWheelZoom={false} doubleClickZoom={false} className="h-full w-full">
                <TileLayer url={TILES} />
                {quakes?.features?.map((q) => <CircleMarker key={q.id} center={[q.geometry.coordinates[1], q.geometry.coordinates[0]]} radius={Math.max(2, q.properties.mag * 1.6)} pathOptions={{ color: '#fbbf24', weight: 1, fillOpacity: 0.4 }} />)}
              </MapContainer></div>
          </Panel>
          <Panel title="Environmental monitoring" right={<span className="text-xs text-slate-500">Open-Meteo</span>}>
            {cur ? <div className="grid grid-cols-4 gap-1">
              <Ring value={cur.temperature_2m} max={50} label="Temp °C" color="#f97316" />
              <Ring value={cur.relative_humidity_2m} max={100} label="Humidity %" color="#38bdf8" />
              <Ring value={cur.wind_speed_10m} max={100} label="Wind km/h" color="#19c37d" />
              <Ring value={cur.precipitation} max={20} label="Rain mm" color="#818cf8" /></div>
              : <p className="py-6 text-center text-sm text-slate-500">{sc ? (wxErr ? 'Weather service unreachable.' : 'Loading…') : 'Select an incident with coordinates.'}</p>}
          </Panel>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Panel title="Declared resources" right={<span className="text-xs text-slate-500">all shown incidents</span>}>
          {resData.length ? <ul className="space-y-3">{resData.map((r, n) => (
            <li key={r.k}><div className="mb-1 flex justify-between text-xs"><span className="capitalize text-slate-300">{r.k.replace(/_/g, ' ')}</span><b className="text-white">{r.v.toLocaleString()}</b></div>
              <div className="h-2 rounded-full bg-white/10"><div className="h-2 rounded-full" style={{ width: `${Math.max(4, (r.v / resMax) * 100)}%`, background: BAR[n % BAR.length] }} /></div></li>))}</ul>
            : <p className="py-10 text-center text-sm text-slate-500">No resources declared</p>}
          <p className="mt-3 text-[11px] text-slate-500">Entered by reporters, not a live inventory.</p>
        </Panel>
        <Panel title="Top locations by people affected">
          {locData.length ? <ul className="space-y-3">{locData.map((l, n) => (
            <li key={l.name}><div className="mb-1 flex justify-between text-xs"><span className="truncate text-slate-300">{n + 1}. {l.name}</span><b className="text-white">{l.n.toLocaleString()}</b></div>
              <div className="h-2 rounded-full bg-white/10"><div className="h-2 rounded-full bg-electric" style={{ width: `${Math.max(4, (l.n / locData[0].n) * 100)}%` }} /></div></li>))}</ul>
            : <p className="py-10 text-center text-sm text-slate-500">No data</p>}
        </Panel>
        <Panel title="Risk distribution" right={<span className="text-xs text-slate-500">by severity</span>}>
          {sevData.length ? <div className="flex items-center gap-2"><div className="relative h-32 w-32 shrink-0"><ResponsiveContainer><PieChart><Pie data={sevData} dataKey="value" innerRadius={34} outerRadius={56} paddingAngle={3}>{sevData.map((d) => <Cell key={d.name} fill={SEV[d.name]} stroke="none" />)}</Pie></PieChart></ResponsiveContainer>
            <span className="pointer-events-none absolute inset-0 flex items-center justify-center text-xl font-bold text-white">{shown.length}</span></div>
            <ul className="space-y-1 text-sm">{sevData.map((d) => <li key={d.name}><span style={{ color: SEV[d.name] }}>●</span> <span className="capitalize">{d.name}</span> <b className="text-white">{Math.round((d.value / shown.length) * 100)}%</b></li>)}</ul></div>
            : <p className="py-10 text-center text-sm text-slate-500">No data</p>}
        </Panel>
        <Panel title="Recent alerts (drafts)" right={<button className="text-xs text-electric" onClick={() => go('reports')}>View all →</button>}>
          <ul className="space-y-2">{shown.slice(0, 4).map((i) => (
            <li key={i.id}><button onClick={() => setSel(i.id)} className="w-full rounded-lg border border-white/10 p-2 text-left hover:bg-white/5">
              <p className="flex items-center gap-2 text-xs"><Activity size={12} style={{ color: SEV[i.report.detection.severity] }} /><span className="text-white">{i.report.incident.location || i.report.detection.category}</span><span className="ml-auto text-slate-500">{new Date(i.report.generated_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span></p>
              <p className="mt-1 line-clamp-2 text-xs text-slate-400">{i.report.communication.public_alert_en}</p></button></li>))}
            {!shown.length && <li className="py-8 text-center text-sm text-slate-500">No alerts yet</li>}</ul>
        </Panel>
      </div>
    </div>
  )
}
