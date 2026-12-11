import { useEffect, useState } from 'react'
import { api } from '../api'
import { useI18n } from '../i18n'
import Icon from './Icon'

const input = 'w-full min-h-11 rounded-xl border border-line bg-card px-3 outline-none focus:border-coral'
const small = 'w-10 h-10 rounded-xl grid place-items-center text-muted hover:bg-surface hover:text-coral'

/** Admin: list users, add, set a new password, delete. */
export default function AdminUsers({ me, departments }) {
  const { t, lang } = useI18n()
  const [users, setUsers] = useState([])
  const [nu, setNu] = useState({ username: '', password: '', role: 'manager', department: departments[0]?.id })
  const [open, setOpen] = useState(null) // {id, mode: 'pw'|'del'}
  const [pw, setPw] = useState('')
  const [msg, setMsg] = useState('')

  const load = async () => setUsers(await api.users())
  useEffect(() => { load().catch((e) => setMsg(e.message)) }, [])
  const deptName = (id) => departments.find((d) => d.id === id)?.name[lang] || t('noDept')
  const act = async (fn, ok) => {
    setMsg('')
    try { await fn(); setOpen(null); setPw(''); await load(); if (ok) setMsg(ok) } catch (e) { setMsg(e.message) }
  }
  const add = (e) => { e.preventDefault(); act(async () => { await api.createUser({ ...nu, department: nu.role === 'manager' ? nu.department : null }); setNu({ ...nu, username: '', password: '' }) }, t('userAdded')) }

  return (
    <div className="space-y-4">
      <ul className="space-y-2">
        {users.map((u) => (
          <li key={u.id} className="rounded-xl border border-line bg-card p-2">
            <div className="flex items-center gap-2">
              <Icon name={u.role === 'admin' ? 'lock' : 'users'} className="text-coral ms-1" />
              <div className="flex-1 min-w-0">
                <div className="font-semibold truncate" dir="ltr" style={{ textAlign: 'start' }}>{u.username}{u.id === me.id && <span className="text-xs text-muted font-normal"> ({t('you')})</span>}</div>
                <div className="text-xs text-muted">{u.role === 'admin' ? t('admin') : `${t('manager')} · ${deptName(u.department)}`}</div>
              </div>
              <button className={small} onClick={() => { setPw(''); setOpen(open?.id === u.id && open.mode === 'pw' ? null : { id: u.id, mode: 'pw' }) }} aria-label={t('resetPw')} title={t('resetPw')}><Icon name="key" size={18} /></button>
              {u.id !== me.id && <button className={small} onClick={() => setOpen(open?.id === u.id && open.mode === 'del' ? null : { id: u.id, mode: 'del' })} aria-label={t('delete')} title={t('delete')}><Icon name="trash" size={18} /></button>}
            </div>
            {open?.id === u.id && open.mode === 'pw' && (
              <form className="mt-2 flex gap-2" onSubmit={(e) => { e.preventDefault(); act(() => api.resetUserPw(u.id, pw), t('pwChanged')) }}>
                <input className={input} dir="ltr" type="password" autoComplete="new-password" placeholder={t('newPw')} value={pw} onChange={(e) => setPw(e.target.value)} autoFocus />
                <button className="min-h-11 px-4 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={pw.length < 8}>{t('save')}</button>
              </form>
            )}
            {open?.id === u.id && open.mode === 'del' && (
              <div role="alertdialog" className="mt-2 rounded-xl border border-coral/40 bg-coral-50 dark:bg-coral/10 p-3 text-sm flex flex-wrap items-center gap-2">
                <span className="flex-1">{t('userDeleteQ')}</span>
                <button className="min-h-10 px-4 rounded-xl bg-coral text-white font-semibold" onClick={() => act(() => api.deleteUser(u.id))}>{t('confirmDelete')}</button>
                <button className="min-h-10 px-4 rounded-xl border border-line bg-card" onClick={() => setOpen(null)}>{t('cancel')}</button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {msg && <p className="text-sm" role="status">{msg}</p>}
      <form onSubmit={add} className="space-y-2 border-t border-line pt-4">
        <h3 className="text-sm font-semibold">{t('addUser')}</h3>
        <input className={input} dir="ltr" placeholder={t('username')} value={nu.username} onChange={(e) => setNu({ ...nu, username: e.target.value })} />
        <input className={input} dir="ltr" type="password" autoComplete="new-password" placeholder={t('password')} value={nu.password} onChange={(e) => setNu({ ...nu, password: e.target.value })} />
        <select className={input} value={nu.role} onChange={(e) => setNu({ ...nu, role: e.target.value })} aria-label={t('role')}><option value="manager">{t('manager')}</option><option value="admin">{t('admin')}</option></select>
        {nu.role === 'manager' && <select className={input} value={nu.department} onChange={(e) => setNu({ ...nu, department: e.target.value })} aria-label={t('chooseDept')}>{departments.map((d) => <option key={d.id} value={d.id}>{d.name[lang]}</option>)}</select>}
        <button className="min-h-11 px-5 rounded-xl bg-coral text-white font-semibold disabled:opacity-50" disabled={nu.username.length < 3 || nu.password.length < 6}>{t('create')}</button>
      </form>
    </div>
  )
}
