import React from 'react'
import { motion } from 'motion/react'
import type { MetricsSnapshot } from '../api/types'

interface MetricCardsProps {
  metrics: MetricsSnapshot
  history: MetricsSnapshot[]
}

const Sparkline: React.FC<{ values: number[]; color: string }> = ({ values, color }) => {
  if (values.length < 2) {
    return <div className="h-5 w-full" />
  }
  const min = Math.min(...values)
  const max = Math.max(...values)
  const span = max - min || 1
  const pts = values
    .slice(-24)
    .map((v, i, arr) => {
      const x = (i / Math.max(1, arr.length - 1)) * 100
      const y = 18 - ((v - min) / span) * 14
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')

  return (
    <svg viewBox="0 0 100 20" className="h-5 w-full overflow-visible">
      <polyline fill="none" stroke={color} strokeWidth={1.8} points={pts} />
    </svg>
  )
}

export const MetricCards: React.FC<MetricCardsProps> = ({ metrics, history }) => {
  const cards = [
    {
      label: 'Avg Wait',
      value: `${metrics.avg_wait_hours.toFixed(2)} h`,
      series: history.map((m) => m.avg_wait_hours),
      color: '#0284c7',
    },
    {
      label: 'Berth Utilisation',
      value: `${Math.round(metrics.berth_utilisation * 100)}%`,
      series: history.map((m) => m.berth_utilisation * 100),
      color: '#0d9488',
    },
    {
      label: 'Throughput',
      value: `${Math.round(metrics.throughput_moves_per_hour)} mv/h`,
      series: history.map((m) => m.throughput_moves_per_hour),
      color: '#2563eb',
    },
    {
      label: 'Deadline Misses',
      value: `${metrics.deadline_misses}`,
      series: history.map((m) => m.deadline_misses),
      color: metrics.deadline_misses > 0 ? '#dc2626' : '#16a34a',
    },
    {
      label: 'Emergence (Swaps / Rebal)',
      value: `${metrics.swap_count} / ${metrics.crane_rebalance_count}`,
      series: history.map((m) => m.swap_count + m.crane_rebalance_count),
      color: '#9333ea',
    },
  ]

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {cards.map((card) => (
        <div
          key={card.label}
          className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 shadow-xs"
        >
          <div className="text-xs font-medium text-slate-500">{card.label}</div>
          <motion.div
            key={card.value}
            initial={{ opacity: 0.7, y: -2 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2 }}
            className="mt-0.5 text-lg font-bold tracking-tight text-slate-900"
          >
            {card.value}
          </motion.div>
          <Sparkline values={card.series} color={card.color} />
        </div>
      ))}
    </div>
  )
}
