import type { EChartsOption } from 'echarts'
import { Box, Droplets, Gauge, Waves } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useDebouncedRequest } from '../../hooks/useDebouncedRequest'
import type { BoundaryCondition, TankModesRequest, TankModesResponse } from '../../types'
import { Chart } from '../Chart'
import { TankScene } from '../TankScene'
import { ChartPanel, ErrorState, LoadingState, MetricCard, RiskBadge } from '../WorkspaceShared'
import { Badge } from '../ui/badge'
import { Button } from '../ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card'
import { Slider } from '../ui/slider'

interface NumericControlProps {
  label: string
  value: number
  min: number
  max: number
  step: number
  unit: string
  digits?: number
  onChange: (value: number) => void
}

function NumericControl({
  label,
  value,
  min,
  max,
  step,
  unit,
  digits = 2,
  onChange,
}: NumericControlProps) {
  return (
    <div className="control-group">
      <div className="control-heading">
        <label>{label}</label>
        <span className="control-value">
          {value.toFixed(digits)} <span>{unit}</span>
        </span>
      </div>
      <Slider label={label} value={value} min={min} max={max} step={step} onChange={onChange} />
      <div className="range-labels">
        <span>{min}</span>
        <span>{max}</span>
      </div>
    </div>
  )
}

export function TankCalibrator() {
  const [dimensions, setDimensions] = useState({
    length_m: 1.2,
    width_m: 0.8,
    height_m: 0.9,
    water_depth_m: 0.72,
    target_frequency_hz: 1200,
    boundary_condition: 'pressure_release_surface' as BoundaryCondition,
  })
  const [field, setField] = useState<'pressure' | 'motion'>('pressure')
  const payload: TankModesRequest = {
    ...dimensions,
    water_depth_m: Math.min(dimensions.water_depth_m, dimensions.height_m),
    temperature_c: 18,
    salinity_psu: 35,
    density_kg_m3: 1025,
    reverberation_time_s: 0.5,
    max_mode_order: 4,
    grid_resolution: 32,
  }
  const { data, error, loading, retry } = useDebouncedRequest<TankModesResponse>(
    '/v1/tank/modes',
    payload,
  )

  const spectrumOption = useMemo<EChartsOption>(() => ({
    animationDuration: 240,
    grid: { top: 28, left: 18, right: 24, bottom: 38, containLabel: true },
    tooltip: {
      trigger: 'item',
      formatter: (item) => {
        const values = Array.isArray(item) ? item[0]?.value : item.value
        const frequency = Array.isArray(values) ? values[0] : values
        return `Mode resonance<br/><b>${Number(frequency).toFixed(1)} Hz</b>`
      },
    },
    xAxis: {
      type: 'value',
      name: 'FREQUENCY · Hz',
      nameLocation: 'middle',
      nameGap: 28,
      axisLabel: { color: '#72839a', fontFamily: 'ui-monospace, monospace' },
      nameTextStyle: { color: '#72839a', fontSize: 9, fontFamily: 'ui-monospace, monospace' },
      splitLine: { lineStyle: { color: '#152435' } },
      min: 0,
    },
    yAxis: { type: 'value', min: 0, max: 1.25, show: false },
    series: [
      {
        type: 'scatter',
        symbolSize: 8,
        data: (data?.modes ?? []).map((mode) => [mode.frequency_hz, 0.5 + (mode.nz % 3) * 0.14]),
        itemStyle: { color: '#22d3ee', opacity: 0.75 },
        markLine: {
          symbol: 'none',
          data: [
            {
              xAxis: data?.schroeder_cutoff_hz ?? 0,
              lineStyle: { color: '#f59e0b', type: 'dashed', width: 1 },
              label: { formatter: 'Schroeder', color: '#fbbf24', position: 'insideEndTop' },
            },
            {
              xAxis: dimensions.target_frequency_hz,
              lineStyle: { color: '#f43f5e', width: 1.5 },
              label: { formatter: 'Experiment', color: '#fb7185', position: 'insideEndTop' },
            },
          ],
        },
      },
    ],
  }), [data, dimensions.target_frequency_hz])

  const update = (key: keyof typeof dimensions, value: number | BoundaryCondition) => {
    setDimensions((current) => ({ ...current, [key]: value }))
  }

  return (
    <div className="workspace-grid">
      <aside className="control-dock">
        <Card>
          <CardHeader>
            <div className="panel-heading-icon"><Box size={16} /></div>
            <div>
              <div className="eyebrow">GEOMETRY · M</div>
              <CardTitle>Tank dimensions</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="control-stack">
            <NumericControl label="Length" value={dimensions.length_m} min={0.4} max={2.5} step={0.05} unit="m" onChange={(v) => update('length_m', v)} />
            <NumericControl label="Width" value={dimensions.width_m} min={0.4} max={2.0} step={0.05} unit="m" onChange={(v) => update('width_m', v)} />
            <NumericControl
              label="Wall height"
              value={dimensions.height_m}
              min={0.4}
              max={2.0}
              step={0.05}
              unit="m"
              onChange={(v) => {
                update('height_m', v)
                if (dimensions.water_depth_m > v) update('water_depth_m', v)
              }}
            />
            <NumericControl
              label="Water depth"
              value={Math.min(dimensions.water_depth_m, dimensions.height_m)}
              min={0.2}
              max={dimensions.height_m}
              step={0.02}
              unit="m"
              onChange={(v) => update('water_depth_m', v)}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="panel-heading-icon amber-icon"><Gauge size={16} /></div>
            <div>
              <div className="eyebrow">EXPERIMENT</div>
              <CardTitle>Calibration setup</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="control-stack">
            <NumericControl
              label="Target frequency"
              value={dimensions.target_frequency_hz}
              min={100}
              max={8000}
              step={50}
              unit="Hz"
              digits={0}
              onChange={(v) => update('target_frequency_hz', v)}
            />
            <label className="select-label" htmlFor="boundary-condition">Surface boundary</label>
            <select
              id="boundary-condition"
              className="select-control"
              value={dimensions.boundary_condition}
              onChange={(event) =>
                update('boundary_condition', event.target.value as BoundaryCondition)
              }
            >
              <option value="pressure_release_surface">Pressure-release · open surface</option>
              <option value="rigid_all_walls">Rigid · sealed enclosure</option>
            </select>
            <div className="model-note">
              <Droplets size={14} />
              <span>Seawater · 18 °C · 35 PSU</span>
            </div>
          </CardContent>
        </Card>

        <div className="dock-footnote">
          <Waves size={14} />
          <span>Helmholtz cavity modes · Kinsler et al.</span>
        </div>
      </aside>

      <div className="workspace-main">
        <div className="metric-row">
          <MetricCard
            label="SOUND SPEED"
            value={data ? data.sound_speed_m_s.toFixed(1) : '—'}
            unit="m/s"
            tone="cyan"
            detail="Mackenzie · 1981"
          />
          <MetricCard
            label="SCHROEDER CUTOFF"
            value={data ? data.schroeder_cutoff_hz.toFixed(0) : '—'}
            unit="Hz"
            tone="amber"
            detail="Modal-overlap estimate"
          />
          <Card className="metric-card risk-metric">
            <div className="metric-label">EXPERIMENT RISK</div>
            <div className="risk-value">
              {data ? <RiskBadge risk={data.risk_score} /> : <span className="muted">Pending</span>}
            </div>
            <div className="metric-detail">Analytical mode proximity</div>
          </Card>
        </div>

        <div className="tank-visual-grid">
          <Card className="scene-panel">
            <CardHeader>
              <div>
                <div className="eyebrow">3D MODE FIELD · MID-DEPTH SLICE</div>
                <CardTitle>Standing-wave geometry</CardTitle>
              </div>
              <div className="segmented-control" aria-label="Displayed field">
                <Button
                  variant={field === 'pressure' ? 'default' : 'ghost'}
                  onClick={() => setField('pressure')}
                >
                  Pressure
                </Button>
                <Button
                  variant={field === 'motion' ? 'default' : 'ghost'}
                  onClick={() => setField('motion')}
                >
                  Particle motion
                </Button>
              </div>
            </CardHeader>
            <CardContent className="scene-content">
              {loading && <LoadingState label="Solving cavity modes" />}
              {error && <ErrorState message={error} onRetry={retry} />}
              {!loading && !error && data && (
                <>
                  <TankScene
                    slice={data.standing_wave_slice}
                    field={field}
                    length={dimensions.length_m}
                    width={dimensions.width_m}
                    depth={payload.water_depth_m}
                  />
                  <div className="scene-legend">
                    <span><i className={field === 'pressure' ? 'legend-cyan' : 'legend-amber'} /> {field === 'pressure' ? 'Normalized pressure' : 'Normalized |particle velocity|'}</span>
                    <span>Mode ({data.nearest_mode.nx}, {data.nearest_mode.ny}, {data.nearest_mode.nz})</span>
                    <span className="mono">DRAG TO ORBIT · SCROLL TO ZOOM</span>
                  </div>
                </>
              )}
            </CardContent>
          </Card>

          <ChartPanel
            title="Resonance spectrum"
            eyebrow="ANALYTICAL EIGENFREQUENCIES"
            action={data ? <Badge tone="cyan">{data.modes.length} MODES</Badge> : undefined}
            className="spectrum-panel"
          >
            {loading && <LoadingState label="Calculating resonance spectrum" />}
            {error && <ErrorState message={error} onRetry={retry} />}
            {!loading && !error && data && (
              <>
                <Chart option={spectrumOption} style={{ height: 245, width: '100%' }} />
                <div className="spectrum-foot">
                  <span><i className="legend-cyan" /> Eigenmode</span>
                  <span><i className="legend-amber" /> Modal overlap</span>
                  <span><i className="legend-coral" /> Experiment</span>
                </div>
              </>
            )}
          </ChartPanel>
        </div>

        <div className="bottom-note">
          <span className="note-mark">i</span>
          <p>
            Ideal rectangular-cavity model. Wall compliance, damping, transducer position, and
            measured T60 affect real tank response; verify critical experiments with calibration
            measurements.
          </p>
          {data && (
            <span className="nearest-mode mono">
              NEAREST MODE · ({data.nearest_mode.nx},{data.nearest_mode.ny},{data.nearest_mode.nz}) · {data.nearest_mode.frequency_hz.toFixed(0)} Hz
            </span>
          )}
        </div>
      </div>
    </div>
  )
}
