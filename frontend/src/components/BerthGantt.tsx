import React, { useMemo } from 'react'
import type { StepSnapshot } from '../api/types'

interface BerthGanttProps {
  history: StepSnapshot[]
  currentStep: number
  onSelectStep?: (step: number) => void
  onSelectAgent?: (id: string) => void
}

interface Segment {
  berthId: string
  shipId: string
  start: number
  end: number
  late: boolean
  priority: number
}

export const BerthGantt: React.FC<BerthGanttProps> = ({
  history,
  currentStep,
  onSelectStep,
  onSelectAgent,
}) => {
  const { berths, segments, swaps, maxStep } = useMemo(() => {
    const berthIds = history.length > 0 ? history[0].berths.map((b) => b.id) : []
    const activeMap = new Map<string, Segment>()
    const done: Segment[] = []
    const swapMarkers: { step: number; label: string }[] = []

    history.forEach((snap) => {
      snap.events.forEach((ev) => {
        if (ev.type === 'slot_swap') {
          swapMarkers.push({ step: snap.step, label: ev.target })
        }
      })

      const shipLookup = new Map(snap.ships.map((s) => [s.id, s]))
      snap.berths.forEach((b) => {
        const current = activeMap.get(b.id)
        if (b.ship_id) {
          const sh = shipLookup.get(b.ship_id)
          if (current && current.shipId === b.ship_id) {
            current.end = snap.step
            if (sh?.late) current.late = true
          } else {
            if (current) done.push(current)
            activeMap.set(b.id, {
              berthId: b.id,
              shipId: b.ship_id,
              start: snap.step,
              end: snap.step,
              late: Boolean(sh?.late),
              priority: sh?.priority ?? 1,
            })
          }
        } else if (current) {
          done.push(current)
          activeMap.delete(b.id)
        }
      })
    })

    activeMap.forEach((seg) => done.push(seg))
    const maxS = Math.max(50, currentStep, history[history.length - 1]?.step ?? 50)
    return { berths: berthIds, segments: done, swaps: swapMarkers, maxStep: maxS }
  }, [history, currentStep])

  if (berths.length === 0) {
    return (
      <div className="flex h-48 items-center justify-center rounded-xl border border-slate-200 bg-white text-sm text-slate-400">
        Berth Gantt timeline populates as the simulation steps forward.
      </div>
    )
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="mb-3 flex items-center justify-between text-xs">
        <span className="font-semibold text-slate-800">Berth Occupancy Gantt Timeline</span>
        <span className="text-slate-500">
          Blue = Mainline · Teal = Feeder · Red = Late · Purple markers = Slot swaps
        </span>
      </div>

      <div className="space-y-2">
        {berths.map((berthId) => {
          const berthSegs = segments.filter((s) => s.berthId === berthId)
          return (
            <div key={berthId} className="flex items-center gap-3">
              <div className="w-20 text-xs font-semibold text-slate-700">{berthId}</div>
              <div className="relative h-7 flex-1 rounded-md bg-slate-100">
                {berthSegs.map((seg, idx) => {
                  const leftPct = Math.min(98.8, (seg.start / maxStep) * 100)
                  const widthPct = Math.min(
                    100 - leftPct,
                    Math.max(1.2, ((seg.end - seg.start + 1) / maxStep) * 100)
                  )
                  const bg = seg.late
                    ? '#dc2626'
                    : seg.priority >= 2
                      ? '#2563eb'
                      : '#0d9488'
                  return (
                    <button
                      key={`${seg.shipId}-${idx}`}
                      onClick={() => onSelectAgent?.(seg.shipId)}
                      title={`${seg.shipId} (steps ${seg.start}–${seg.end})`}
                      style={{
                        left: `${leftPct}%`,
                        width: `${widthPct}%`,
                        backgroundColor: bg,
                      }}
                      className="absolute top-1 h-5 truncate rounded-sm px-1 text-[10px] font-semibold text-white hover:brightness-110"
                    >
                      {seg.shipId.replace('ship-', 'S')}
                    </button>
                  )
                })}
                {swaps.map((sw, i) => (
                  <button
                    key={i}
                    onClick={() => onSelectStep?.(sw.step)}
                    style={{ left: `${(sw.step / maxStep) * 100}%` }}
                    title={`Swap at step ${sw.step}: ${sw.label}`}
                    className="absolute top-0 h-7 w-1 bg-purple-600"
                  />
                ))}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
