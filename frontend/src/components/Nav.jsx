import { useI18n } from '../i18n'
import { Logo } from './Brand'
import Icon from './Icon'

const kb = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB')

export function FilesList({ files, onDelete }) {
  const { t, lang } = useI18n()
  return (
    <div>
      <h3 className="text-xs font-semibold text-muted px-1 mb-2">{t('files')}</h3>
      {files.length === 0 ? <p className="text-sm text-muted px-1">{t('noFiles')}</p> : (
        <ul className="space-y-1.5">
          {files.map((f) => (
            <li key={f.id} className="group flex items-center gap-2 rounded-xl border border-line bg-card px-2.5 py-2 text-sm">
              <Icon name={f.kind === 'table' ? 'table' : 'file'} className="text-coral" />
              <div className="min-w-0 flex-1">
                <div className="truncate" dir="ltr" style={{ textAlign: 'start' }} title={f.name}>{f.name}</div>
                <div className="text-xs text-muted">{kb(f.size)}{f.rows ? ` · ${f.rows.toLocaleString(lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-US')} ${t('rows')}` : ''}{f.chunks ? ` · ${f.chunks} chunks` : ''}</div>
              </div>
              <button onClick={() => onDelete(f)} aria-label={t('delete')} title={t('delete')} className="w-9 h-9 grid place-items-center rounded-lg text-muted hover:text-coral hover:bg-surface"><Icon name="x" size={16} /></button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function NavContent({ departments, deptId, onDept, convs, convId, onConv, onDelConv, onNew, files, onDeleteFile, user, onSettings, onLogout, showFiles }) {
  const { t, lang } = useI18n()
  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="p-4 flex items-center justify-between"><Logo className="h-9" /></div>
      <div className="px-3">
        <button onClick={onNew} className="w-full min-h-11 rounded-xl bg-coral text-white font-semibold hover:bg-coral-600 flex items-center justify-center gap-2"><Icon name="plus" size={18} /> {t('newChat')}</button>
      </div>
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5" aria-label={t('departments')}>
        <div>
          <h3 className="text-xs font-semibold text-muted px-1 mb-2">{t('departments')}</h3>
          <ul className="space-y-1">
            {departments.map((d) => (
              <li key={d.id}>
                <button onClick={() => onDept(d.id)} aria-current={d.id === deptId}
                  className={`w-full min-h-11 flex items-center gap-2.5 rounded-xl px-3 text-start ${d.id === deptId ? 'bg-surface font-semibold text-coral-700 dark:text-coral-300 border border-coral/30' : 'hover:bg-surface border border-transparent'}`}>
                  <Icon name={d.icon} className={d.id === deptId ? 'text-coral' : 'text-muted'} /><span className="truncate">{d.name[lang]}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="text-xs font-semibold text-muted px-1 mb-2">{t('history')}</h3>
          <ul className="space-y-0.5">
            {convs.map((c) => (
              <li key={c.id} className={`group flex items-center rounded-xl ${c.id === convId ? 'bg-surface' : 'hover:bg-surface'}`}>
                <button onClick={() => onConv(c.id)} className="flex-1 min-w-0 min-h-11 px-3 text-start truncate text-sm" dir="auto">{c.title || '…'}</button>
                <button onClick={() => onDelConv(c.id)} aria-label={t('delete')} className="w-9 h-9 grid place-items-center text-muted hover:text-coral"><Icon name="x" size={16} /></button>
              </li>
            ))}
          </ul>
        </div>
        {showFiles && <FilesList files={files} onDelete={onDeleteFile} />}
      </nav>
      <div className="border-t border-line p-3 flex items-center gap-2">
        <div className="min-w-0 flex-1 text-sm"><div className="truncate font-medium" dir="ltr" style={{ textAlign: 'start' }}>{user.username}</div><div className="text-xs text-muted">{user.role === 'admin' ? t('admin') : t('manager')}</div></div>
        <button onClick={onSettings} aria-label={t('settings')} title={t('settings')} className="w-11 h-11 grid place-items-center rounded-xl hover:bg-surface text-muted hover:text-coral"><Icon name="sliders" /></button>
        <button onClick={onLogout} aria-label={t('logout')} title={t('logout')} className="w-11 h-11 grid place-items-center rounded-xl hover:bg-surface text-muted hover:text-coral"><Icon name="logout" /></button>
      </div>
    </div>
  )
}

export function Sheet({ open, onClose, children }) {
  if (!open) return null
  return (
    <div className="lg:hidden fixed inset-0 z-40" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="sheet absolute bottom-0 inset-x-0 max-h-[88dvh] h-[88dvh] rounded-t-2xl bg-bg border-t border-line flex flex-col">
        <div className="flex justify-center pt-2"><span className="w-10 h-1.5 rounded-full bg-line" /></div>
        {children}
      </div>
    </div>
  )
}
