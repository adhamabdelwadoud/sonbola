import { useState } from 'react'
import { api, setToken } from '../api'
import { useI18n } from '../i18n'
import { Logo } from './Brand'
import GeminiKey, { errText } from './GeminiKey'
import Icon from './Icon'

/** First-run wizard: admin account -> Gemini key -> currency. Shown only while the app has no user. */
export default function Setup({ currencies, onDone, onLang }) {
  const { t, lang } = useI18n()
  const [step, setStep] = useState(0)
  const [acc, setAcc] = useState({ username: 'admin', password: '', confirm: '' })
  const [key, setKey] = useState('')
  const [currency, setCurrency] = useState('SAR')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const pwErr = acc.password && acc.password.length < 8 ? t('pwShort') : acc.confirm && acc.confirm !== acc.password ? t('pwMismatch') : ''
  const accOk = acc.username.trim().length >= 3 && acc.password.length >= 8 && acc.confirm === acc.password
  const finish = async () => {
    setBusy(true); setErr('')
    try {
      const r = await api.setup({ username: acc.username.trim(), password: acc.password, api_key: key || null, currency })
      setToken(r.token); onDone()
    } catch (e) { setErr(errText(t, e)) } finally { setBusy(false) }
  }
  const steps = [t('stepAccount'), t('stepAi'), t('stepCurrency')]
  const input = 'w-full min-h-12 rounded-xl border border-line bg-card px-3 mt-1 outline-none focus:border-coral focus:ring-2 focus:ring-coral/20'
  const seg = (on) => `min-h-11 px-4 rounded-xl border inline-flex items-center gap-2 ${on ? 'bg-coral text-white border-coral' : 'border-line bg-card'}`

  return (
    <div className="min-h-dvh grid place-items-center p-4 bg-surface">
      <div className="w-full max-w-lg rounded-2xl border border-line bg-bg p-6 space-y-5">
        <div className="flex items-center justify-between">
          <Logo className="h-12" />
          <button type="button" onClick={onLang} className="text-sm text-muted min-h-9 px-2">{lang === 'ar' ? 'English' : 'العربية'}</button>
        </div>
        <div><h1 className="text-xl font-bold">{t('setupTitle')}</h1><p className="text-sm text-muted">{t('setupIntro')}</p></div>
        <ol className="flex gap-2" aria-label="steps">
          {steps.map((s, i) => (
            <li key={s} className={`flex-1 rounded-xl px-2 py-2 text-xs font-semibold text-center border ${i === step ? 'border-coral text-coral-700 dark:text-coral-300 bg-coral-50 dark:bg-coral/10' : i < step ? 'border-line text-ink' : 'border-line text-muted'}`} aria-current={i === step ? 'step' : undefined}>
              {i < step && <Icon name="check" size={14} className="inline -mt-0.5 me-1 text-coral" />}{i + 1}. {s}
            </li>
          ))}
        </ol>

        {step === 0 && (
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (accOk) setStep(1) }}>
            <p className="text-sm">{t('accountHint')}</p>
            <label className="block text-sm font-medium">{t('username')}<input className={input} dir="ltr" autoComplete="username" value={acc.username} onChange={(e) => setAcc({ ...acc, username: e.target.value })} /></label>
            <label className="block text-sm font-medium">{t('password')}<input className={input} dir="ltr" type="password" autoComplete="new-password" value={acc.password} onChange={(e) => setAcc({ ...acc, password: e.target.value })} autoFocus /></label>
            <label className="block text-sm font-medium">{t('confirmPw')}<input className={input} dir="ltr" type="password" autoComplete="new-password" value={acc.confirm} onChange={(e) => setAcc({ ...acc, confirm: e.target.value })} /></label>
            {pwErr && <p role="alert" className="text-sm text-coral-700 dark:text-coral-300">{pwErr}</p>}
            <div className="flex justify-end"><button className="min-h-11 px-6 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={!accOk}>{t('next')}</button></div>
          </form>
        )}

        {step === 1 && (
          <div className="space-y-4">
            <GeminiKey onSubmit={async (k) => { await api.testKey(k); setKey(k); setTimeout(() => setStep(2), 700) }} />
            <div className="flex justify-between gap-2 border-t border-line pt-4">
              <button className="min-h-11 px-4 rounded-xl border border-line" onClick={() => setStep(0)}>{t('back')}</button>
              <button className="min-h-11 px-4 rounded-xl text-muted hover:text-ink" onClick={() => { setKey(''); setStep(2) }} title={t('keyLater')}>{t('skip')}</button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <p className="text-sm">{t('currencyHint')}</p>
            <div className="flex flex-wrap gap-2">
              {currencies.map((c) => <button key={c} type="button" className={seg(currency === c)} aria-pressed={currency === c} onClick={() => setCurrency(c)}>{t('cur_' + c)}</button>)}
            </div>
            {!key && <p className="text-sm rounded-xl border border-coral/40 bg-coral-50 dark:bg-coral/10 p-3">{t('keyLater')}</p>}
            {err && <p role="alert" className="text-sm text-coral-700 dark:text-coral-300">{err}</p>}
            <div className="flex justify-between gap-2 border-t border-line pt-4">
              <button className="min-h-11 px-4 rounded-xl border border-line" onClick={() => setStep(1)}>{t('back')}</button>
              <button className="min-h-11 px-6 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={busy} onClick={finish}>{t('finish')}</button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
