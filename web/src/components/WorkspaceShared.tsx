import { AlertTriangle, LoaderCircle, RotateCw } from 'lucide-react'
import type { ReactNode } from 'react'
import { Badge } from './ui/badge'
import { Button } from './ui/button'
import { Card, CardContent, CardHeader, CardTitle } from './ui/card'

interface MetricCardProps {
  label: string
  value: string
  unit?: string
  tone?: 'cyan' | 'amber' | 'danger' | 'neutral'
  detail?: string
}

export function MetricCard({ label, value, unit, tone = 'neutral', detail }: MetricCardProps) {
  return (
    <Card className="metric-card">
      <div className="metric-label">{label}</div>
      <div className={`metric-value metric-${tone}`}>
        {value}
        {unit && <span className="metric-unit">{unit}</span>}
      </div>
      {detail && <div className="metric-detail">{detail}</div>}
    </Card>
  )
}

interface LoadingStateProps {
  label: string
}

export function LoadingState({ label }: LoadingStateProps) {
  return (
    <div className="loading-state" role="status">
      <LoaderCircle size={18} className="spin" />
      <span>{label}</span>
    </div>
  )
}

interface ErrorStateProps {
  message: string
  onRetry: () => void
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div className="error-state" role="alert">
      <AlertTriangle size={18} />
      <div>
        <strong>Calculation unavailable</strong>
        <p>{message}. Confirm the API is running at 127.0.0.1:8000.</p>
        <Button variant="outline" onClick={onRetry}>
          <RotateCw size={14} /> Retry
        </Button>
      </div>
    </div>
  )
}

interface ChartPanelProps {
  title: string
  eyebrow?: string
  action?: ReactNode
  children: ReactNode
  className?: string
}

export function ChartPanel({
  title,
  eyebrow,
  action,
  children,
  className,
}: ChartPanelProps) {
  return (
    <Card className={className}>
      <CardHeader>
        <div>
          {eyebrow && <div className="eyebrow">{eyebrow}</div>}
          <CardTitle>{title}</CardTitle>
        </div>
        {action}
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  )
}

export function RiskBadge({ risk }: { risk: 'SAFE' | 'CAUTION' | 'SEVERE_ARTIFACT' }) {
  const tone = risk === 'SAFE' ? 'success' : risk === 'CAUTION' ? 'amber' : 'danger'
  const label = risk === 'SEVERE_ARTIFACT' ? 'SEVERE ARTIFACT' : risk
  return <Badge tone={tone}>{label}</Badge>
}
