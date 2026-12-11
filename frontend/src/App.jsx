import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, hasToken, setToken, stream, upload } from './api'
import { I18n, STR } from './i18n'
import { Logo } from './components/Brand'
import Icon from './components/Icon'
import Composer from './components/Composer'
import Login from './components/Login'
import Message, { Typing } from './components/Message'
import { FilesList, NavContent, Sheet } from './components/Nav'
import Settings from './components/Settings'
import Setup from './components/Setup'
import ChatTitle from './components/ChatTitle'
import Welcome from './components/Welcome'

const store = {
  get: (k, d) => { try { return localStorage.getItem(k) ?? d } catch { return d } },
  set: (k, v) => { try { localStorage.setItem(k, v) } catch {} },
}

/** Same reduction the server uses to persist messages. */
function reduce(m, ev) {
  const blocks = m.blocks
  switch (ev.type) {
    case 'status': return { ...m, status: ev.text }
    case 'token': {
      const last = blocks[blocks.length - 1]
      return last && last.type === 'markdown'
        ? { ...m, blocks: [...blocks.slice(0, -1), { ...last, text: last.text + ev.text }] }
        : { ...m, blocks: [...blocks, { type: 'markdown', text: ev.text }] }
    }
    case 'block': return { ...m, blocks: [...blocks, ev.block] }
    case 'reset': return { ...m, blocks: [] }
    case 'pop': return { ...m, blocks: blocks.slice(0, -1) }
    case 'done': return { ...m, streaming: false, status: '' }
    default: return m
  }
}

