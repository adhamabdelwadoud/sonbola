import { useRef, useState } from 'react'
import { useI18n } from '../i18n'
import Icon from './Icon'

export default function Composer({ onSend, onFiles, busy, uploadPct, accept }) {
  const { t } = useI18n()
  const [text, setText] = useState('')
  const fileRef = useRef(null)
  const taRef = useRef(null)

  const submit = () => {
    const v = text.trim()
    if (!v || busy) return
    onSend(v)
    setText('')
    if (taRef.current) taRef.current.style.height = 'auto'
  }
  const grow = (el) => { el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 160) + 'px' }

  return (
    <div className="no-print border-t border-line bg-bg px-3 pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
      {uploadPct !== null && (
        <div className="max-w-3xl mx-auto mb-2" role="progressbar" aria-valuenow={uploadPct} aria-label={t('uploading')}>
          <div className="text-xs text-muted mb-1">{t('uploading')} {uploadPct}%</div>
          <div className="h-1.5 rounded-full bg-surface overflow-hidden"><div className="h-full bg-coral transition-all" style={{ width: `${uploadPct}%` }} /></div>
        </div>
      )}
      <div className="max-w-3xl mx-auto flex items-end gap-2 rounded-2xl border border-line bg-card px-2 py-1.5 focus-within:border-coral focus-within:ring-2 focus-within:ring-coral/20">
        <input ref={fileRef} type="file" multiple hidden accept={accept} onChange={(e) => { onFiles(e.target.files); e.target.value = '' }} />
        <button type="button" onClick={() => fileRef.current?.click()} disabled={busy} aria-label={t('attach')} title={t('attach')}
          className="shrink-0 w-11 h-11 grid place-items-center rounded-xl text-muted hover:text-coral hover:bg-surface disabled:opacity-40"><Icon name="paperclip" size={22} /></button>
        <textarea ref={taRef} rows={1} value={text} placeholder={t('placeholder')} aria-label={t('placeholder')} dir="auto"
          onChange={(e) => { setText(e.target.value); grow(e.target) }}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit() } }}
          className="flex-1 bg-transparent resize-none outline-none py-2.5 px-1 max-h-40 placeholder:text-muted" />
        <button type="button" onClick={submit} disabled={busy || !text.trim()} aria-label={t('send')} title={t('send')}
          className="shrink-0 w-11 h-11 grid place-items-center rounded-xl bg-coral text-white hover:bg-coral-600 disabled:opacity-40 disabled:hover:bg-coral">
          <svg viewBox="0 0 24 24" className="w-5 h-5 rtl:-scale-x-100" fill="currentColor"><path d="M3.4 20.4 21 12 3.4 3.6 3.4 10.2 15 12 3.4 13.8z" /></svg>
        </button>
      </div>
    </div>
  )
}
