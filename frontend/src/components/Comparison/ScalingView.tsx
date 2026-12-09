import React from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

interface ScalingRow {
  fleet_size: number
  throughput_mean: number
  throughput_ci_low: number
  throughput_ci_high: number
  turnaround_mean: number
  empty_trip_ratio_mean: number
  crane_wait_ratio_mean: number
  road_congestion_mean: number
}

interface ScalingViewProps {
  rows: ScalingRow[]
}

export const ScalingView: React.FC<ScalingViewProps> = ({ rows }) => {
  if (!rows || rows.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-xs text-slate-400">
        Run experiment E5 (e5_truck_scaling.yaml) to display the fleet scaling curve.
      </div>
    )
  }

  const peak = rows.reduce((best, r) =>
    r.throughput_mean > best.throughput_mean ? r : best
  )

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-slate-900">
            E5 Truck Scaling — "More Agents != Better Performance"
          </h3>
          <p className="text-xs text-slate-600">
            Beyond about <strong>{peak.fleet_size} trucks</strong>, quay-road congestion cancels the benefit of adding more agents.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="h-56">
          <div className="mb-1 text-xs font-semibold text-slate-700">
            Throughput (moves/hour) vs. Fleet Size
          </div>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="fleet_size" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="throughput_mean"
                stroke="#0284c7"
                strokeWidth={2.5}
                name="Throughput (mv/h)"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="h-56">
          <div className="mb-1 text-xs font-semibold text-slate-700">
            Truck Turnaround (min) & Road Congestion
          </div>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="fleet_size" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="turnaround_mean"
                stroke="#ea580c"
                strokeWidth={2}
                name="Turnaround (min)"
              />
              <Line
                type="monotone"
                dataKey="road_congestion_mean"
                stroke="#dc2626"
                strokeWidth={2}
                name="Road Congestion"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
