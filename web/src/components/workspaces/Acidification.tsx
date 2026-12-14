import type { EChartsOption } from 'echarts'
import { FlaskConical, Waves } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useDebouncedRequest } from '../../hooks/useDebouncedRequest'
import type { AbsorptionRequest, AbsorptionResponse } from '../../types'
import { Chart } from '../Chart'
import { ChartPanel, ErrorState, LoadingState, MetricCard } from '../WorkspaceShared'
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card'
import { Slider } from '../ui/slider'

function SliderControl({
  label,
  value,
  min,
  max,
  step,
  unit,
  digits = 1,
  onChange,
}: {
  label: string
  value: number
  min: number
  max: number
  step: number
  unit: string
  digits?: number
  onChange: (value: number) => void
}) {
  return (
    <div className="control-group">
      <div className="control-heading">
        <label>{label}</label>
        <span className="control-value">{value.toFixed(digits)} <span>{unit}</span></span>
      </div>
      <Slider label={label} value={value} min={min} max={max} step={step} onChange={onChange} />
      <div className="range-labels"><span>{min}</span><span>{max}</span></div>
    </div>
  )
}

export function Acidification() {
  const [targetPh, setTargetPh] = useState(7.7)
  const [temperature, setTemperature] = useState(15)
  const [salinity, setSalinity] = useState(35)
  const [depth, setDepth] = useState(1000)
  const payload: AbsorptionRequest = {
    temperature_c: temperature,
    salinity_psu: salinity,
    depth_m: depth,
    baseline_ph: 8.2,
    target_ph: targetPh,
    frequency_min_hz: 200,
    frequency_max_hz: 20_000,
    point_count: 72,
  }
  const { data, error, loading, retry } = useDebouncedRequest<AbsorptionResponse>(
    '/v1/seawater/absorption',
    payload,
  )

  const option = useMemo<EChartsOption>(() => ({
    animationDuration: 250,
    color: ['#22d3ee', '#f59e0b'],
    grid: { top: 38, left: 66, right: 28, bottom: 56 },
    legend: {
      top: 4,
      textStyle: { color: '#9eacc0', fontFamily: 'ui-monospace, monospace', fontSize: 10 },
    },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'log',
      name: 'FREQUENCY · Hz',
      nameLocation: 'middle',
      nameGap: 34,
      axisLabel: { color: '#72839a', fontFamily: 'ui-monospace, monospace' },
      nameTextStyle: { color: '#72839a', fontSize: 9, fontFamily: 'ui-monospace, monospace' },
      splitLine: { lineStyle: { color: '#152435' } },
    },
    yAxis: {
      type: 'value',
      name: 'ABSORPTION · dB/km',
      nameTextStyle: { color: '#72839a', fontSize: 9 },
      axisLabel: { color: '#72839a' },
      splitLine: { lineStyle: { color: '#152435' } },
    },
    series: [
      {
        name: 'Baseline · pH 8.2',
        type: 'line',
        showSymbol: false,
        lineStyle: { width: 2, color: '#22d3ee' },
        data: (data?.frequency_hz ?? []).map((frequency, index) => [
          frequency,
          data?.baseline_absorption_db_per_km[index] ?? 0,
        ]),
      },
      {
        name: `Future · pH ${targetPh.toFixed(1)}`,
        type: 'line',
        showSymbol: false,
        lineStyle: { width: 2, color: '#f59e0b' },
        areaStyle: { color: 'rgba(245, 158, 11, 0.06)' },
        data: (data?.frequency_hz ?? []).map((frequency, index) => [
          frequency,
          data?.target_absorption_db_per_km[index] ?? 0,
        ]),
      },
    ],
  }), [data, targetPh])

  return (
    <div className="workspace-grid">
      <aside className="control-dock">
        <Card>
          <CardHeader>
            <div className="panel-heading-icon amber-icon"><FlaskConical size={16} /></div>
            <div>
              <div className="eyebrow">OCEAN STATE</div>
              <CardTitle>Scenario conditions</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="control-stack">
            <SliderControl label="Future pH" value={targetPh} min={7.6} max={8.2} step={0.05} unit="pH" digits={2} onChange={setTargetPh} />
            <div className="baseline-row"><span>Baseline reference</span><strong>pH 8.20</strong></div>
            <SliderControl label="Temperature" value={temperature} min={-2} max={22} step={0.5} unit="°C" onChange={setTemperature} />
            <SliderControl label="Salinity" value={salinity} min={30} max={35} step={0.1} unit="PSU" onChange={setSalinity} />
            <SliderControl label="Depth" value={depth} min={0} max={3500} step={50} unit="m" digits={0} onChange={setDepth} />
          </CardContent>
        </Card>
        <Card className="physics-card">
          <CardHeader>
            <div className="panel-heading-icon"><Waves size={16} /></div>
            <div>
              <div className="eyebrow">MODEL NOTE</div>
              <CardTitle>Boric-acid relaxation</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <p className="physics-caption">
              Francois–Garrison (1982) represents boric-acid, magnesium-sulfate, and pure-water
              losses. pH acts on the boric-acid relaxation term; strongest at low frequencies.
            </p>
            <div className="equation compact-equation">α = α<sub>B</sub> + α<sub>MgSO₄</sub> + α<sub>H₂O</sub></div>
          </CardContent>
        </Card>
      </aside>

      <div className="workspace-main">
        <div className="metric-row">
          <MetricCard
            label="LOW-FREQUENCY RANGE GAIN"
            value={data ? `${data.low_frequency_range_increase_percent >= 0 ? '+' : ''}${data.low_frequency_range_increase_percent.toFixed(1)}` : '—'}
            unit="%"
            tone={data && data.low_frequency_range_increase_percent >= 0 ? 'amber' : 'cyan'}
            detail={data ? `Inverse α at ${data.range_gain_reference_frequency_hz.toFixed(0)} Hz` : 'Lower absorption → longer range'}
          />
          <MetricCard
            label="SOUND SPEED"
            value={data ? data.sound_speed_m_s.toFixed(1) : '—'}
            unit="m/s"
            tone="cyan"
            detail="Mackenzie · 1981"
          />
          <MetricCard
            label="PH SCENARIO"
            value={`${targetPh.toFixed(2)} vs 8.20`}
            tone="amber"
            detail="Francois–Garrison · 1982"
          />
        </div>
        <ChartPanel
          title="Ocean acidification · absorption response"
          eyebrow={`FRANCOIS–GARRISON · ${temperature.toFixed(1)} °C · ${salinity.toFixed(1)} PSU · ${depth.toFixed(0)} M`}
          className="acid-chart-panel"
        >
          {loading && <LoadingState label="Sweeping absorption spectrum" />}
          {error && <ErrorState message={error} onRetry={retry} />}
          {!loading && !error && data && (
            <Chart option={option} style={{ height: 420, width: '100%' }} />
          )}
        </ChartPanel>
        <div className="bottom-note">
          <span className="note-mark">i</span>
          <p>
            Range gain is the inverse-absorption ratio at the lowest-frequency sample, assuming
            equal absorption loss. This isolates chemical absorption; it is not a full propagation
            or carbonate-chemistry forecast.
          </p>
        </div>
      </div>
    </div>
  )
}
