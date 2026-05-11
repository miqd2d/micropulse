import React from 'react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine, Area, AreaChart } from 'recharts'

export default function MetricChart({ data, dataKey, color = '#6366f1', threshold, label, type = 'line' }) {
  const Chart = type === 'area' ? AreaChart : LineChart
  const yDomain = dataKey === 'status' ? [0, 1] : [0, 100]
  return (
    <div className="glass rounded-xl p-4">
      <p className="text-sm text-slate-400 mb-3">{label}</p>
      <ResponsiveContainer width="100%" height={180}>
        <Chart data={data}>
          <defs>
            <linearGradient id={`grad-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={color} stopOpacity={0.3} />
              <stop offset="95%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#ffffff0d" />
          <XAxis dataKey="timestamp" tick={{ fontSize: 10, fill: '#64748b' }} tickFormatter={v => v ? new Date(v).toLocaleTimeString() : ''} />
          <YAxis tick={{ fontSize: 10, fill: '#64748b' }} domain={yDomain} />
          <Tooltip contentStyle={{ background: '#1e1e2e', border: '1px solid #ffffff10', borderRadius: 8 }} labelStyle={{ color: '#94a3b8' }} itemStyle={{ color: color }} />
          {threshold && <ReferenceLine y={threshold} stroke="#ef4444" strokeDasharray="4 4" label={{ value: `Threshold: ${threshold}`, fill: '#ef4444', fontSize: 10 }} />}
          {type === 'area'
            ? <Area type="monotone" dataKey={dataKey} stroke={color} fill={`url(#grad-${dataKey})`} strokeWidth={2} dot={false} isAnimationActive />
            : <Line type="monotone" dataKey={dataKey} stroke={color} strokeWidth={2} dot={false} isAnimationActive />
          }
        </Chart>
      </ResponsiveContainer>
    </div>
  )
}
