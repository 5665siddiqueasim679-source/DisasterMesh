import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Shield, Mail, Lock, User, Eye, EyeOff, Loader2, AlertTriangle, Radar, Bot, HeartPulse } from 'lucide-react'
import { login, signup } from './api.js'

const FEATURES = [[Bot, '7 AI agents, one report'], [Radar, 'Live weather, quake & map data'], [HeartPulse, 'Human approval on every critical action']]

function strength(p) {
  let s = 0
  if (p.length >= 8) s++
  if (/[A-Za-z]/.test(p) && /\d/.test(p)) s++
  if (p.length >= 12 || /[^A-Za-z0-9]/.test(p)) s++
  return s
}

export default function Auth({ onAuthed, demo, invite }) {
  const [mode, setMode] = useState('login')
  const [f, setF] = useState({ name: '', email: '', password: '', confirm: '', invite_code: '' })
  const [show, setShow] = useState(false), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const isUp = mode === 'signup'
  const st = strength(f.password)

  const submit = async (e) => {
    e.preventDefault(); setErr('')
    if (isUp) {
      if (f.name.trim().length < 2) return setErr('Please enter your full name')
      if (f.password.length < 8 || !/[A-Za-z]/.test(f.password) || !/\d/.test(f.password)) return setErr('Password needs 8+ characters with letters and numbers')
      if (f.password !== f.confirm) return setErr('Passwords do not match')
    }
    setBusy(true)
    try {
      const out = isUp ? await signup({ name: f.name, email: f.email, password: f.password, invite_code: f.invite_code }) : await login({ email: f.email, password: f.password })
      onAuthed(out)
    } catch (e2) { setErr(e2.message) } finally { setBusy(false) }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="grid-bg relative hidden overflow-hidden border-r border-white/10 lg:block">
        <div className="absolute left-[72%] top-[30%] h-[560px] w-[560px] -translate-x-1/2 -translate-y-1/2">
          {[1, 0.72, 0.44].map((s) => <div key={s} className="absolute inset-0 m-auto rounded-full border border-electric/25" style={{ width: `${s * 100}%`, height: `${s * 100}%` }} />)}
          <div className="radar-sweep absolute inset-0 rounded-full" />
          {[[22, 30], [68, 24], [58, 70], [30, 66], [48, 46]].map(([x, y], i) => (
            <span key={i} className="absolute" style={{ left: `${x}%`, top: `${y}%` }}>
              <span className="ping absolute -inset-3 rounded-full bg-electric/50" style={{ animationDelay: `${i * 0.5}s` }} />
              <span className="relative block h-2.5 w-2.5 rounded-full bg-electric shadow-[0_0_12px_#19c37d]" />
            </span>))}
        </div>
        <div className="relative flex h-full flex-col justify-between p-12">
          <div className="flex items-center gap-3 text-2xl font-bold text-white"><Shield className="text-electric" size={30} />DisasterMesh</div>
          <div className="max-w-md">
            <h1 className="text-4xl font-bold leading-tight text-white">Coordinate emergencies <span className="text-electric">faster</span>, with a human in the loop.</h1>
            <ul className="mt-6 space-y-3">{FEATURES.map(([Icon, t]) => <li key={t} className="flex items-center gap-3 text-slate-300"><span className="rounded-lg bg-electric/15 p-2 text-electric"><Icon size={16} /></span>{t}</li>)}</ul>
          </div>
          <p className="text-xs text-slate-500">Decision support only. Contact local emergency services (Rescue 1122 in Pakistan).</p>
        </div>
      </div>

      <div className="flex items-center justify-center p-6">
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="w-full max-w-md">
          <div className="mb-6 flex items-center gap-2 text-xl font-bold text-white lg:hidden"><Shield className="text-electric" />DisasterMesh</div>
          <div className="glass p-7">
            <div className="mb-6 grid grid-cols-2 rounded-xl bg-black/30 p-1 text-sm font-semibold">
              {[['login', 'Log in'], ['signup', 'Create account']].map(([k, l]) => (
                <button key={k} type="button" onClick={() => { setMode(k); setErr('') }} className={`rounded-lg py-2 transition ${mode === k ? 'bg-electric text-[#04120d]' : 'text-slate-400 hover:text-white'}`}>{l}</button>))}
            </div>
            <h2 className="text-2xl font-bold text-white">{isUp ? 'Create your account' : 'Welcome back'}</h2>
            <p className="mb-5 mt-1 text-sm text-slate-400">{isUp ? 'The first account created becomes the administrator.' : 'Log in to open the command center.'}</p>
            <form onSubmit={submit} className="space-y-3" noValidate>
              <AnimatePresence initial={false}>
                {isUp && <motion.div key="n" initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                  <Field icon={User}><input className="input pl-9" placeholder="Full name" autoComplete="name" value={f.name} onChange={set('name')} /></Field></motion.div>}
              </AnimatePresence>
              <Field icon={Mail}><input className="input pl-9" type="email" placeholder="Email" autoComplete="email" value={f.email} onChange={set('email')} /></Field>
              <Field icon={Lock}>
                <input className="input px-9" type={show ? 'text' : 'password'} placeholder="Password" autoComplete={isUp ? 'new-password' : 'current-password'} value={f.password} onChange={set('password')} />
                <button type="button" aria-label="Show password" onClick={() => setShow(!show)} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-white">{show ? <EyeOff size={16} /> : <Eye size={16} />}</button>
              </Field>
              {isUp && <>
                <div className="flex items-center gap-1" aria-label="Password strength">{[0, 1, 2].map((i) => <span key={i} className="h-1 flex-1 rounded-full" style={{ background: i < st ? ['#ef4444', '#f59e0b', '#19c37d'][st - 1] : '#ffffff18' }} />)}
                  <span className="ml-2 text-xs text-slate-500">{['', 'Weak', 'Good', 'Strong'][st]}</span></div>
                <Field icon={Lock}><input className="input pl-9" type={show ? 'text' : 'password'} placeholder="Confirm password" autoComplete="new-password" value={f.confirm} onChange={set('confirm')} /></Field>
                {invite && <Field icon={Shield}><input className="input pl-9" placeholder="Invite code" autoComplete="off" value={f.invite_code} onChange={set('invite_code')} /></Field>}
              </>}
              {err && <p role="alert" className="flex gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-300"><AlertTriangle size={15} className="mt-0.5 shrink-0" />{err}</p>}
              <button className="btn flex w-full items-center justify-center gap-2 py-2.5" disabled={busy}>{busy && <Loader2 size={16} className="animate-spin" />}{isUp ? 'Create account' : 'Log in'}</button>
            </form>
            <p className="mt-5 text-center text-sm text-slate-400">{isUp ? 'Already registered?' : 'New here?'} <button className="font-semibold text-electric hover:underline" onClick={() => { setMode(isUp ? 'login' : 'signup'); setErr('') }}>{isUp ? 'Log in' : 'Create an account'}</button></p>
          </div>
          {demo && <p className="mt-4 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-center text-xs text-amber-300">DEMO MODE: offline sample agents, not real AI analysis.</p>}
        </motion.div>
      </div>
    </div>
  )
}
const Field = ({ icon: Icon, children }) => <div className="relative"><Icon size={16} className="pointer-events-none absolute left-3 top-1/2 z-10 -translate-y-1/2 text-slate-500" />{children}</div>
