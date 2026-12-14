import type { EChartsOption } from 'echarts'
import { Activity, CircleDot, Ruler } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useDebouncedRequest } from '../../hooks/useDebouncedRequest'
import type { ParticleFieldRequest, ParticleFieldResponse } from '../../types'
import { Chart } from '../Chart'
import { ChartPanel, ErrorState, LoadingState, MetricCard } from '../WorkspaceShared'
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card'
import { Slider } from '../ui/slider'

export function ParticleMotion() {
  const [frequency, setFrequency] = useState(1000)
  const [range, setRange] = useState(100)
  const payload: ParticleFieldRequest = {
    frequency_hz: frequency,
    source_pressure_pa_at_reference: 1,
    reference_distance_m: 1,
    range_min_m: 0.1,
    range_max_m: range,
    temperature_c: 15,
    salinity_psu: 35,
    depth_m: 100,
    density_kg_m3: 1025,
    point_count: 96,
  }
  const { data, error, loading, retry } = useDebouncedRequest<ParticleFieldResponse>(
    '/v1/particle-motion/field',
    payload,
  )
  const nearFieldDistance = data ? data.sound_speed_m_s / (2 * Math.PI * frequency) : 0

  const option = useMemo<EChartsOption>(() => ({
    animationDuration: 250,
    color: ['#22d3ee', '#f59e0b', '#a78bfa'],
    grid: { top: 48, left: 62, right: 104, bottom: 48 },
    legend: {
      top: 4,
      textStyle: { color: '#9eacc0', fontFamily: 'ui-monospace, monospace', fontSize: 10 },
      itemWidth: 12,
      itemHeight: 8,
    },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'log',
      name: 'RANGE · m',
      nameLocation: 'middle',
      nameGap: 30,
      axisLabel: { color: '#72839a', fontFamily: 'ui-monospace, monospace' },
      nameTextStyle: { color: '#72839a', fontSize: 9, fontFamily: 'ui-monospace, monospace' },
      splitLine: { lineStyle: { color: '#152435' } },
    },
    yAxis: [
      {
        type: 'log',
        name: 'PRESSURE · Pa',
        nameTextStyle: { color: '#22d3ee', fontSize: 9 },
        axisLabel: { color: '#72839a' },
        splitLine: { lineStyle: { color: '#152435' } },
      },
      {
        type: 'log',
        name: 'VELOCITY · m/s',
        position: 'right',
        nameTextStyle: { color: '#f59e0b', fontSize: 9 },
        axisLabel: { color: '#72839a' },
        splitLine: { show: false },
      },
      {
        type: 'log',
        name: 'ACCEL. · m/s²',
        position: 'right',
        offset: 52,
        nameTextStyle: { color: '#a78bfa', fontSize: 9 },
        axisLabel: { show: false },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: 'Pressure · Pa',
        type: 'line',
        showSymbol: false,
        lineStyle: { width: 2 },
        data: (data?.distance_m ?? []).map((distance, index) => [
          distance,
          data?.pressure_pa[index] ?? 0,
        ]),
        markLine: {
          symbol: 'none',
          data: [
            {
              xAxis: nearFieldDistance,
              lineStyle: { color: '#f43f5e', type: 'dashed', width: 1.5 },
              label: { formatter: 'kr = 1', color: '#fb7185', position: 'insideEndTop' },
            },
          ],
        },
      },
      {
        name: 'Particle velocity · m/s',
        type: 'line',
        yAxisIndex: 1,
        showSymbol: false,
        lineStyle: { width: 2 },
        data: (data?.distance_m ?? []).map((distance, index) => [
          distance,
          data?.particle_velocity_m_s[index] ?? 0,
        ]),
      },
      {
        name: 'Acceleration · m/s²',
        type: 'line',
        yAxisIndex: 2,
        showSymbol: false,
        lineStyle: { width: 1.5, type: 'dotted' },
        data: (data?.distance_m ?? []).map((distance, index) => [
          distance,
          data?.particle_acceleration_m_s2[index] ?? 0,
        ]),
      },
    ],
  }), [data, nearFieldDistance])

  return (
    <div className="workspace-grid">
      <aside className="control-dock">
        <Card>
          <CardHeader>
            <div className="panel-heading-icon"><Activity size={16} /></div>
            <div>
              <div className="eyebrow">SOURCE FIELD</div>
              <CardTitle>Wave parameters</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="control-stack">
            <div className="control-group">
              <div className="control-heading">
                <label>Source frequency</label>
                <span className="control-value">{frequency.toLocaleString()} <span>Hz</span></span>
              </div>
              <Slider label="Source frequency" value={frequency} min={200} max={10000} step={100} onChange={setFrequency} />
              <div className="range-labels"><span>200</span><span>10 k</span></div>
            </div>
            <div className="control-group">
              <div className="control-heading">
                <label>Maximum range</label>
                <span className="control-value">{range} <span>m</span></span>
              </div>
              <Slider label="Maximum range" value={range} min={10} max={1000} step={10} onChange={setRange} />
              <div className="range-labels"><span>10</span><span>1 k</span></div>
            </div>
            <div className="model-note"><CircleDot size={14} /><span>1 Pa RMS at 1 m · spherical source</span></div>
          </CardContent>
        </Card>
        <Card className="physics-card">
          <CardHeader>
            <div className="panel-heading-icon amber-icon"><Ruler size={16} /></div>
            <div>
              <div className="eyebrow">FIELD REGIME</div>
              <CardTitle>Reactive near-field</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <div className="equation">|u| / |u<sub>plane</sub>| = √(1 + (kr)<sup>−2</sup>)</div>
            <p className="physics-caption">
              Spherical-wave velocity includes the reactive 1/kr term. At kr ≪ 1, particle motion
              can exceed the plane-wave estimate.
            </p>
          </CardContent>
        </Card>
      </aside>

      <div className="workspace-main">
        <div className="metric-row">
          <MetricCard
            label="NEAR-FIELD BOUNDARY"
            value={data ? nearFieldDistance.toFixed(2) : '—'}
            unit="m"
            tone="danger"
            detail="kr = 1 · λ / 2π"
          />
          <MetricCard
            label="SOUND SPEED"
            value={data ? data.sound_speed_m_s.toFixed(1) : '—'}
            unit="m/s"
            tone="cyan"
            detail="Mackenzie seawater model"
          />
          <MetricCard
            label="FIELD MODEL"
            value="SPHERICAL"
            tone="amber"
            detail="Outgoing monopole · lossless"
          />
        </div>
        <ChartPanel
          title="Pressure & particle motion"
          eyebrow={`RADIAL FIELD · ${frequency.toLocaleString()} HZ`}
          className="motion-chart-panel"
        >
          {loading && <LoadingState label="Calculating radial field" />}
          {error && <ErrorState message={error} onRetry={retry} />}
          {!loading && !error && data && (
            <Chart option={option} style={{ height: 420, width: '100%' }} />
          )}
        </ChartPanel>
        <div className="bottom-note">
          <span className="note-mark">i</span>
          <p>
            Lossless homogeneous-fluid model. Pressure decays as 1/r; absorption, boundary
            reflections, and source directivity are not included in this range sweep.
          </p>
          {data && (
            <span className="nearest-mode mono">
              NEAR FIELD · {data.near_field_boost_ratio_approx[0]?.toFixed(1) ?? '—'}× AT {data.distance_m[0]?.toFixed(1) ?? '—'} M
            </span>
          )}
        </div>
      </div>
    </div>
  )
}
