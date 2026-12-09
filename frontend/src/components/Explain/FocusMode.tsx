import React, { useEffect } from 'react'
import { Eye, X } from 'lucide-react'

interface FocusModeProps {
  autoFocus: boolean
  activeFocusAgents: string[]
  onToggleAutoFocus: () => void
  onClearFocus: () => void
}

export const FocusMode: React.FC<FocusModeProps> = ({
  autoFocus,
  activeFocusAgents,
  onToggleAutoFocus,
  onClearFocus,
}) => {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClearFocus()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClearFocus])

  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        onClick={onToggleAutoFocus}
        className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium ${
          autoFocus
            ? 'border-sky-300 bg-sky-50 text-sky-700'
            : 'border-slate-200 bg-white text-slate-600'
        }`}
      >
        <Eye size={13} /> Auto-Focus: {autoFocus ? 'On' : 'Off'}
      </button>

      {activeFocusAgents.length > 0 && (
        <div className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-2.5 py-1 text-xs text-white">
          <span>Focused: {activeFocusAgents.join(', ')}</span>
          <button onClick={onClearFocus} className="hover:text-sky-300" title="Clear focus (Esc)">
            <X size={13} />
          </button>
        </div>
      )}
    </div>
  )
}
