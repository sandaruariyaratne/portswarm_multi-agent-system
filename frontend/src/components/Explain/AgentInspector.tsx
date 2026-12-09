import React from 'react'
import { X } from 'lucide-react'
import type { AgentDetail } from '../../api/types'

interface AgentInspectorProps {
  detail: AgentDetail | null
  onClose: () => void
}

export const AgentInspector: React.FC<AgentInspectorProps> = ({ detail, onClose }) => {
  if (!detail) return null

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between border-b border-slate-100 pb-2.5">
        <div>
          <div className="text-base font-bold text-slate-900">{detail.id}</div>
          <div className="mt-0.5 flex flex-wrap gap-1.5 text-[11px]">
            <span className="rounded-full bg-sky-100 px-2 py-0.5 font-semibold text-sky-800">
              {detail.role} agent
            </span>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
              {detail.agent_type}
            </span>
            {detail.suspended && (
              <span className="rounded-full bg-red-100 px-2 py-0.5 font-semibold text-red-700">
                SUSPENDED
              </span>
            )}
          </div>
        </div>
        <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
          <X size={16} />
        </button>
      </div>

      <div className="mt-3 space-y-3 text-xs">
        <div>
          <span className="font-semibold text-slate-700">Goal: </span>
          <span className="text-slate-600">{detail.goal}</span>
        </div>

        {/* Beliefs */}
        <div>
          <div className="mb-1 font-semibold text-slate-700">Personal Beliefs (Local Ontology)</div>
          <div className="max-h-28 overflow-y-auto rounded-lg bg-slate-50 p-2 font-mono text-[11px] text-slate-700">
            {Object.entries(detail.beliefs)
              .filter(([k]) => !k.startsWith('directory'))
              .map(([k, v]) => (
                <div key={k} className="truncate">
                  <span className="text-slate-500">{k}:</span> {JSON.stringify(v)}
                </div>
              ))}
          </div>
        </div>

        {/* Decision History with utility score bars */}
        <div>
          <div className="mb-1 font-semibold text-slate-700">
            Autonomous Decision History ({detail.decisions.length})
          </div>
          {detail.decisions.length === 0 ? (
            <div className="text-slate-400">No decisions recorded yet.</div>
          ) : (
            <div className="max-h-56 space-y-2 overflow-y-auto">
              {[...detail.decisions].reverse().map((dec, idx) => (
                <div key={idx} className="rounded-lg border border-slate-100 bg-slate-50 p-2">
                  <div className="flex justify-between font-semibold text-slate-800">
                    <span>{dec.type}</span>
                    <span className="font-mono text-[10px] text-slate-400">step {dec.step}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-600">
                    Chosen: <strong className="text-emerald-700">{String(dec.chosen)}</strong> — {dec.reason}
                  </div>
                  {dec.options.length > 0 && (
                    <div className="mt-1.5 space-y-1">
                      {dec.options.slice(0, 6).map((opt, oi) => {
                        const label = String(
                          opt.berth_id ?? opt.crane_id ?? opt.job_id ?? opt.ship_id ?? opt.action ?? oi
                        )
                        const isChosen =
                          label === String(dec.chosen) ||
                          (Array.isArray(dec.chosen) && dec.chosen.includes(label))
                        const score =
                          typeof opt.utility === 'number'
                            ? opt.utility
                            : typeof opt.distance === 'number'
                              ? -opt.distance
                              : null
                        return (
                          <div
                            key={oi}
                            className={`flex items-center justify-between rounded-sm px-1.5 py-0.5 text-[10px] ${
                              isChosen ? 'bg-emerald-100 font-semibold text-emerald-900' : 'bg-white text-slate-600'
                            }`}
                          >
                            <span>{label}</span>
                            <span className="font-mono">
                              {score !== null ? `score ${score}` : JSON.stringify(opt).slice(0, 40)}
                            </span>
                          </div>
                        )
                      })}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
