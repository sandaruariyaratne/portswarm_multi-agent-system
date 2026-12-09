import React, { useState } from 'react'
import { ChevronDown, ChevronUp, Info } from 'lucide-react'
import { THEME } from '../../theme'

interface LegendProps {
  hasPhase2: boolean
}

export const Legend: React.FC<LegendProps> = ({ hasPhase2 }) => {
  const [open, setOpen] = useState(false)

  const performatives = [
    { key: 'cfp', label: 'CFP (Call for Proposals)' },
    { key: 'propose', label: 'Propose' },
    { key: 'accept-proposal', label: 'Accept Proposal' },
    { key: 'reject-proposal', label: 'Reject / Refuse' },
    { key: 'request', label: 'Request' },
    { key: 'failure', label: 'Failure' },
    { key: 'inform', label: 'Inform' },
  ]

  return (
    <div className="rounded-xl border border-slate-200 bg-white/95 shadow-xs backdrop-blur-xs">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-3 py-2 text-xs font-semibold text-slate-700"
      >
        <span className="inline-flex items-center gap-1.5">
          <Info size={14} className="text-sky-600" /> Map & MAS Legend
        </span>
        {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
      </button>

      {open && (
        <div className="space-y-3 border-t border-slate-100 p-3 text-xs text-slate-600">
          <div>
            <div className="mb-1.5 font-semibold text-slate-800">Message Flight Dots (ACL)</div>
            <div className="grid grid-cols-2 gap-1.5">
              {performatives.map((p) => (
                <div key={p.key} className="flex items-center gap-1.5">
                  <span
                    className="inline-block h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: THEME.colors.performatives[p.key] }}
                  />
                  <span>{p.label}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 border-t border-slate-100 pt-2">
            <div>
              <div className="mb-1 font-semibold text-slate-800">Ships</div>
              <div>Mainline: 2 container tiers</div>
              <div>Feeder: 1 tier, shorter hull</div>
              <div className="mt-1 flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-4 rounded-xs border-2 border-amber-500" /> At risk
              </div>
              <div className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-4 rounded-xs border-2 border-red-500" /> Late
              </div>
            </div>
            <div>
              <div className="mb-1 font-semibold text-slate-800">Quay Cranes</div>
              <div className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-xs bg-yellow-400" /> Working / Idle
              </div>
              <div className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-xs bg-red-500" /> Failed
              </div>
              <div className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-xs bg-slate-400" /> Stopped (Storm)
              </div>
              {hasPhase2 && (
                <div className="flex items-center gap-1.5">
                  <span className="inline-block h-2.5 w-2.5 rounded-xs bg-amber-500" /> Waiting for truck
                </div>
              )}
            </div>
          </div>

          {hasPhase2 && (
            <div className="border-t border-slate-100 pt-2">
              <div className="mb-1 font-semibold text-slate-800">Phase 2: Blackboard & Road</div>
              <div className="flex items-center gap-2">
                <span className="inline-block h-2.5 w-2.5 bg-sky-600" /> Square tag = Blackboard job (indirect)
                <span className="ml-2 inline-block h-2.5 w-2.5 rounded-full bg-purple-600" /> Round ball = Direct ACL
              </div>
              <div className="mt-1 flex items-center gap-2">
                Road colour: <span className="text-slate-500">grey free</span> →{' '}
                <span className="text-amber-600">amber busy</span> →{' '}
                <span className="text-red-600">red jammed</span>
              </div>
            </div>
          )}

          <div className="border-t border-slate-100 pt-2 text-[11px] text-slate-500">
            <strong>Terms:</strong> <em>Berth</em> = quay parking slot; <em>Quay crane</em> = rail gantry lifting
            boxes; <em>Anchorage</em> = waiting zone at sea.
          </div>
        </div>
      )}
    </div>
  )
}
