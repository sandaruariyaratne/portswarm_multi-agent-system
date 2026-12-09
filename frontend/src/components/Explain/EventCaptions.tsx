import React from 'react'
import { AnimatePresence, motion } from 'motion/react'
import type { CaptionSnapshot } from '../../api/types'
import { THEME } from '../../theme'

interface EventCaptionsProps {
  captions: CaptionSnapshot[]
  activeCaption: CaptionSnapshot | null
  onSelectCaption: (caption: CaptionSnapshot) => void
}

export const EventCaptions: React.FC<EventCaptionsProps> = ({
  captions,
  activeCaption,
  onSelectCaption,
}) => {
  return (
    <div className="space-y-2">
      {/* Live floating banner for the latest MAS episode */}
      <AnimatePresence mode="wait">
        {activeCaption && (
          <motion.div
            key={activeCaption.id}
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            onClick={() => onSelectCaption(activeCaption)}
            className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2 shadow-sm hover:border-sky-300"
          >
            <div className="flex items-center gap-2.5">
              <span
                className="rounded-full px-2.5 py-0.5 text-[11px] font-bold text-white"
                style={{
                  backgroundColor: THEME.colors.concepts[activeCaption.concept] || '#0284c7',
                }}
              >
                {activeCaption.concept_label}
              </span>
              <span className="text-sm font-medium text-slate-800">{activeCaption.text}</span>
            </div>
            <span className="font-mono text-xs text-slate-400">step {activeCaption.step}</span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Scrollable caption history */}
      {captions.length > 0 && (
        <div className="max-h-36 overflow-y-auto rounded-xl border border-slate-200 bg-white p-2.5">
          <div className="mb-1.5 text-xs font-semibold text-slate-500">
            Narrated MAS Episodes ({captions.length})
          </div>
          <div className="space-y-1">
            {captions.slice(0, 25).map((cap) => (
              <button
                key={cap.id}
                onClick={() => onSelectCaption(cap)}
                className="flex w-full items-center justify-between gap-2 rounded-lg px-2 py-1 text-left text-xs hover:bg-slate-50"
              >
                <span className="flex items-center gap-2 truncate">
                  <span
                    className="h-2 w-2 shrink-0 rounded-full"
                    style={{ backgroundColor: THEME.colors.concepts[cap.concept] || '#0284c7' }}
                  />
                  <span className="font-semibold text-slate-700">{cap.concept_label}:</span>
                  <span className="truncate text-slate-600">{cap.text}</span>
                </span>
                <span className="shrink-0 font-mono text-[10px] text-slate-400">s{cap.step}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
