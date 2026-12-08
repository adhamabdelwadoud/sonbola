import { lazy, Suspense } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { fmtNum, useI18n } from '../i18n'
import Icon from './Icon'

const Plot = lazy(() =>
  Promise.all([import('plotly.js-cartesian-dist-min'), import('react-plotly.js/factory')]).then(([P, f]) => ({ default: (f.default || f)(P.default || P) })),
)

export function Markdown({ text }) {
  return (
    <div className="md" dir="auto">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
    </div>
  )
}

export function Kpis({ items }) {
  const { lang, t } = useI18n()
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 my-3">
      {items.map((k, i) => {
        const d = k.delta_pct
        const fav = d == null || !k.good ? null : (k.good === 'up') === (d >= 0)
        const tone = fav === null ? 'text-muted bg-charcoal-100 dark:bg-charcoal-700' : fav ? 'text-emerald-700 bg-emerald-50 dark:text-emerald-300 dark:bg-emerald-900/30' : 'text-coral-700 bg-coral-100 dark:text-coral-300 dark:bg-coral/20'
        return (
          <div key={i} className="rounded-2xl border border-line bg-card p-3.5 min-w-0">
            <div className="text-xs text-muted truncate" title={k.label}>{k.label}</div>
            <div className="text-2xl font-bold mt-1 tabular-nums" dir="ltr" style={{ textAlign: lang === 'ar' ? 'right' : 'left' }}>{fmtNum(k.value, lang)}{k.unit || ''}</div>
            {d != null ? (
              <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
                <div className={`inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-xs font-semibold ${tone}`} dir="ltr" title={t('vsPrev')}>
                  <Icon name={d >= 0 ? 'up' : 'down'} size={12} strokeWidth={2.6} /> {Math.abs(d).toFixed(1)}%
                </div>
                {k.delta_label ? <span className="text-[11px] text-muted truncate" title={k.delta_label}>{k.delta_label}</span> : null}
              </div>
            ) : (
              <div className="h-[22px]" />
            )}
          </div>
        )
      })}
    </div>
  )
}

export function Chart({ title, figure }) {
  const { dark } = useI18n()
  const ink = dark ? '#F4F2F0' : '#36383A'
  const grid = dark ? 'rgba(168,170,172,.2)' : 'rgba(142,145,147,.25)'
  const L = figure.layout || {}
  const layout = {
    ...L, autosize: true, height: 300, paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', title: undefined,
    font: { ...(L.font || {}), color: ink, family: 'IBM Plex Sans Arabic, Cairo, sans-serif' },
    xaxis: { ...(L.xaxis || {}), gridcolor: grid, zerolinecolor: grid },
    yaxis: { ...(L.yaxis || {}), gridcolor: grid, zerolinecolor: grid },
    margin: L.margin || { l: 48, r: 16, t: 16, b: 40 }, template: undefined,
  }
  return (
    <figure className="rounded-2xl border border-line bg-card p-3 my-3">
      {title && <figcaption className="text-sm font-semibold mb-1 px-1" dir="auto">{title}</figcaption>}
      <Suspense fallback={<div className="h-[300px] grid place-items-center text-muted text-sm">…</div>}>
        <Plot data={figure.data} layout={layout} config={{ displayModeBar: false, responsive: true }} useResizeHandler style={{ width: '100%', height: 300 }} />
      </Suspense>
    </figure>
  )
}

