import React, { useState } from 'react'
import { Truck as TruckIcon } from 'lucide-react'

interface FleetControlProps {
  currentCount: number
  throughput: number
  onSetTrucks: (count: number) => void
}

export const FleetControl: React.FC<FleetControlProps> = ({
  currentCount,
  throughput,
  onSetTrucks,
}) => {
  const [samples, setSamples] = useState<{ count: number; throughput: number }[]>([])
  const sizes = [10, 15, 20, 30, 40]

  const handleSelect = (n: number) => {
    setSamples((prev) => [...prev.slice(-10), { count: currentCount, throughput }])
    onSetTrucks(n)
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2 shadow-xs">
      <div className="flex items-center gap-2 text-xs">
        <TruckIcon size={15} className="text-sky-600" />
        <span className="font-semibold text-slate-800">
          Live Truck Fleet ({currentCount} active):
        </span>
        <div className="flex gap-1.5">
          {sizes.map((n) => (
            <button
              key={n}
              onClick={() => handleSelect(n)}
              className={`rounded-md border px-2 py-1 font-semibold ${
                currentCount === n
                  ? 'border-sky-600 bg-sky-600 text-white'
                  : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
              }`}
            >
              {n}
            </button>
          ))}
        </div>
      </div>

      {samples.length > 0 && (
        <div className="text-[11px] text-slate-500">
          Session samples:{' '}
          {samples.map((s, i) => (
            <span key={i} className="mr-2 font-mono">
              {s.count}t→{Math.round(s.throughput)}mv/h
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
