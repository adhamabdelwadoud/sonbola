import { useState } from 'react'
import { api, setToken } from '../api'
import { useI18n } from '../i18n'
import { Logo } from './Brand'

export default function Login({ onDone, onLang }) {
  const { t, lang } = useI18n()
  const [u, setU] = useState('')
  const [p, setP] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [slow, setSlow] = useState(false)
  const go = async (e) => {
    e.preventDefault(); setBusy(true); setErr(''); setSlow(false)
    const timer = setTimeout(() => setSlow(true), 4000) // free hosting sleeps when idle: the first request can take ~1 minute
    try { const r = await api.login(u.trim(), p); setToken(r.token); onDone() } catch { setErr(t('loginFail')) } finally { clearTimeout(timer); setBusy(false); setSlow(false) }
  }
  const input = 'w-full min-h-12 rounded-xl border border-line bg-card px-3 outline-none focus:border-coral focus:ring-2 focus:ring-coral/20'
  return (
    <div className="min-h-dvh grid place-items-center p-4 bg-surface">
      <form onSubmit={go} className="w-full max-w-sm rounded-2xl border border-line bg-bg p-6 space-y-4">
        <div className="flex justify-center"><Logo className="h-16" /></div>
        <div className="text-center"><h1 className="text-xl font-bold">{t('hello')}</h1><p className="text-sm text-muted">{t('helloSub')}</p></div>
        <label className="block text-sm font-medium">{t('username')}<input className={input + ' mt-1'} dir="ltr" autoComplete="username" value={u} onChange={(e) => setU(e.target.value)} autoFocus /></label>
        <label className="block text-sm font-medium">{t('password')}<input className={input + ' mt-1'} dir="ltr" type="password" autoComplete="current-password" value={p} onChange={(e) => setP(e.target.value)} /></label>
        {slow && <p role="status" className="text-sm text-muted">{t('waking')}</p>}
        {err && <p role="alert" className="text-sm text-coral-700 dark:text-coral-300">{err}</p>}
        <button disabled={busy || !u || !p} className="w-full min-h-12 rounded-xl bg-coral text-white font-semibold hover:bg-coral-600 disabled:opacity-50">{t('login')}</button>
        <button type="button" onClick={onLang} className="w-full text-sm text-muted min-h-9">{lang === 'ar' ? 'English' : 'العربية'}</button>
      </form>
    </div>
  )
}
