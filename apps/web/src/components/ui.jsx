import { useEffect, useId, useRef, useState } from 'react'
import { Activity, ArrowUpRight, AudioLines, Check, CircleAlert, Clipboard, LoaderCircle, X } from 'lucide-react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'

export const languages = { en: 'English', te: 'తెలుగు', hi: 'हिन्दी' }

export function Brand() {
  return <a className="brand" href="/" aria-label="VisitEcho home"><span className="brand-mark"><Activity size={21} strokeWidth={2.5} /></span><span>Visit<span className="brand-accent">Echo</span></span></a>
}

export function Header({ config, section, children }) {
  return <header className="topbar"><div className="shell topbar-inner"><Brand /><div className="topbar-actions">
    {config?.simulated_speech && <span className="badge simulated"><span />Simulated speech</span>}
    {section && <span className="section-label">{section}</span>}
    {children}
  </div></div></header>
}

export function Button({ icon: Icon, variant = 'secondary', children, ...props }) {
  return <button type="button" className={'button ' + variant} {...props}>{Icon && <Icon size={18} aria-hidden="true" />}{children}</button>
}

export function Feedback({ children, error = false }) {
  if (!children) return null
  return <div className={'feedback ' + (error ? 'feedback-error' : '')} role={error ? 'alert' : 'status'}>
    {error ? <CircleAlert size={18} aria-hidden="true" /> : <Check size={18} aria-hidden="true" />}<span>{children}</span>
  </div>
}

export function Loading({ children = 'Loading…' }) {
  return <div className="loading" role="status"><LoaderCircle size={20} aria-hidden="true" />{children}</div>
}

export function LanguagePicker({ value, onChange, label = 'Language' }) {
  return <div className="languages" role="group" aria-label={label}>
    {Object.entries(languages).map(([id, name]) => <button type="button" key={id} lang={id} aria-pressed={value === id} onClick={() => onChange(id)}>{name}{value === id && <Check size={15} />}</button>)}
  </div>
}

export function CopyLink({ url, label = 'Private link', actionLabel = 'Copy link' }) {
  const field = useRef(null)
  const [feedback, setFeedback] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(url)
      setFeedback('Link copied.')
    } catch {
      field.current?.select()
      setFeedback('Copy the selected link manually.')
    }
  }
  return <div className="copy-link"><label>{label}<input ref={field} value={url} readOnly onFocus={event => event.target.select()} /></label>
    <div className="actions"><Button icon={Clipboard} onClick={copy}>{actionLabel}</Button><a className="button secondary" href={url} target="_blank" rel="noreferrer">Open link <ArrowUpRight size={16} /></a></div>
    <span className="help" role="status">{feedback}</span>
  </div>
}

/** Aceternity Spotlight with a unique filter ID for each instance. */
export function Spotlight() {
  const filter = useId()
  return <svg className="spotlight" aria-hidden="true" viewBox="0 0 3787 2842" fill="none">
    <ellipse cx="1924.71" cy="273.501" rx="1924.71" ry="273.501" transform="matrix(-0.822377 -0.568943 -0.568943 0.822377 3631.88 2291.09)" fill="#A5F3FC" fillOpacity=".5" filter={`url(#${filter})`} />
    <defs><filter id={filter} x="0" y="0" width="3787" height="2842" filterUnits="userSpaceOnUse"><feGaussianBlur stdDeviation="151" /></filter></defs>
  </svg>
}

/** Aceternity Animated Modal presentation with native dialog focus and Escape behavior. */
export function Dialog({ open, onClose, title, children }) {
  const ref = useRef(null)
  const titleId = useId()
  const reduced = useReducedMotion()
  useEffect(() => {
    const dialog = ref.current
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])
  return <dialog ref={ref} aria-labelledby={titleId} onCancel={event => { event.preventDefault(); onClose() }} onClick={event => { if (event.target === event.currentTarget) onClose() }}>
    <AnimatePresence>{open && <motion.div className="dialog-content" initial={reduced ? false : { opacity: 0, scale: .97, y: 8 }} animate={{ opacity: 1, scale: 1, y: 0 }} transition={{ duration: .18 }}>
      <div className="dialog-heading"><h2 id={titleId}>{title}</h2><button type="button" className="icon-button" aria-label="Close dialog" onClick={onClose}><X size={20} /></button></div>{children}
    </motion.div>}</AnimatePresence>
  </dialog>
}

export function Wave({ className = '' }) {
  const bars = [10, 16, 11, 27, 38, 22, 48, 63, 31, 85, 55, 112, 74, 136, 90, 160, 105, 130, 78, 101, 52, 68, 35, 50, 21, 33, 18, 23, 12, 15, 9]
  return <div className={`wave ${className}`} aria-hidden="true">{bars.map((height, i) => <i key={i} style={{ '--height': height, '--i': i }} />)}</div>
}

export function AudioBadge() {
  return <span className="badge audio-badge"><AudioLines size={15} /> Voice visit</span>
}
