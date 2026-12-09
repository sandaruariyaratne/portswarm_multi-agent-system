import React from 'react'

interface EmergenceMetrics {
  swap_count?: { mas?: { mean: number } }
  crane_rebalance_count?: { mas?: { mean: number } }
}

interface EmergenceViewProps {
  metrics?: EmergenceMetrics
}

export const EmergenceView: React.FC<EmergenceViewProps> = ({ metrics }) => {
  if (!metrics) return null
  const swaps = metrics.swap_count?.mas?.mean ?? 0
  const rebalances = metrics.crane_rebalance_count?.mas?.mean ?? 0

  return (
    <div className="rounded-xl border border-purple-200 bg-purple-50/60 p-4">
      <h3 className="text-sm font-bold text-purple-900">
        E4 Emergent Behaviour — Unprogrammed System-Level Patterns (30 seeds)
      </h3>
      <p className="mt-1 text-xs text-purple-800">
        Neither slot swaps nor cross-berth crane sharing was centrally scripted; both emerge from local agent rules.
      </p>
      <div className="mt-3 grid grid-cols-2 gap-3 sm:max-w-md">
        <div className="rounded-lg bg-white p-3 shadow-xs">
          <div className="text-xs text-slate-500">Mean Slot Swaps / Week</div>
          <div className="text-xl font-bold text-purple-700">{swaps.toFixed(1)}</div>
        </div>
        <div className="rounded-lg bg-white p-3 shadow-xs">
          <div className="text-xs text-slate-500">Mean Crane Rebalances / Week</div>
          <div className="text-xl font-bold text-teal-700">{rebalances.toFixed(1)}</div>
        </div>
      </div>
    </div>
  )
}
