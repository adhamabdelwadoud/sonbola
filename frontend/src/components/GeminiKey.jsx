import { useState } from 'react'
import { useI18n } from '../i18n'
import Icon from './Icon'

export const STUDIO_URL = 'https://aistudio.google.com/apikey'

/** Server error codes (invalid_key, offline, ...) -> a sentence in the UI language. */
export function errText(t, e) {
  const code = e?.message || String(e)
  const s = t('err_' + code)
  return s === 'err_' + code ? code : s
}

/** Step-by-step help + a field to paste the key. onSubmit(key) must throw on failure. */
export default function GeminiKey({ onSubmit, submitLabel }) {
  const { t } = useI18n()
  const [key, setKey] = useState('')
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null) // {ok, text}
  const go = async (e) => {
    e.preventDefault()
    setBusy(true); setMsg(null)
    try { await onSubmit(key.trim()); setMsg({ ok: true, text: t('keyOk') }) } catch (er) { setMsg({ ok: false, text: errText(t, er) }) } finally { setBusy(false) }
  }
  return (
    <form onSubmit={go} className="space-y-3">
      <p className="text-sm">{t('keyWhy')}</p>
      <ol className="space-y-2 text-sm">
        {['keyStep1', 'keyStep2', 'keyStep3', 'keyStep4'].map((k, i) => (
          <li key={k} className="flex gap-2">
            <span className="w-6 h-6 shrink-0 rounded-full bg-coral text-white text-xs font-bold grid place-items-center">{i + 1}</span>
            <span className="pt-0.5">{t(k)}</span>
          </li>
        ))}
      </ol>
      <a href={STUDIO_URL} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 min-h-11 px-4 rounded-xl border border-coral text-coral-700 dark:text-coral-300 font-semibold hover:bg-coral-50 dark:hover:bg-coral/10">
        <Icon name="external" size={18} /> {t('openStudio')}
      </a>
      <div className="flex gap-2">
        <input className="flex-1 min-w-0 min-h-11 rounded-xl border border-line bg-card px-3 outline-none focus:border-coral" dir="ltr" type={show ? 'text' : 'password'}
          autoComplete="off" spellCheck={false} placeholder={t('keyPlaceholder')} value={key} onChange={(e) => setKey(e.target.value)} aria-label={t('keyTitle')} />
        <button type="button" onClick={() => setShow(!show)} className="w-11 min-h-11 rounded-xl border border-line grid place-items-center text-muted hover:text-coral" aria-label="show"><Icon name="eye" size={18} /></button>
      </div>
      <button className="min-h-11 px-5 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={busy || key.trim().length < 10}>{busy ? t('testing') : (submitLabel || t('testSave'))}</button>
      {msg && <p role="status" className={`text-sm flex items-center gap-1.5 ${msg.ok ? 'text-green-700 dark:text-green-400' : 'text-coral-700 dark:text-coral-300'}`}><Icon name={msg.ok ? 'check' : 'alert'} size={16} /> {msg.text}</p>}
      <p className="text-xs text-muted rounded-xl bg-surface border border-line p-3">{t('keyPrivacy')}</p>
    </form>
  )
}
