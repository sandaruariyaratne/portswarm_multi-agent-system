import React, { useState } from 'react'
import { motion } from 'motion/react'
import type { MessageSnapshot } from '../api/types'
import { THEME } from '../theme'

interface MessageLogProps {
  messages: MessageSnapshot[]
  onHoverAgents: (agents: string[]) => void
  onSelectAgent: (id: string) => void
}

export const MessageLog: React.FC<MessageLogProps> = ({
  messages,
  onHoverAgents,
  onSelectAgent,
}) => {
  const [filter, setFilter] = useState('')
  // Cranes report finished moves every step; hiding these keeps negotiation visible
  const [showWork, setShowWork] = useState(false)
  const routineCount = messages.filter((m) => m.kind === 'crane_moves').length

  const filtered = messages
    .filter((m) => showWork || m.kind !== 'crane_moves')
    .filter((m) => {
      if (!filter.trim()) return true
      const q = filter.toLowerCase()
      return (
        m.sender.toLowerCase().includes(q) ||
        m.receiver.toLowerCase().includes(q) ||
        m.performative.toLowerCase().includes(q)
      )
    })
    .slice(0, 60)

  return (
    <div className="flex h-96 flex-col rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="flex items-center justify-between border-b border-slate-100 px-3.5 py-2.5">
        <span className="text-sm font-semibold text-slate-800">
          ACL Message Space ({messages.length})
        </span>
        <div className="flex items-center gap-2">
        <button
          onClick={() => setShowWork((v) => !v)}
          title="Crane 'moves done' reports are sent every step"
          className={`rounded-md border px-2 py-1 text-[11px] ${
            showWork ? 'border-sky-300 bg-sky-50 text-sky-700' : 'border-slate-200 text-slate-500'
          }`}
        >
          {showWork ? 'Hide' : 'Show'} work reports ({routineCount})
        </button>
        <input
          type="text"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter agent or act..."
          className="w-36 rounded-md border border-slate-200 px-2 py-1 text-xs text-slate-700 focus:border-sky-500 focus:outline-none"
        />
        </div>
      </div>

      <div className="flex-1 space-y-1.5 overflow-y-auto p-2.5">
        {filtered.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-400">
            No messages logged yet. Press Play or Step to watch agents negotiate.
          </div>
        ) : (
          filtered.map((m) => {
            const color = THEME.colors.performatives[m.performative] || '#64748b'
            return (
              <motion.div
                key={m.id}
                initial={{ opacity: 0, y: -6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.18 }}
                onMouseEnter={() => onHoverAgents([m.sender, m.receiver])}
                onMouseLeave={() => onHoverAgents([])}
                onClick={() => onSelectAgent(m.sender)}
                className="cursor-pointer rounded-lg border border-slate-100 bg-slate-50/70 px-2.5 py-1.5 text-xs hover:border-sky-200 hover:bg-sky-50/50"
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase text-white"
                    style={{ backgroundColor: color }}
                  >
                    {m.performative}
                  </span>
                  <span className="font-mono text-[10px] text-slate-400">step {m.step}</span>
                </div>
                <div className="mt-1 font-medium text-slate-800">
                  {m.sender} <span className="text-slate-400">→</span> {m.receiver}
                </div>
                <div className="truncate text-[11px] text-slate-500">{m.summary}</div>
              </motion.div>
            )
          })
        )}
      </div>
    </div>
  )
}
