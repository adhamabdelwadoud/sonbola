import { useState } from 'react'

/** Logo from assets/alwafra-logo.png (served at /assets). Falls back to a text wordmark if the file is missing. */
export function Logo({ className = 'h-9' }) {
  const [broken, setBroken] = useState(false)
  if (broken) {
    return (
      <span className={`inline-flex items-center gap-2 font-bold text-ink ${className}`}>
        <WheatEar className="w-7 h-7 text-coral" /> <span>الوفرة</span>
      </span>
    )
  }
  return <img src="/assets/alwafra-logo.png" alt="الوفرة للمخبوزات – Alwafra Bakery" className={`w-auto object-contain ${className}`} onError={() => setBroken(true)} />
}

export function WheatEar({ className = '' }) {
  return (
    <svg viewBox="0 0 32 32" className={className} fill="currentColor" aria-hidden="true">
      <path d="M16 31V11" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" fill="none" />
      <ellipse cx="16" cy="5.2" rx="2.3" ry="3.6" />
      {[0, 1, 2].map((i) => (
        <g key={i}>
          <ellipse cx="11.2" cy={12 + i * 5.2} rx="2.1" ry="3.5" transform={`rotate(-38 11.2 ${12 + i * 5.2})`} />
          <ellipse cx="20.8" cy={12 + i * 5.2} rx="2.1" ry="3.5" transform={`rotate(38 20.8 ${12 + i * 5.2})`} />
        </g>
      ))}
    </svg>
  )
}

export function Avatar({ size = 36 }) {
  return (
    <span className="shrink-0 grid place-items-center rounded-full bg-coral-100 dark:bg-coral/20 text-coral" style={{ width: size, height: size }} aria-hidden="true">
      <WheatEar className="w-[62%] h-[62%]" />
    </span>
  )
}
