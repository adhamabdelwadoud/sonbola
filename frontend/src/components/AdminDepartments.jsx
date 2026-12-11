import { useEffect, useState } from 'react'
import { api } from '../api'
import { useI18n } from '../i18n'
import { errText } from './GeminiKey'
import Icon from './Icon'

const EMPTY = { name: { ar: '', en: '' }, description: { ar: '', en: '' }, icon: 'layers', starters: { ar: [], en: [] }, enabled: true }
const input = 'w-full min-h-11 rounded-xl border border-line bg-card px-3 outline-none focus:border-coral'
const small = 'w-10 h-10 rounded-xl grid place-items-center text-muted hover:bg-surface hover:text-coral disabled:opacity-30 disabled:hover:bg-transparent'

/** Admin: turn departments on/off, add, edit, reorder, delete. onChanged() reloads the app config. */
export default function AdminDepartments({ icons, onChanged }) {
  const { t, lang } = useI18n()
  const [list, setList] = useState(null)
  const [edit, setEdit] = useState(null) // {id?, ...dept}
  const [del, setDel] = useState(null)
  const [msg, setMsg] = useState('')

  const load = async () => setList(await api.adminDepts())
  useEffect(() => { load().catch((e) => setMsg(e.message)) }, [])
  const act = async (fn) => {
    setMsg('')
    try { await fn(); await load(); onChanged?.() } catch (e) { setMsg(errText(t, e)) }
  }
  const body = (d) => ({ name: d.name, description: d.description, icon: d.icon, starters: d.starters, enabled: d.enabled })
  const move = (i, dir) => act(() => { const ids = list.map((d) => d.id); [ids[i], ids[i + dir]] = [ids[i + dir], ids[i]]; return api.orderDepts(ids) })

  if (edit) return <DeptForm d={edit} icons={icons} onCancel={() => setEdit(null)} onSave={(d) => act(async () => { await (d.id ? api.editDept(d.id, body(d)) : api.addDept(body(d))); setEdit(null) })} msg={msg} />
  if (!list) return <p className="text-sm text-muted">…</p>
  return (
    <div className="space-y-3">
      <p className="text-xs text-muted">{t('deptsHint')}</p>
      <ul className="space-y-2">
        {list.map((d, i) => (
          <li key={d.id} className={`rounded-xl border border-line p-2 ${d.enabled ? 'bg-card' : 'bg-surface'}`}>
            <div className="flex items-center gap-2">
              <Icon name={d.icon} className={d.enabled ? 'text-coral ms-1' : 'text-muted ms-1'} />
              <div className="flex-1 min-w-0">
                <div className={`font-semibold truncate ${d.enabled ? '' : 'text-muted'}`}>{d.name[lang]}</div>
                <div className="text-xs text-muted">{d.files} {t('fileCount')} · {d.chats} {t('chatCount')}</div>
              </div>
              <label className="flex items-center gap-1.5 text-xs cursor-pointer select-none">
                <input type="checkbox" className="peer sr-only" checked={d.enabled} onChange={() => act(() => api.editDept(d.id, { ...body(d), enabled: !d.enabled }))} />
                <span className="w-10 h-6 rounded-full bg-line peer-checked:bg-coral relative transition after:absolute after:top-1 after:start-1 after:w-4 after:h-4 after:rounded-full after:bg-white after:transition peer-checked:after:translate-x-4 rtl:peer-checked:after:-translate-x-4 peer-focus-visible:ring-2 ring-coral/40" />
                <span className="w-10">{d.enabled ? t('enabled') : t('disabled')}</span>
              </label>
              <button className={small} disabled={i === 0} onClick={() => move(i, -1)} aria-label={t('moveUp')} title={t('moveUp')}><Icon name="up" size={18} /></button>
              <button className={small} disabled={i === list.length - 1} onClick={() => move(i, 1)} aria-label={t('moveDown')} title={t('moveDown')}><Icon name="down" size={18} /></button>
              <button className={small} onClick={() => { setMsg(''); setEdit(d) }} aria-label={t('editDept')} title={t('editDept')}><Icon name="pencil" size={18} /></button>
              <button className={small} onClick={() => setDel(del === d.id ? null : d.id)} aria-label={t('delete')} title={t('delete')}><Icon name="trash" size={18} /></button>
            </div>
            {del === d.id && (
              <div role="alertdialog" className="mt-2 rounded-xl border border-coral/40 bg-coral-50 dark:bg-coral/10 p-3 space-y-2 text-sm">
                <p className="font-semibold">{t('deptDeleteQ')}</p>
                <p>{t('deptDeleteInfo').replace('{files}', d.files).replace('{chats}', d.chats).replace('{users}', d.users)}</p>
                <div className="flex gap-2">
                  <button className="min-h-10 px-4 rounded-xl bg-coral text-white font-semibold" onClick={() => act(async () => { await api.deleteDept(d.id); setDel(null) })}>{t('confirmDelete')}</button>
                  <button className="min-h-10 px-4 rounded-xl border border-line bg-card" onClick={() => setDel(null)}>{t('cancel')}</button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
      {msg && <p role="alert" className="text-sm text-coral-700 dark:text-coral-300">{msg}</p>}
      <button className="min-h-11 px-4 rounded-xl bg-coral text-white font-semibold inline-flex items-center gap-2" onClick={() => { setMsg(''); setEdit(EMPTY) }}><Icon name="plus" size={18} /> {t('addDept')}</button>
    </div>
  )
}

function DeptForm({ d, icons, onSave, onCancel, msg }) {
  const { t } = useI18n()
  const [f, setF] = useState({ ...d, startersText: { ar: d.starters.ar.join('\n'), en: d.starters.en.join('\n') } })
  const set = (path, v) => setF((x) => { const y = structuredClone(x); const [a, b] = path.split('.'); b ? (y[a][b] = v) : (y[a] = v); return y })
  const lines = (s) => s.split('\n').map((q) => q.trim()).filter(Boolean).slice(0, 8)
  const submit = (e) => { e.preventDefault(); onSave({ ...f, starters: { ar: lines(f.startersText.ar), en: lines(f.startersText.en) } }) }
  return (
    <form onSubmit={submit} className="space-y-3">
      <h3 className="font-semibold">{d.id ? t('editDept') : t('addDept')}</h3>
      <div className="grid sm:grid-cols-2 gap-2">
        <label className="text-sm">{t('deptNameAr')}<input className={input + ' mt-1'} dir="rtl" value={f.name.ar} onChange={(e) => set('name.ar', e.target.value)} autoFocus /></label>
        <label className="text-sm">{t('deptNameEn')}<input className={input + ' mt-1'} dir="ltr" value={f.name.en} onChange={(e) => set('name.en', e.target.value)} /></label>
        <label className="text-sm">{t('deptDescAr')}<input className={input + ' mt-1'} dir="rtl" value={f.description.ar} onChange={(e) => set('description.ar', e.target.value)} /></label>
        <label className="text-sm">{t('deptDescEn')}<input className={input + ' mt-1'} dir="ltr" value={f.description.en} onChange={(e) => set('description.en', e.target.value)} /></label>
      </div>
      <fieldset>
        <legend className="text-sm mb-1">{t('icon')}</legend>
        <div className="flex flex-wrap gap-1.5">
          {icons.map((ic) => (
            <button key={ic} type="button" aria-pressed={f.icon === ic} aria-label={ic} onClick={() => set('icon', ic)}
              className={`w-11 h-11 rounded-xl border grid place-items-center ${f.icon === ic ? 'border-coral bg-coral text-white' : 'border-line bg-card text-ink hover:text-coral'}`}><Icon name={ic} /></button>
          ))}
        </div>
      </fieldset>
      <label className="block text-sm">{t('startersAr')}<textarea rows={3} className={input + ' mt-1 py-2'} dir="rtl" value={f.startersText.ar} onChange={(e) => set('startersText.ar', e.target.value)} /></label>
      <label className="block text-sm">{t('startersEn')}<textarea rows={3} className={input + ' mt-1 py-2'} dir="ltr" value={f.startersText.en} onChange={(e) => set('startersText.en', e.target.value)} /></label>
      {!d.id && <p className="text-xs text-muted">{t('autoKpis')}</p>}
      {msg && <p role="alert" className="text-sm text-coral-700 dark:text-coral-300">{msg}</p>}
      <div className="flex gap-2">
        <button className="min-h-11 px-5 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={!f.name.ar.trim() && !f.name.en.trim()}>{t('save')}</button>
        <button type="button" className="min-h-11 px-5 rounded-xl border border-line" onClick={onCancel}>{t('cancel')}</button>
      </div>
    </form>
  )
}
