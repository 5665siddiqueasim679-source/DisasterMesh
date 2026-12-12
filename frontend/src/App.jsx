import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'
import { Overview, MapPanel, useJson, QUAKE_URL } from './Dashboard.jsx'
import Auth from './Auth.jsx'
import { Shield, LogOut, UserCircle, LayoutDashboard, Map as MapIcon, Database, Siren, Bot, Boxes, HeartPulse, FileText, AlertTriangle, Check, X, Loader2 } from 'lucide-react'
import { listIncidents, createIncident, decide, me, health, logout, getToken, setToken, setUnauthorizedHandler } from './api.js'

const SEV = { low: '#22c55e', moderate: '#f59e0b', high: '#f97316', critical: '#ef4444' }
const NAV = [
  ['command', 'Overview', LayoutDashboard], ['map', 'Live Map', MapIcon], ['incidents', 'Incidents', Siren],
  ['agents', 'Agent Control Room', Bot], ['resources', 'Resources', Boxes], ['rescue', 'Rescue Coordination', HeartPulse],
  ['reports', 'Intelligence Reports', FileText], ['account', 'Account', UserCircle],
]
const AGENTS = [
  ['disaster_detection', 'Disaster Detection', (r) => r.detection],
  ['weather_intelligence', 'Weather Intelligence', (r) => r.weather],
  ['emergency_response', 'Emergency Response', (r) => r.emergency_response],
  ['medical_assistance', 'Medical Assistance', (r) => r.medical_assistance],
  ['resource_management', 'Resource Management', (r) => r.resource_management],
  ['evacuation_planning', 'Evacuation Planning', (r) => r.evacuation],
  ['communication', 'Communication', (r) => r.communication],
]

const Card = ({ title, children, className = '' }) => (
  <motion.section initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className={`glass p-5 ${className}`}>
    {title && <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-electric">{title}</h3>}
    {children}
  </motion.section>
)
const List = ({ items }) => <ul className="list-disc space-y-1 pl-5 text-sm">{(items || []).map((x, i) => <li key={i}>{x}</li>)}{!items?.length && <li className="list-none text-slate-500">None reported</li>}</ul>
const Warn = ({ children }) => <p className="flex gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-300"><AlertTriangle size={14} className="mt-0.5 shrink-0" />{children}</p>
const Empty = () => <Card><p className="text-slate-400">No incident selected. Submit one under <b>Incidents</b> to run the seven agents.</p></Card>

function Actions({ report, reload, user }) {
  const [err, setErr] = useState('')
  const act = async (a, verb) => {
    try { setErr(''); await decide(a.action_id, verb); reload() } catch (e) { setErr(e.message) }
  }
  const color = { pending_approval: 'text-amber-400', approved: 'text-green-400', rejected: 'text-red-400', recommended: 'text-slate-400' }
  return (
    <Card title="Proposed actions · human approval">
      <p className="mb-3 text-xs text-slate-400">Decisions are recorded as <b className="text-white">{user.name}</b> ({user.role}).</p>
      {err && <p className="mb-2 text-sm text-red-400">{err}</p>}
      <div className="space-y-3">
        {report.actions.map((a) => (
          <div key={a.action_id} className="rounded-xl border border-white/10 p-3">
            <div className="flex items-start justify-between gap-3">
              <div><p className="font-medium text-white">{a.action}</p><p className="text-xs text-slate-400">{a.rationale}</p>
                <p className="mt-1 text-xs"><span className={color[a.status]}>{a.status.replace('_', ' ')}</span> · {a.priority} · {a.impact}{a.reviewed_by && ` · by ${a.reviewed_by}`}</p></div>
              {a.status === 'pending_approval' && (
                <div className="flex gap-2">
                  <button className="rounded-lg bg-green-600 p-2" title="Approve" onClick={() => act(a, 'approve')}><Check size={16} /></button>
                  <button className="rounded-lg bg-red-600 p-2" title="Reject" onClick={() => act(a, 'reject')}><X size={16} /></button>
                </div>)}
            </div>
          </div>))}
      </div>
      <p className="mt-3 text-xs text-slate-500">Approval records a decision only. DisasterMesh never executes actions.</p>
    </Card>
  )
}

function Incidents({ items, sel, setSel, reload, goAgents }) {
  const [f, setF] = useState({ description: '', location: '', latitude: '', longitude: '', affected_population: '', medical_needs: '', water: '', food: '', shelter_beds: '' })
  const [busy, setBusy] = useState(false), [err, setErr] = useState('')
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    const num = (v) => (v === '' ? null : Number(v))
    const res = {}; ['water', 'food', 'shelter_beds'].forEach((k) => { if (f[k] !== '') res[k] = Number(f[k]) })
    try {
      const out = await createIncident({ description: f.description, location: f.location || null, latitude: num(f.latitude), longitude: num(f.longitude),
        affected_population: num(f.affected_population), medical_needs: f.medical_needs.split(',').map((s) => s.trim()).filter(Boolean), available_resources: res })
      await reload(out.id); goAgents()
    } catch (e2) { setErr(e2.message) } finally { setBusy(false) }
  }
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title="Report new incident">
        <form onSubmit={submit} className="space-y-3">
          <textarea required className="input h-24" placeholder="What happened?" value={f.description} onChange={set('description')} />
          <input className="input" placeholder="Location name" value={f.location} onChange={set('location')} />
          <div className="grid grid-cols-2 gap-3"><input className="input" type="number" step="any" placeholder="Latitude" value={f.latitude} onChange={set('latitude')} /><input className="input" type="number" step="any" placeholder="Longitude" value={f.longitude} onChange={set('longitude')} /></div>
          <input className="input" type="number" min="0" placeholder="Affected population" value={f.affected_population} onChange={set('affected_population')} />
          <input className="input" placeholder="Medical needs (comma separated)" value={f.medical_needs} onChange={set('medical_needs')} />
          <div className="grid grid-cols-3 gap-3">{['water', 'food', 'shelter_beds'].map((k) => <input key={k} className="input" type="number" min="0" placeholder={k.replace('_', ' ')} value={f[k]} onChange={set(k)} />)}</div>
          {err && <p className="text-sm text-red-400">{err}</p>}
          <button className="btn flex items-center gap-2" disabled={busy}>{busy && <Loader2 size={16} className="animate-spin" />}{busy ? 'Seven agents running sequentially… (can take a minute)' : 'Run agents'}</button>
          <p className="text-xs text-slate-500">Coordinates enable weather, earthquake and nearby-facility lookups.</p>
        </form>
      </Card>
      <Card title="Incident history (saved in SQLite)">
        <div className="space-y-2">{items.map((i) => (
          <button key={i.id} onClick={() => setSel(i.id)} className={`w-full rounded-xl border p-3 text-left ${sel?.id === i.id ? 'border-electric' : 'border-white/10'}`}>
            <p className="truncate text-white">{i.report.incident.description}</p>
            <p className="text-xs" style={{ color: SEV[i.report.detection.severity] }}>{i.report.detection.category} · {i.report.detection.severity} <span className="text-slate-500">· {new Date(i.report.generated_at).toLocaleString()}</span></p>
          </button>))}{!items.length && <p className="text-slate-500">No incidents yet.</p>}</div>
      </Card>
    </div>
  )
}