export default function App() {
  const [lang, setLang] = useState(store.get('lang', 'ar'))
  const [dark, setDark] = useState(store.get('theme', matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') === 'dark')
  const [authed, setAuthed] = useState(hasToken())
  const [setup, setSetup] = useState(null) // first-run wizard info when the app has no user yet
  const [cfg, setCfg] = useState(null)
  const [deptId, setDeptId] = useState(null)
  const [convId, setConvId] = useState(null)
  const [convs, setConvs] = useState([])
  const [files, setFiles] = useState([])
  const [messages, setMessages] = useState([])
  const [busy, setBusy] = useState(false)
  const [uploadPct, setUploadPct] = useState(null)
  const [sheet, setSheet] = useState(false)
  const [settings, setSettings] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [toast, setToast] = useState('')
  const [showDown, setShowDown] = useState(false)
  const scroller = useRef(null)
  const stick = useRef(true)

  const t = useCallback((k) => STR[lang][k] ?? k, [lang])
  const ctx = useMemo(() => ({ lang, t, dark }), [lang, t, dark])

  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
    document.documentElement.classList.toggle('dark', dark)
    store.set('lang', lang); store.set('theme', dark ? 'dark' : 'light')
  }, [lang, dark])

  const loadCfg = useCallback(async () => {
    try {
      const c = await api.config()
      setCfg(c)
      setDeptId((d) => (c.departments.some((x) => x.id === d) ? d : c.departments[0]?.id || null))
    } catch { setAuthed(false) }
  }, [])
  useEffect(() => { if (authed) loadCfg() }, [authed, loadCfg])
  useEffect(() => {
    if (!authed) api.setupStatus().then((s) => setSetup(s.needs_setup ? s : null)).catch(() => {})
  }, [authed])

  const refreshSide = useCallback(async (d) => {
    if (!d) return
    const [f, c] = await Promise.all([api.files(d), api.convs(d)])
    setFiles(f); setConvs(c)
  }, [])
  useEffect(() => { if (deptId) refreshSide(deptId).catch(() => {}) }, [deptId, refreshSide])

  useEffect(() => { // autoscroll while the user is near the bottom
    const el = scroller.current
    if (el && stick.current) el.scrollTop = el.scrollHeight
  }, [messages])

  const flash = (m) => { setToast(m); setTimeout(() => setToast(''), 5000) }
  const departments = cfg?.departments || []
  const dept = departments.find((d) => d.id === deptId)

  const selectDept = (id) => { setDeptId(id); setConvId(null); setMessages([]); setSheet(false) }
  const newChat = () => { setConvId(null); setMessages([]); setSheet(false) }
  const openConv = async (id) => {
    setSheet(false)
    try { const m = await api.messages(id); setConvId(id); setMessages(m); stick.current = true } catch (e) { flash(e.message) }
  }
  const renameConv = async (id, title) => {
    try {
      const r = await api.renameConv(id, title)
      setConvs((cs) => cs.map((c) => (c.id === id ? { ...c, title: r.title } : c)))
    } catch (e) { flash(e.message); throw e }
  }
  const delConv = async (id) => { await api.deleteConv(id); if (id === convId) newChat(); refreshSide(deptId) }
  const delFile = async (f) => { await api.deleteFile(deptId, f.id); refreshSide(deptId) }
  const logout = () => { setToken(''); setAuthed(false); setCfg(null); setDeptId(null); setMessages([]); setConvId(null) }

  /** Runs an SSE stream into a fresh assistant message. */
  const run = async (path, body) => {
    setMessages((ms) => [...ms, { role: 'assistant', blocks: [], streaming: true, status: 'thinking', kind: path.endsWith('insights') ? 'report' : 'chat' }])
    const patch = (fn) => setMessages((ms) => [...ms.slice(0, -1), fn(ms[ms.length - 1])])
    try {
      for await (const ev of stream(path, body)) {
        if (ev.type === 'error') patch((m) => reduce(m, { type: 'block', block: { type: 'error', text: ev.text } }))
        else patch((m) => reduce(m, ev))
      }
    } catch (e) {
      patch((m) => reduce(m, { type: 'block', block: { type: 'error', text: e.message } }))
    } finally {
      patch((m) => ({ ...m, streaming: false, status: '' }))
    }
  }

  const ensureConv = async () => {
    if (convId) return convId
    const { id } = await api.createConv(deptId)
    setConvId(id)
    return id
  }

  const send = async (text) => {
    if (busy || !deptId) return
    setBusy(true); stick.current = true
    setMessages((ms) => [...ms, { role: 'user', blocks: [{ type: 'markdown', text }] }])
    try {
      const id = await ensureConv()
      await run(`/api/conversations/${id}/chat`, { message: text, lang })
      refreshSide(deptId)
    } catch (e) { flash(e.message) } finally { setBusy(false) }
  }

  const handleFiles = async (list) => {
    if (!list || !list.length || busy || !deptId) return
    setBusy(true); stick.current = true; setUploadPct(0)
    try {
      const res = await upload(deptId, list, setUploadPct)
      setUploadPct(null)
      if (res.errors?.length) flash(res.errors.map((e) => `${e.name}: ${e.error}`).join(' | '))
      setFiles(await api.files(deptId))
      const ids = res.files.map((f) => f.id)
      setMessages((ms) => [...ms, { role: 'user', kind: 'upload', blocks: [{ type: 'files', files: res.files.map((f) => f.name) }] }])
      const id = await ensureConv()
      await run(`/api/conversations/${id}/insights`, { file_ids: ids, lang })
      refreshSide(deptId)
    } catch (e) { flash(e.message) } finally { setUploadPct(null); setBusy(false) }
  }

  const onDrop = (e) => { e.preventDefault(); setDragging(false); handleFiles(e.dataTransfer.files) }

  if (!authed && setup) {
    return <I18n.Provider value={ctx}><Setup currencies={setup.currencies} onDone={() => { setSetup(null); setAuthed(true) }} onLang={() => setLang(lang === 'ar' ? 'en' : 'ar')} /></I18n.Provider>
  }
  if (!authed) {
    return <I18n.Provider value={ctx}><Login onDone={() => setAuthed(true)} onLang={() => setLang(lang === 'ar' ? 'en' : 'ar')} /></I18n.Provider>
  }
  if (!cfg) return <div className="h-dvh grid place-items-center"><Typing label="…" /></div>

  const nav = (showFiles) => (
    <NavContent departments={departments} deptId={deptId} onDept={selectDept} convs={convs} convId={convId} onConv={openConv} onDelConv={delConv}
      onNew={newChat} files={files} onDeleteFile={delFile} user={cfg.user} onSettings={() => { setSheet(false); setSettings(true) }} onLogout={logout} showFiles={showFiles} />
  )
  const iconBtn = 'w-11 h-11 rounded-xl hover:bg-surface grid place-items-center text-muted hover:text-coral'

  return (
    <I18n.Provider value={ctx}>
      <div className="h-dvh flex bg-bg text-ink">
        <aside className="no-print hidden lg:flex w-72 shrink-0 border-e border-line flex-col bg-bg">{nav(false)}</aside>

        <main className="flex-1 min-w-0 flex flex-col relative"
          onDragOver={(e) => { e.preventDefault(); setDragging(true) }} onDragLeave={(e) => { if (e.currentTarget === e.target) setDragging(false) }} onDrop={onDrop}>
          <header className="no-print h-14 shrink-0 border-b border-line flex items-center gap-1 px-2 bg-bg">
            <button className="lg:hidden flex items-center gap-2 min-h-11 rounded-xl px-2 hover:bg-surface" onClick={() => setSheet(true)} aria-label={t('menu')}>
              <Logo className="h-8" />
              <span className="flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-sm font-medium">{dept && <Icon name={dept.icon} size={16} className="text-coral" />} {dept?.name[lang]} <Icon name="chevron" size={14} /></span>
            </button>
            <div className="hidden lg:flex items-center gap-2 px-2 font-semibold">{dept && <Icon name={dept.icon} className="text-coral" />}{dept?.name[lang]}</div>
            <div className="flex-1" />
            <button className={iconBtn} onClick={newChat} title={t('newChat')} aria-label={t('newChat')}><Icon name="edit" /></button>
            <button className={iconBtn + ' text-sm font-semibold'} onClick={() => setLang(lang === 'ar' ? 'en' : 'ar')} aria-label="language">{lang === 'ar' ? 'EN' : 'ع'}</button>
            <button className={iconBtn} onClick={() => setDark(!dark)} aria-label={t('theme')}><Icon name={dark ? 'sun' : 'moon'} /></button>
            <button className={iconBtn + ' lg:hidden'} onClick={() => setSettings(true)} aria-label={t('settings')}><Icon name="sliders" /></button>
          </header>

          {!cfg.llm.ok && (
            <div role="alert" className="no-print shrink-0 bg-coral-50 dark:bg-coral/10 border-b border-coral/30 px-4 py-2 text-sm flex items-start gap-2">
              <Icon name="alert" size={18} className="text-coral mt-0.5" />
              <span className="flex-1">{t('llm_' + cfg.llm.reason)} {cfg.user.role !== 'admin' && t('askAdmin')}</span>
              {cfg.user.role === 'admin' && <button className="shrink-0 min-h-9 px-3 rounded-lg bg-coral text-white font-semibold" onClick={() => setSettings('ai')}>{t('addKey')}</button>}
            </div>
          )}
          {convId && <ChatTitle title={convs.find((c) => c.id === convId)?.title || ''} onRename={(title) => renameConv(convId, title)} />}
          <div ref={scroller} className="flex-1 overflow-y-auto" onScroll={(e) => { const el = e.currentTarget; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 120; setShowDown(!stick.current) }}>
            {departments.length === 0 ? (
              <p className="max-w-md mx-auto mt-16 p-4 text-center text-muted">{t('noDepartments')}</p>
            ) : messages.length === 0 ? (
              <Welcome departments={departments} deptId={deptId} onDept={setDeptId} onStarter={send} />
            ) : (
              <div className="max-w-3xl mx-auto px-3 py-5 space-y-5">{messages.map((m, i) => <Message key={m.id || i} m={m} />)}</div>
            )}
          </div>

          {showDown && messages.length > 0 && (
            <button onClick={() => { stick.current = true; setShowDown(false); scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' }) }}
              aria-label={t('scrollDown')} title={t('scrollDown')}
              className="no-print absolute bottom-28 inset-x-0 mx-auto w-11 h-11 rounded-full bg-card border border-line shadow-md grid place-items-center text-coral hover:bg-coral hover:text-white z-20 fade">
              <Icon name="down" size={20} />
            </button>
          )}
          {toast && <div role="alert" className="absolute bottom-24 inset-x-3 mx-auto max-w-md rounded-xl bg-charcoal text-white text-sm px-4 py-3 shadow-lg z-30" onClick={() => setToast('')}>{toast}</div>}
          {dragging && (
            <div className="absolute inset-0 z-30 grid place-items-center bg-coral/10 border-2 border-dashed border-coral m-2 rounded-2xl pointer-events-none">
              <div className="rounded-2xl bg-bg px-6 py-4 font-semibold text-coral-700 dark:text-coral-300 flex items-center gap-2"><Icon name="upload" /> {t('dropHere')}</div>
            </div>
          )}
          <Composer onSend={send} onFiles={handleFiles} busy={busy} uploadPct={uploadPct} accept={cfg.limits.extensions.join(',')} />
        </main>

        <aside className="no-print hidden xl:block w-72 shrink-0 border-s border-line overflow-y-auto p-4"><FilesList files={files} onDelete={delFile} /></aside>
      </div>

      <Sheet open={sheet} onClose={() => setSheet(false)}>{nav(true)}</Sheet>
      {settings && <Settings tab={typeof settings === 'string' ? settings : 'general'} cfg={cfg} user={cfg.user} lang={lang} dark={dark} departments={departments} onLang={setLang} onDark={setDark} onClose={() => setSettings(false)} onCfg={setCfg} reload={loadCfg} />}
    </I18n.Provider>
  )
}
