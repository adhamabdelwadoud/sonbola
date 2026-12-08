import { useEffect, useRef, useState } from 'react'
import { useI18n } from '../i18n'
import Icon from './Icon'

/** Name of the open chat, shown above the messages; the pencil turns it into an input (Enter saves, Esc cancels). */
export default function ChatTitle({ title, onRename }) {
  const { t } = useI18n()
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(title)
  const [saving, setSaving] = useState(false)
  const input = useRef(null)

  useEffect(() => { if (!editing) setValue(title) }, [title, editing])
  useEffect(() => { if (editing) input.current?.select() }, [editing])

  const save = async () => {
    const v = value.trim()
    if (!v || v === title) { setEditing(false); setValue(title); return }
    setSaving(true)
    try { await onRename(v); setEditing(false) } catch { /* message shown by the parent */ } finally { setSaving(false) }
  }
  const cancel = () => { setEditing(false); setValue(title) }
  const btn = 'w-9 h-9 shrink-0 grid place-items-center rounded-lg text-muted hover:text-coral hover:bg-surface disabled:opacity-50'

  return (
    <div className="no-print shrink-0 border-b border-line bg-bg">
      <div className="max-w-3xl mx-auto px-3 min-h-12 flex items-center gap-1">
        {editing ? (
          <form className="flex-1 min-w-0 flex items-center gap-1" onSubmit={(e) => { e.preventDefault(); save() }}>
            <input ref={input} value={value} maxLength={120} dir="auto" disabled={saving} aria-label={t('chatName')}
              onChange={(e) => setValue(e.target.value)} onKeyDown={(e) => { if (e.key === 'Escape') cancel() }}
              className="flex-1 min-w-0 min-h-10 rounded-lg border border-coral bg-card px-3 font-semibold outline-none focus:ring-2 focus:ring-coral/20" />
            <button type="submit" className={btn} disabled={saving || !value.trim()} aria-label={t('save')} title={t('save')}><Icon name="check" size={18} /></button>
            <button type="button" className={btn} onClick={cancel} aria-label={t('cancel')} title={t('cancel')}><Icon name="x" size={18} /></button>
          </form>
        ) : (
          <>
            <h2 className="flex-1 min-w-0 truncate font-semibold" dir="auto" title={title}>{title || t('newChat')}</h2>
            <button className={btn} onClick={() => setEditing(true)} aria-label={t('rename')} title={t('rename')}><Icon name="pencil" size={17} /></button>
          </>
        )}
      </div>
    </div>
  )
}