function AgentsPage({ sel }) {
  if (!sel) return <Empty />
  return (
    <div className="space-y-4">
      <Warn>Agents run one after another (sequentially); each receives earlier agents' findings. Order below = execution order.</Warn>
      <div className="grid gap-4 lg:grid-cols-2">
        {AGENTS.map(([id, label, pick], n) => (
          <Card key={id} title={`${n + 1}. ${label}`}>
            <span className="mb-2 inline-block rounded-full bg-green-500/15 px-2 py-0.5 text-xs text-green-400">completed</span>
            <dl className="space-y-2 text-sm">{Object.entries(pick(sel.report)).filter(([k]) => !k.includes('_ur')).map(([k, v]) => (
              <div key={k}><dt className="text-xs uppercase text-slate-500">{k.replace(/_/g, ' ')}</dt>
                <dd className="break-words text-slate-300">{typeof v === 'object' ? <pre className="whitespace-pre-wrap text-xs">{JSON.stringify(v, null, 1)}</pre> : String(v)}</dd></div>))}</dl>
          </Card>))}
      </div>
    </div>
  )
}

function Resources({ sel }) {
  if (!sel) return <Empty />
  const r = sel.report.resource_management
  const data = Object.entries(sel.report.incident.available_resources).map(([k, v]) => ({ k, v }))
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title="Declared resources (from incident input)">
        {data.length ? <div className="h-52"><ResponsiveContainer><BarChart data={data}><XAxis dataKey="k" stroke="#64748b" /><YAxis stroke="#64748b" /><Tooltip contentStyle={{ background: '#0a1428', border: 'none' }} /><Bar dataKey="v" fill="#19c37d" radius={6} /></BarChart></ResponsiveContainer></div> : <p className="text-slate-500">No resources were declared.</p>}
        <p className="mt-2 text-xs text-slate-500">Figures are what the reporter entered, not a live inventory.</p>
      </Card>
      <Card title="Shortages"><div className="text-red-300"><List items={r.shortages} /></div></Card>
      <Card title="Allocation recommendations"><List items={r.allocation_recommendations} /></Card>
      <Card title="Assumptions"><List items={r.assumptions} /></Card>
    </div>
  )
}