export function TableBlock({ columns, rows }) {
  const { lang } = useI18n()
  return (
    <div className="my-3 overflow-x-auto rounded-xl border border-line bg-card">
      <table className="text-sm w-full">
        <thead className="bg-surface"><tr>{columns.map((c) => <th key={c} className="px-3 py-2 text-start font-semibold whitespace-nowrap">{c}</th>)}</tr></thead>
        <tbody>
          {rows.slice(0, 50).map((r, i) => (
            <tr key={i} className="border-t border-line">
              {r.map((v, j) => <td key={j} className="px-3 py-1.5 whitespace-nowrap tabular-nums">{typeof v === 'number' ? fmtNum(v, lang, { maximumFractionDigits: 2 }) : String(v ?? '—')}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function CodeBlock({ title, code, output, error }) {
  const { t } = useI18n()
  return (
    <details className="my-2 rounded-xl border border-line bg-card text-sm group">
      <summary className="cursor-pointer select-none px-3 py-2.5 font-medium text-coral-600 dark:text-coral-400 flex items-center gap-2 min-h-11">
        <Icon name="calc" size={18} /> {t('how')} {title ? <span className="text-muted font-normal truncate">— {title}</span> : null}
      </summary>
      <div dir="ltr" className="px-3 pb-3 text-left">
        <pre className="bg-surface rounded-lg p-3 overflow-x-auto text-xs leading-relaxed"><code>{code}</code></pre>
        {output ? <pre className="mt-2 bg-charcoal-100 dark:bg-charcoal-800 rounded-lg p-3 overflow-x-auto text-xs max-h-60">{output}</pre> : null}
        {error ? <div className="mt-2 text-xs text-coral-700 dark:text-coral-300">{error}</div> : null}
      </div>
    </details>
  )
}

export function Profile({ files }) {
  const { t } = useI18n()
  return (
    <details className="my-2 rounded-xl border border-line bg-card text-sm">
      <summary className="cursor-pointer select-none px-3 py-2.5 font-medium min-h-11 flex items-center gap-2"><Icon name="layers" size={18} /> {t('profile')}</summary>
      <div className="px-3 pb-3 space-y-3">
        {files.map((f) => (
          <div key={f.name}>
            <div className="font-semibold" dir="ltr" style={{ textAlign: 'start' }}>{f.name}</div>
            <div className="text-muted text-xs mb-1">
              {f.rows.toLocaleString()} {t('rows')} · {f.cols} {t('cols')} · {f.missing_pct}% {t('missing')} · {f.duplicates} {t('dups')}
              {f.date_range ? ` · ${f.date_range[0]} → ${f.date_range[1]}` : ''}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {f.columns.map((c) => (
                <span key={c.name} className="rounded-lg bg-surface border border-line px-2 py-0.5 text-xs" title={`${c.dtype} · ${c.missing} ${t('missing')}`}>
                  {c.name} <span className="text-muted">· {c.kind}</span>
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </details>
  )
}

export function Sources({ items }) {
  const { t } = useI18n()
  return (
    <details className="my-2 rounded-xl border border-line bg-card text-sm">
      <summary className="cursor-pointer select-none px-3 py-2.5 font-medium min-h-11 flex items-center gap-2"><Icon name="paperclip" size={18} /> {t('sources')} ({items.length})</summary>
      <ul className="px-3 pb-3 space-y-2">
        {items.map((s, i) => (
          <li key={i}><span className="font-semibold">{s.file}</span> <span className="text-muted">p.{s.page}</span><div className="text-xs text-muted" dir="auto">{s.snippet}…</div></li>
        ))}
      </ul>
    </details>
  )
}

export function FileChips({ files }) {
  return (
    <div className="flex flex-wrap gap-2">
      {files.map((f) => <span key={f} className="inline-flex items-center gap-1.5 rounded-lg bg-card border border-line px-2.5 py-1 text-sm" dir="ltr"><Icon name="file" size={16} className="text-coral" /> {f}</span>)}
    </div>
  )
}

export function Block({ b }) {
  switch (b.type) {
    case 'markdown': return <Markdown text={b.text} />
    case 'kpis': return <Kpis items={b.items} />
    case 'chart': return <Chart title={b.title} figure={b.figure} />
    case 'table': return <TableBlock columns={b.columns} rows={b.rows} />
    case 'code': return <CodeBlock {...b} />
    case 'profile': return <Profile files={b.files} />
    case 'sources': return <Sources items={b.items} />
    case 'files': return <FileChips files={b.files} />
    case 'error': return <div role="alert" className="my-2 rounded-xl border border-coral/40 bg-coral-50 dark:bg-coral/10 p-3 text-sm" dir="auto"><Icon name="alert" size={18} className="inline-block me-1.5 -mt-0.5 text-coral" />{b.text}</div>
    default: return null
  }
}
