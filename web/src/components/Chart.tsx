import { LineChart, ScatterChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import * as echarts from 'echarts/core'
import type { EChartsOption } from 'echarts'
import { CanvasRenderer } from 'echarts/renderers'
import type { CSSProperties } from 'react'
import EChartsReactCore from 'echarts-for-react/lib/core'

echarts.use([
  LineChart,
  ScatterChart,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  CanvasRenderer,
])

interface ChartProps {
  option: EChartsOption
  style?: CSSProperties
}

export function Chart({ option, style }: ChartProps) {
  return <EChartsReactCore echarts={echarts} option={option} style={style} />
}