function Rescue({ sel, reload, user }) {
  if (!sel) return <Empty />
  const { medical_assistance: m, evacuation: e } = sel.report
  const Fac = ({ list }) => <ul className="space-y-1 text-sm">{list.map((f, i) => <li key={i}>{f.name} <span className="text-slate-500">· {f.facility_type}{f.distance_m != null && ` · ${Math.round(f.distance_m)} m`}</span></li>)}{!list.length && <li className="text-slate-500">None found</li>}</ul>
  return (
    <div className="space-y-4">
      <Warn>OpenStreetMap listings only — not confirmed open, staffed, or with capacity. No safe-route or passability data.</Warn>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Medical needs"><List items={m.identified_needs} /></Card>
        <Card title="Hospitals & clinics"><Fac list={m.facilities} /></Card>
        <Card title="Medical recommendations"><List items={m.recommendations} /></Card>
        <Card title="Emergency shelters"><Fac list={e.shelters} /></Card>
        <Card title="Evacuation options"><List items={e.evacuation_options} /></Card>
        <Card title="Safety cautions"><List items={e.safety_cautions} /></Card>
        <Card title="Limitations"><List items={[...m.limitations, ...e.limitations]} /></Card>
      </div>
      <Actions report={sel.report} reload={reload} user={user} />
    </div>
  )
}

function Reports({ sel }) {
  if (!sel) return <Empty />
  const c = sel.report.communication
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title="Situation report (EN)"><p className="text-sm">{c.situation_report_en}</p></Card>
      <Card title="Situation report (UR)"><p className="urdu text-sm">{c.situation_report_ur}</p></Card>
      <Card title="Public alert (EN)" className="border-red-500/30"><p className="text-sm">{c.public_alert_en}</p></Card>
      <Card title="Public alert (UR)" className="border-red-500/30"><p className="urdu text-sm">{c.public_alert_ur}</p></Card>
      <Card title="Information gaps" className="lg:col-span-2"><List items={c.information_gaps} /></Card>
      <div className="lg:col-span-2"><Warn>Alerts are drafts. Review and approve before any public release; DisasterMesh does not send alerts.</Warn></div>
    </div>
  )
}

function Account({ user, out, items }) {
  const mine = items.filter((i) => i.created_by === user.name).length
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title="Your account">
        <div className="mb-4 flex items-center gap-3"><span className="flex h-14 w-14 items-center justify-center rounded-full bg-electric/20 text-xl font-bold text-electric">{user.name[0].toUpperCase()}</span>
          <div><p className="text-lg font-semibold text-white">{user.name}</p><p className="text-sm text-slate-400">{user.email}</p></div></div>
        <dl className="space-y-1 text-sm"><div className="flex justify-between"><dt className="text-slate-500">Role</dt><dd className="capitalize">{user.role}</dd></div>
          <div className="flex justify-between"><dt className="text-slate-500">Incidents you reported</dt><dd>{mine}</dd></div></dl>
        <button className="btn mt-5 flex items-center gap-2" onClick={out}><LogOut size={15} />Log out</button>
      </Card>
      <Card title="About roles"><p className="text-sm text-slate-400">The first account created is the administrator; later accounts are operators. Everyone signed in can report incidents and approve or reject proposed actions, and every decision is stored with the reviewer's name.</p></Card>
    </div>
  )
}

const LAYERS = [['incidents', 'Incidents'], ['risk', 'Risk zones (illustrative)'], ['hospitals', 'Hospitals & clinics'], ['shelters', 'Emergency shelters'], ['quakes', 'Earthquakes (USGS 24h)']]

function MapPage({ items, sel, layers, quakes }) {
  return (
    <Card title="Live operations map">
      <MapPanel items={items} sel={sel} layers={layers} quakes={quakes} height={600} />
      <div className="mt-3"><Warn>OpenStreetMap listings may be incomplete. Availability and capacity are NOT verified, and no safe evacuation routing is provided. Toggle layers in the sidebar.</Warn></div>
    </Card>
  )
}

