import React from 'react'
import { ChevronLeft, ChevronRight, Presentation } from 'lucide-react'
import type { StoryChapter } from '../../api/types'

interface StoryModeProps {
  chapters: StoryChapter[]
  currentIndex: number
  onSelectChapter: (idx: number) => void
  onClose: () => void
}

export const StoryMode: React.FC<StoryModeProps> = ({
  chapters,
  currentIndex,
  onSelectChapter,
  onClose,
}) => {
  if (chapters.length === 0) return null
  const chapter = chapters[currentIndex] || chapters[0]

  return (
    <div className="rounded-xl border border-indigo-200 bg-indigo-50/80 p-3.5 shadow-xs">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-indigo-700">
          <Presentation size={15} />
          Guided Viva Story · Chapter {currentIndex + 1} / {chapters.length}
        </div>
        <button
          onClick={onClose}
          className="text-xs font-medium text-indigo-600 hover:text-indigo-900"
        >
          Exit Story
        </button>
      </div>

      <div className="mt-1.5 flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-bold text-slate-900">{chapter.title}</h3>
        <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 text-[10px] font-bold text-white">
          {chapter.concept}
        </span>
      </div>
      <p className="mt-1 text-xs leading-relaxed text-slate-700">{chapter.explanation}</p>

      <div className="mt-2.5 flex items-center justify-between">
        <span className="font-mono text-[11px] text-indigo-700">
          Steps {chapter.start_step}–{chapter.end_step}
          {chapter.focus_agents.length > 0 && ` · Focus: ${chapter.focus_agents.join(', ')}`}
        </span>
        <div className="flex items-center gap-2">
          <button
            disabled={currentIndex === 0}
            onClick={() => onSelectChapter(currentIndex - 1)}
            className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-xs font-semibold text-indigo-700 disabled:opacity-40"
          >
            <ChevronLeft size={14} /> Back
          </button>
          <button
            disabled={currentIndex >= chapters.length - 1}
            onClick={() => onSelectChapter(currentIndex + 1)}
            className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
          >
            Next <ChevronRight size={14} />
          </button>
        </div>
      </div>
    </div>
  )
}
