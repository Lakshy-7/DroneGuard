import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Typography } from '@mui/material'
import { BLUE, GOLD, SEVERITY } from '../theme'

const COLORS = [BLUE, GOLD, '#3ecf8e', '#ef4d5a', '#a78bfa', '#f28c38']
const tip = { contentStyle: { background: '#0a1326', border: '1px solid #243558' }, itemStyle: { color: '#fff' } }
const Empty = () => <Typography color="text.secondary">No data in this period.</Typography>

export function Bars({ data, height = 240 }) {
  if (!data?.some((d) => d.value)) return <Empty />
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data}>
        <CartesianGrid stroke="#243558" vertical={false} />
        <XAxis dataKey="name" stroke="#8aa0c8" fontSize={11} />
        <YAxis allowDecimals={false} stroke="#8aa0c8" fontSize={11} />
        <Tooltip {...tip} cursor={{ fill: '#ffffff10' }} />
        <Bar dataKey="value" name="Count">
          {data.map((d, i) => <Cell key={d.name} fill={SEVERITY[d.name] || COLORS[i % COLORS.length]} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function Donut({ data, height = 240 }) {
  const rows = (data || []).filter((d) => d.value)
  if (!rows.length) return <Empty />
  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie data={rows} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80}>
          {rows.map((d, i) => <Cell key={d.name} fill={SEVERITY[d.name] || COLORS[i % COLORS.length]} />)}
        </Pie>
        <Tooltip {...tip} />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  )
}

export function Trend({ data, height = 260 }) {
  if (!data?.some((d) => d.detections || d.alerts)) return <Empty />
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data}>
        <CartesianGrid stroke="#243558" />
        <XAxis dataKey="date" stroke="#8aa0c8" fontSize={11} tickFormatter={(d) => d.slice(5)} />
        <YAxis allowDecimals={false} stroke="#8aa0c8" fontSize={11} />
        <Tooltip {...tip} />
        <Legend />
        <Line dataKey="detections" name="Detections" stroke={BLUE} dot={false} />
        <Line dataKey="alerts" name="Alerts" stroke={GOLD} dot={false} />
        <Line dataKey="critical" name="Critical alerts" stroke={SEVERITY.CRITICAL} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  )
}