export default function App() {
  const [user, setUser] = useState(null), [booting, setBooting] = useState(true), [demo, setDemo] = useState(false), [invite, setInvite] = useState(false)
  const [page, setPage] = useState('command'), [items, setItems] = useState([]), [selId, setSelId] = useState(null), [apiErr, setApiErr] = useState('')
  const [layers, setLayers] = useState({ incidents: true, risk: true, hospitals: true, shelters: true, quakes: true })
  const [quakes] = useJson(QUAKE_URL)
  const clear = () => { setToken(null); setUser(null); setItems([]); setSelId(null); setPage('command') }
  useEffect(() => {
    setUnauthorizedHandler(clear)
    health().then((h) => { setDemo(!!h.demo); setInvite(!!h.invite_required) }).catch(() => {})
    if (!getToken()) return setBooting(false)
    me().then((r) => setUser(r.user)).catch(() => setToken(null)).finally(() => setBooting(false))
  }, [])
  const reload = async (focus) => {
    try { const data = await listIncidents(); setItems(data); setApiErr(''); if (focus) setSelId(focus); else if (!selId && data[0]) setSelId(data[0].id) }
    catch (e) { if (getToken()) setApiErr(e.message) }
  }
  useEffect(() => { if (user) reload() }, [user])
  const onAuthed = ({ token, user: u }) => { setToken(token); setUser(u) }
  const out = async () => { try { await logout() } catch { /* already invalid */ } clear() }
  const sel = items.find((i) => i.id === selId) || null
  if (booting) return <div className="flex min-h-screen items-center justify-center"><Loader2 className="animate-spin text-electric" size={32} /></div>
  if (!user) return <Auth onAuthed={onAuthed} demo={demo} invite={invite} />
  const props = { items, sel, reload: () => reload(selId), setSel: setSelId, user }
  const views = { command: <Overview {...props} layers={layers} quakes={quakes} go={setPage} />, map: <MapPage items={items} sel={sel} layers={layers} quakes={quakes} />, incidents: <Incidents {...props} goAgents={() => setPage('agents')} />, agents: <AgentsPage sel={sel} />, resources: <Resources sel={sel} />, rescue: <Rescue {...props} />, reports: <Reports sel={sel} />, account: <Account user={user} out={out} items={items} /> }
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <nav className="glass m-3 flex shrink-0 gap-1 overflow-x-auto p-3 md:sticky md:top-3 md:h-[calc(100vh-1.5rem)] md:w-60 md:flex-col md:overflow-y-auto">
        <button onClick={() => setPage('command')} className="mb-3 hidden items-center gap-2 px-2 text-lg font-bold text-white md:flex"><Shield className="text-electric" />DisasterMesh</button>
        {NAV.map(([id, label, Icon]) => (
          <button key={id} onClick={() => setPage(id)} className={`flex items-center gap-2 whitespace-nowrap rounded-xl px-3 py-2 text-sm transition ${page === id ? 'bg-electric/20 text-white shadow-[inset_0_0_0_1px_#19c37d55]' : 'text-slate-400 hover:bg-white/5'}`}><Icon size={16} />{label}</button>))}
        <div className="mt-4 hidden md:block">
          <p className="mb-2 px-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Map layers</p>
          {LAYERS.map(([k, label]) => (
            <label key={k} className="flex cursor-pointer items-center gap-2 px-2 py-1 text-sm text-slate-300">
              <input type="checkbox" checked={layers[k]} onChange={() => setLayers({ ...layers, [k]: !layers[k] })} className="accent-electric" />{label}</label>))}
        </div>
        <div className="mt-auto hidden space-y-3 px-1 pt-4 md:block">
          <div className="px-1 text-[11px] text-slate-500">
            <p className="flex items-center gap-1 text-slate-400"><Database size={12} />Data sources</p>
            <p>{demo ? 'Demo agents' : 'Groq'} · Open-Meteo · USGS · OpenStreetMap</p>
          </div>
          <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-black/20 p-2">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-electric/20 text-sm font-bold text-electric">{user.name[0].toUpperCase()}</span>
            <div className="min-w-0 flex-1"><p className="truncate text-sm text-white">{user.name}</p><p className="text-[11px] capitalize text-slate-500">{user.role}</p></div>
            <button onClick={out} title="Log out" aria-label="Log out" className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"><LogOut size={15} /></button>
          </div>
        </div>
      </nav>
      <main className="min-w-0 flex-1 space-y-4 p-3 md:p-6">
        {demo && <Warn>DEMO MODE: reports come from offline rule-based sample agents, not real AI. Remove DISASTERMESH_DEMO to use Groq.</Warn>}
        {apiErr && <Warn>{apiErr}</Warn>}
        <AnimatePresence mode="wait"><motion.div key={page + selId} initial={{ opacity: 0 }} animate={{ opacity: 1 }}>{views[page]}</motion.div></AnimatePresence>
      </main>
    </div>
  )
}
