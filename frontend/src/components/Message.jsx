import { useRef, useState } from 'react'
import { useI18n } from '../i18n'
import { exportPdf, textOf } from '../util'
import { Avatar } from './Brand'
import Icon from './Icon'
import { Block } from './Blocks'

export function Typing({ label }) {
  return (
    <div className="flex items-center gap-2 text-muted text-sm py-1" role="status">
      <span className="flex gap-1">{[0, 1, 2].map((i) => <span key={i} className="dot w-2 h-2 rounded-full bg-coral" />)}</span>
      {label}
    </div>
  )
}

export default function Message({ m }) {
  const { t, lang } = useI18n()
  const ref = useRef(null)
  const [copied, setCopied] = useState(false)
  const mine = m.role === 'user'

  const copy = async () => {
    try { await navigator.clipboard.writeText(textOf(m.blocks)) } catch {}
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  const statusLabel = !m.status ? '' : m.status === 'analyzing' ? t('analyzing') : m.status.startsWith('tool:') ? t('tool') : t('thinking')

  if (mine) {
    return (
      <div className="flex justify-start fade">
        <div className="max-w-[88%] md:max-w-[75%] rounded-2xl bg-surface border border-line px-4 py-2.5">
          {m.blocks.map((b, i) => <Block key={i} b={b} />)}
        </div>
      </div>
    )
  }
  return (
    <div className="flex gap-2.5 fade">
      <Avatar size={36} />
      <div className="min-w-0 flex-1 max-w-3xl">
        <div ref={ref} className="min-w-0">
          {m.blocks.map((b, i) => <Block key={i} b={b} />)}
          {m.streaming && <Typing label={statusLabel} />}
        </div>
        {!m.streaming && m.blocks.length > 0 && (
          <div className="no-print flex gap-1 mt-1 text-xs text-muted">
            <button onClick={copy} className="min-h-9 px-2.5 rounded-lg hover:bg-surface inline-flex items-center gap-1.5"><Icon name={copied ? 'check' : 'copy'} size={15} />{copied ? t('copied') : t('copy')}</button>
            {m.kind === 'report' && (
              <button onClick={() => exportPdf(ref.current, `${t('appName')} — ${t('company')}`)} className="min-h-9 px-2.5 rounded-lg hover:bg-surface inline-flex items-center gap-1.5"><Icon name="download" size={15} />{t('exportPdf')}</button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
