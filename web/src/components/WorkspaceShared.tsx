import { useState, type ReactNode } from 'react'
import { Slider } from './ui/slider'

type Tone = 'neutral' | 'pressure' | 'motion' | 'alert'

interface ReadoutProps {
  label: string
  value?: string
  unit?: string
  tone?: Tone
  detail?: string
}

export function Readout({ label, value = '—', unit, tone = 'neutral', detail }: ReadoutProps) {
  return (
    <div className="readout">
      <span className="readout-label">{label}</span>
      <span className={`readout-value ${tone === 'neutral' ? '' : `tone-${tone}`}`}>
        {value}
        {unit && <span className="readout-unit">{unit}</span>}
      </span>
      {detail && <span className="readout-detail">{detail}</span>}
    </div>
  )
}

interface PanelProps {
  label: string
  action?: ReactNode
  footer?: ReactNode
  children: ReactNode
}

export function Panel({ label, action, footer, children }: PanelProps) {
  return (
    <section className="panel">
      <header className="panel-head">
        <span className="panel-label">{label}</span>
        {action}
      </header>
      <div className="panel-body">{children}</div>
      {footer}
    </section>
  )
}

interface ParamProps {
  label: string
  value: number
  min: number
  max: number
  step: number
  unit: string
  digits?: number
  onChange: (value: number) => void
}

const bound = (value: number) =>
  Number.isInteger(value) ? String(value) : value.toFixed(value < 10 ? 1 : 0)

export function Param({
  label,
  value,
  min,
  max,
  step,
  unit,
  digits = 2,
  onChange,
}: ParamProps) {
  const [draft, setDraft] = useState<string | null>(null)

  return (
    <div className="param">
      <div className="param-head">
        <span className="param-label">{label}</span>
        <span className="param-field">
          <input
            className="param-input"
            type="text"
            inputMode="decimal"
            aria-label={`${label} (${unit})`}
            value={draft ?? value.toFixed(digits)}
            onChange={(event) => {
              setDraft(event.target.value)
              const parsed = Number.parseFloat(event.target.value)
              if (Number.isFinite(parsed)) onChange(Math.min(max, Math.max(min, parsed)))
            }}
            onBlur={() => setDraft(null)}
            onKeyDown={(event) => {
              if (event.key === 'Enter') event.currentTarget.blur()
            }}
          />
          <span className="param-unit">{unit}</span>
        </span>
      </div>
      <Slider label={label} value={value} min={min} max={max} step={step} onChange={onChange} />
      <div className="param-scale">
        <span>{bound(min)}</span>
        <span>{bound(max)}</span>
      </div>
    </div>
  )
}

export function LoadingState({ label }: { label: string }) {
  return (
    <div className="state" role="status">
      <span className="spinner" />
      <span>{label}</span>
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="state state-error" role="alert">
      <span>Calculation unavailable</span>
      <span className="state-detail">{message}</span>
      <button type="button" className="button" onClick={onRetry}>
        Retry
      </button>
    </div>
  )
}
