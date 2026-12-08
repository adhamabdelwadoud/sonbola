import { useState } from 'react'
import { api } from '../api'
import { useI18n } from '../i18n'
import Icon from './Icon'

export default function Settings({ cfg, user, lang, dark, onLang, onDark, onClose, departments, onCfg }) {
  const { t } = useI18n()
  const [nu, setNu] = useState({ username: '', password: '', role: 'manager', department: departments[0]?.id })
  const [msg, setMsg] = useState('')
  const [curMsg, setCurMsg] = useState('')
  const [pw, setPw] = useState({ current: '', next: '' })
  const [pwMsg, setPwMsg] = useState('')
  const changePw = async (e) => {
    e.preventDefault(); setPwMsg('')
    try { await api.changePassword(pw.current, pw.next); setPw({ current: '', next: '' }); setPwMsg(t('pwChanged')) } catch (er) { setPwMsg(er.message) }
  }
  const setCurrency = async (currency) => {
    setCurMsg('')
    try { const r = await api.saveSettings({ currency }); onCfg?.({ ...cfg, currency: r.currency }); setCurMsg(t('saved')) } catch (er) { setCurMsg(er.message) }
  }
  const add = async (e) => {
    e.preventDefault(); setMsg('')
    try { await api.createUser({ ...nu, department: nu.role === 'manager' ? nu.department : null }); setMsg(t('userAdded')); setNu({ ...nu, username: '', password: '' }) } catch (er) { setMsg(er.message) }
  }
  const seg = (on) => `min-h-11 px-4 rounded-xl border inline-flex items-center gap-2 ${on ? 'bg-coral text-white border-coral' : 'border-line bg-card'}`
  const input = 'w-full min-h-11 rounded-xl border border-line bg-card px-3 outline-none focus:border-coral'
  return (
    <div className="fixed inset-0 z-50 grid place-items-center p-3" role="dialog" aria-modal="true" aria-label={t('settings')}>
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="relative w-full max-w-lg max-h-[90dvh] overflow-y-auto rounded-2xl bg-bg border border-line p-5 space-y-5">
        <div className="flex items-center justify-between"><h2 className="text-lg font-bold">{t('settings')}</h2><button onClick={onClose} className="w-10 h-10 grid place-items-center rounded-xl hover:bg-surface" aria-label={t('close')}><Icon name="x" /></button></div>
        <section className="space-y-2">
          <h3 className="text-sm font-semibold">{t('language')}</h3>
          <div className="flex gap-2"><button className={seg(lang === 'ar')} onClick={() => onLang('ar')}>العربية</button><button className={seg(lang === 'en')} onClick={() => onLang('en')}>English</button></div>
          <h3 className="text-sm font-semibold pt-2">{t('theme')}</h3>
          <div className="flex gap-2"><button className={seg(!dark)} onClick={() => onDark(false)}><Icon name="sun" size={18} /> {t('light')}</button><button className={seg(dark)} onClick={() => onDark(true)}><Icon name="moon" size={18} /> {t('dark')}</button></div>
        </section>
        <section className="space-y-2">
          <h3 className="text-sm font-semibold">{t('provider')}</h3>
          <p className="text-sm"><b dir="ltr">{cfg.llm.provider}</b> · {t('model')}: <span dir="ltr">{cfg.llm.model || '—'}</span></p>
          <p role="note" className={`text-sm rounded-xl p-3 border ${cfg.llm.is_cloud ? 'border-coral bg-coral-50 dark:bg-coral/10' : 'border-line bg-surface'}`}>{cfg.llm.is_cloud ? t('cloudWarn') : t('localOk')}</p>
          <p className="text-xs text-muted">{t('allowed')}: <span dir="ltr">{cfg.limits.extensions.join(' ')}</span> · ≤ {cfg.limits.max_upload_mb} MB</p>
        </section>
        <form onSubmit={changePw} className="space-y-2">
          <h3 className="text-sm font-semibold">{t('changePw')}</h3>
          <input className={input} dir="ltr" type="password" autoComplete="current-password" placeholder={t('currentPw')} value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} />
          <input className={input} dir="ltr" type="password" autoComplete="new-password" placeholder={t('newPw')} value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} />
          <button className="min-h-11 px-5 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={!pw.current || pw.next.length < 8}>{t('changePw')}</button>
          {pwMsg && <p className="text-sm" role="status">{pwMsg}</p>}
        </form>
        {user.role === 'admin' && (
          <section className="space-y-2">
            <h3 className="text-sm font-semibold">{t('currency')}</h3>
            <div className="flex flex-wrap gap-2">
              {(cfg.currencies || ['SAR', 'EGP', 'USD', 'NONE']).map((c) => (
                <button key={c} type="button" className={seg(cfg.currency === c)} aria-pressed={cfg.currency === c} onClick={() => setCurrency(c)}>{t('cur_' + c)}</button>
              ))}
            </div>
            <p className="text-xs text-muted">{t('currencyHint')}</p>
            {curMsg && <p className="text-sm" role="status">{curMsg}</p>}
          </section>
        )}
        {user.role === 'admin' && (
          <form onSubmit={add} className="space-y-2">
            <h3 className="text-sm font-semibold">{t('addUser')}</h3>
            <input className={input} dir="ltr" placeholder={t('username')} value={nu.username} onChange={(e) => setNu({ ...nu, username: e.target.value })} />
            <input className={input} dir="ltr" type="password" placeholder={t('password')} value={nu.password} onChange={(e) => setNu({ ...nu, password: e.target.value })} />
            <select className={input} value={nu.role} onChange={(e) => setNu({ ...nu, role: e.target.value })} aria-label={t('role')}><option value="manager">{t('manager')}</option><option value="admin">{t('admin')}</option></select>
            {nu.role === 'manager' && <select className={input} value={nu.department} onChange={(e) => setNu({ ...nu, department: e.target.value })} aria-label={t('chooseDept')}>{departments.map((d) => <option key={d.id} value={d.id}>{d.name[lang]}</option>)}</select>}
            <button className="min-h-11 px-5 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={nu.username.length < 3 || nu.password.length < 6}>{t('create')}</button>
            {msg && <p className="text-sm" role="status">{msg}</p>}
          </form>
        )}
      </div>
    </div>
  )
}
