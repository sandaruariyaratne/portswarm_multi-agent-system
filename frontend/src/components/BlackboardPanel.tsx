import React from 'react'
import { motion } from 'motion/react'
import type { BlackboardSnapshot } from '../api/types'

interface BlackboardPanelProps {
  blackboard: BlackboardSnapshot
  currentStep: number
  onHoverAgents: (agents: string[]) => void
}

export const BlackboardPanel: React.FC<BlackboardPanelProps> = ({
  blackboard,
  currentStep,
  onHoverAgents,
}) => {
  const posted = blackboard.open.filter((j) => !j.claimed_by)
  const claimed = blackboard.open.filter((j) => Boolean(j.claimed_by))
  const completed = blackboard.events.filter((e) => e.type === 'complete')

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
      <div className="mb-2 flex items-center justify-between">
        <span className="text-sm font-semibold text-slate-800">
          Shared Blackboard ({blackboard.open.length} open)
        </span>
        <span className="text-[11px] text-slate-500">Indirect coordination</span>
      </div>

      <div className="grid grid-cols-3 gap-2 text-xs">
        {/* Posted */}
        <div className="rounded-lg bg-slate-50 p-2">
          <div className="mb-1.5 font-bold text-sky-700">Posted ({posted.length})</div>
          <div className="max-h-48 space-y-1 overflow-y-auto">
            {posted.slice(0, 12).map((j) => (
              <motion.div
                key={j.job_id}
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                onMouseEnter={() => onHoverAgents([j.crane_id])}
                onMouseLeave={() => onHoverAgents([])}
                className={`rounded-md border p-1.5 text-[11px] ${
                  j.stale
                    ? 'border-amber-300 bg-amber-50 text-amber-900'
                    : 'border-slate-200 bg-white text-slate-700'
                }`}
              >
                <div className="font-semibold">{j.job_id}</div>
                <div>
                  {j.crane_id} → {j.drop_block}
                </div>
                <div className="text-[10px] text-slate-400">
                  wait {Math.max(0, currentStep - j.posted_step)} steps {j.stale ? '· STALE' : ''}
                </div>
              </motion.div>
            ))}
          </div>
        </div>

        {/* Claimed */}
        <div className="rounded-lg bg-slate-50 p-2">
          <div className="mb-1.5 font-bold text-emerald-700">Claimed ({claimed.length})</div>
          <div className="max-h-48 space-y-1 overflow-y-auto">
            {claimed.slice(0, 12).map((j) => (
              <div
                key={j.job_id}
                onMouseEnter={() =>
                  onHoverAgents([j.crane_id, ...(j.claimed_by ? [j.claimed_by] : [])])
                }
                onMouseLeave={() => onHoverAgents([])}
                className="rounded-md border border-emerald-200 bg-white p-1.5 text-[11px] text-slate-700"
              >
                <div className="font-semibold">{j.job_id}</div>
                <div className="text-emerald-700">{j.claimed_by}</div>
                <div className="text-[10px] text-slate-400">{j.crane_id}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Done */}
        <div className="rounded-lg bg-slate-50 p-2">
          <div className="mb-1.5 font-bold text-teal-700">Done ({completed.length})</div>
          <div className="max-h-48 space-y-1 overflow-y-auto">
            {completed.slice(0, 12).map((e, idx) => (
              <div
                key={`${e.job_id}-${idx}`}
                className="rounded-md border border-slate-200 bg-white p-1.5 text-[11px] text-slate-600"
              >
                <div className="font-semibold">{e.job_id}</div>
                <div>{e.truck_id}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
