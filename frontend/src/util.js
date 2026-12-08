/** Export one message (the insights report) to PDF via the browser print dialog ("Save as PDF").
 *  We print a light-themed clone inside #print-root so the dark theme / scroll containers never clip it. */
export function exportPdf(node, title) {
  const root = document.getElementById('print-root')
  const wrap = document.createElement('div')
  wrap.className = 'print-light'
  wrap.dir = document.documentElement.dir
  const head = document.createElement('div')
  head.style.cssText = 'display:flex;align-items:center;justify-content:space-between;border-bottom:3px solid #F0583C;padding-bottom:8px;margin-bottom:14px'
  head.innerHTML = `<img src="/assets/alwafra-logo.png" style="height:44px" onerror="this.style.display='none'"/><div style="font-weight:700">${title}<div style="font-weight:400;font-size:12px;color:#6B6E70">${new Date().toLocaleDateString()}</div></div>`
  const clone = node.cloneNode(true)
  clone.querySelectorAll('.no-print').forEach((n) => n.remove())
  clone.querySelectorAll('details').forEach((d) => d.setAttribute('open', ''))
  wrap.append(head, clone)
  root.replaceChildren(wrap)
  const done = () => { root.replaceChildren(); window.removeEventListener('afterprint', done) }
  window.addEventListener('afterprint', done)
  setTimeout(() => window.print(), 150)
}

export const textOf = (blocks) => blocks.filter((b) => b.type === 'markdown').map((b) => b.text).join('\n\n')
