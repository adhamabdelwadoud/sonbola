import { useI18n } from '../i18n'
import { Logo } from './Brand'
import Icon from './Icon'

export default function Welcome({ departments, deptId, onDept, onStarter }) {
  const { t, lang } = useI18n()
  const dept = departments.find((d) => d.id === deptId)
  return (
    <div className="max-w-3xl mx-auto px-4 py-8 md:py-14 text-center fade">
      <div className="flex justify-center"><Logo className="h-16 md:h-20" /></div>
      <h1 className="text-2xl md:text-3xl font-bold mt-5">{t('hello')}</h1>
      <p className="text-muted mt-1">{t('helloSub')}</p>
      {departments.length > 1 && <p className="text-sm font-semibold mt-8 mb-3">{t('pickDept')}</p>}
      <div className={`grid gap-3 ${departments.length > 1 ? 'grid-cols-2 md:grid-cols-3 mt-0' : 'mt-8'} `}>
        {departments.map((d) => (
          <button key={d.id} onClick={() => onDept(d.id)} aria-pressed={d.id === deptId}
            className={`rounded-2xl border p-4 text-start min-h-[96px] transition hover:border-coral ${d.id === deptId ? 'border-coral bg-surface ring-2 ring-coral/20' : 'border-line bg-card'}`}>
            <span className="inline-grid place-items-center w-10 h-10 rounded-xl bg-coral-100 dark:bg-coral/20 text-coral"><Icon name={d.icon} size={22} /></span>
            <div className="font-semibold mt-1">{d.name[lang]}</div>
            <div className="text-xs text-muted mt-0.5 line-clamp-2">{d.description[lang]}</div>
          </button>
        ))}
      </div>
      {dept && (
        <div className="mt-8">
          <p className="text-sm text-muted mb-3">{t('starters')} — {dept.name[lang]}</p>
          <div className="flex flex-wrap justify-center gap-2">
            {dept.starters[lang].map((q) => (
              <button key={q} onClick={() => onStarter(q)} className="min-h-11 rounded-full border border-coral/40 bg-card px-4 py-2 text-sm hover:bg-coral hover:text-white hover:border-coral transition">{q}</button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
