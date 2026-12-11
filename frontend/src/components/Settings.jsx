import { useState } from 'react'
import { api } from '../api'
import { useI18n } from '../i18n'
import AdminDepartments from './AdminDepartments'
import AdminUsers from './AdminUsers'
import GeminiKey, { errText } from './GeminiKey'
import Icon from './Icon'

const seg = (on) => `min-h-11 px-4 rounded-xl border inline-flex items-center gap-2 ${on ? 'bg-coral text-white border-coral' : 'border-line bg-card'}`
const input = 'w-full min-h-11 rounded-xl border border-line bg-card px-3 outline-none focus:border-coral'

export default function Settings({ cfg, user, lang, dark, onLang, onDark, onClose, departments, onCfg, reload, tab: tab0 = 'general' }) {
  const { t } = useI18n()
  const admin = user.role === 'admin'
  const [tab, setTab] = useState(admin ? tab0 : 'general')
  const tabs = [['general', 'sliders', t('tabGeneral')], ...(admin ? [['ai', 'key', t('tabAi')], ['departments', 'layers', t('tabDepts')], ['users', 'users', t('tabUsers')]] : [])]
  return (
    <div className="fixed inset-0 z-50 grid place-items-center p-3" role="dialog" aria-modal="true" aria-label={t('settings')}>
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="relative w-full max-w-2xl h-[min(44rem,92dvh)] flex flex-col rounded-2xl bg-bg border border-line">
        <div className="flex items-center justify-between p-4 pb-2"><h2 className="text-lg font-bold">{t('settings')}</h2><button onClick={onClose} className="w-10 h-10 grid place-items-center rounded-xl hover:bg-surface" aria-label={t('close')}><Icon name="x" /></button></div>
        {tabs.length > 1 && (
          <div role="tablist" className="flex gap-1 px-4 border-b border-line overflow-x-auto">
            {tabs.map(([id, ic, label]) => (
              <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
                className={`min-h-11 px-3 -mb-px border-b-2 inline-flex items-center gap-1.5 text-sm font-semibold whitespace-nowrap ${tab === id ? 'border-coral text-coral-700 dark:text-coral-300' : 'border-transparent text-muted hover:text-ink'}`}>
                <Icon name={ic} size={17} /> {label}
              </button>
            ))}
          </div>
        )}
        <div className="flex-1 overflow-y-auto p-4 space-y-5" role="tabpanel">
          {tab === 'general' && <General cfg={cfg} admin={admin} lang={lang} dark={dark} onLang={onLang} onDark={onDark} onCfg={onCfg} />}
          {tab === 'ai' && <Ai cfg={cfg} reload={reload} />}
          {tab === 'departments' && <AdminDepartments icons={cfg.icons || []} onChanged={reload} />}
          {tab === 'users' && <AdminUsers me={user} departments={departments} />}
        </div>
      </div>
    </div>
  )
}

function General({ cfg, admin, lang, dark, onLang, onDark, onCfg }) {
  const { t } = useI18n()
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
  return (
    <>
      <section className="space-y-2">
        <h3 className="text-sm font-semibold">{t('language')}</h3>
        <div className="flex gap-2"><button className={seg(lang === 'ar')} onClick={() => onLang('ar')}>العربية</button><button className={seg(lang === 'en')} onClick={() => onLang('en')}>English</button></div>
        <h3 className="text-sm font-semibold pt-2">{t('theme')}</h3>
        <div className="flex gap-2"><button className={seg(!dark)} onClick={() => onDark(false)}><Icon name="sun" size={18} /> {t('light')}</button><button className={seg(dark)} onClick={() => onDark(true)}><Icon name="moon" size={18} /> {t('dark')}</button></div>
      </section>
      {admin && (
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
      <form onSubmit={changePw} className="space-y-2">
        <h3 className="text-sm font-semibold">{t('changePw')}</h3>
        <input className={input} dir="ltr" type="password" autoComplete="current-password" placeholder={t('currentPw')} value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} />
        <input className={input} dir="ltr" type="password" autoComplete="new-password" placeholder={t('newPw')} value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} />
        <button className="min-h-11 px-5 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={!pw.current || pw.next.length < 8}>{t('changePw')}</button>
        {pwMsg && <p className="text-sm" role="status">{pwMsg}</p>}
      </form>
      <p className="text-xs text-muted">{t('allowed')}: <span dir="ltr">{cfg.limits.extensions.join(' ')}</span> · ≤ {cfg.limits.max_upload_mb} MB</p>
    </>
  )
}

function Ai({ cfg, reload }) {
  const { t } = useI18n()
  const llm = cfg.llm
  const [changing, setChanging] = useState(!llm.ok)
  const [model, setModel] = useState(llm.model || '')
  const [mMsg, setMMsg] = useState('')
  const saveModel = async (e) => {
    e.preventDefault(); setMMsg('')
    try { await api.saveAi({ model }); setMMsg(t('saved')); reload() } catch (er) { setMMsg(errText(t, er)) }
  }
  return (
    <>
      <section className="rounded-xl border border-line p-3 flex items-center gap-3">
        <span className={`w-3 h-3 rounded-full ${llm.ok ? 'bg-green-600' : 'bg-coral'}`} aria-hidden="true" />
        <div className="flex-1">
          <div className="font-semibold">Google Gemini · {llm.ok ? t('aiConnected') : t('aiNotConnected')}</div>
          {llm.key_hint && <div className="text-xs text-muted">{t('currentKey')}: <span dir="ltr">{llm.key_hint}</span> · {t('model')}: <span dir="ltr">{llm.model}</span></div>}
        </div>
        {!changing && <button className="min-h-10 px-3 rounded-xl border border-line text-sm" onClick={() => setChanging(true)}>{t('changeKey')}</button>}
      </section>
      {changing && <GeminiKey onSubmit={async (k) => { await api.saveAi({ api_key: k }); setTimeout(() => { setChanging(false); reload() }, 900) }} />}
      <details className="rounded-xl border border-line p-3">
        <summary className="cursor-pointer text-sm font-semibold">{t('advanced')}</summary>
        <form onSubmit={saveModel} className="space-y-2 mt-3">
          <label className="block text-sm">{t('model')}<input className={input + ' mt-1'} dir="ltr" value={model} onChange={(e) => setModel(e.target.value)} /></label>
          <p className="text-xs text-muted">{t('modelHint')}</p>
          <button className="min-h-10 px-4 rounded-xl border border-line text-sm disabled:opacity-50" disabled={!llm.ok || !model.trim()}>{t('saveModel')}</button>
          {mMsg && <p className="text-sm" role="status">{mMsg}</p>}
        </form>
      </details>
    </>
  )
}
