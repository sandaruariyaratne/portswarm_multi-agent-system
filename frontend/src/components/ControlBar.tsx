import React from 'react'
import {
  CloudLightning,
  Pause,
  Play,
  RotateCcw,
  Ship as ShipIcon,
  SkipForward,
  Sparkles,
  Wrench,
} from 'lucide-react'
import type { ScenarioInfo } from '../api/types'

interface ControlBarProps {
  mode: 'live' | 'replay'
  playing: boolean
  speed: number
  strategy: string
  scenario: string
  scenarios: ScenarioInfo[]
  showFlights: boolean
  demoMode: boolean
  step: number
  maxStep: number
  simTime: string
  onTogglePlay: () => void
  onStep: () => void
  onReset: () => void
  onSpeedChange: (sps: number) => void
  onStrategyChange: (strategy: string) => void
  onScenarioChange: (scenario: string) => void
  onInject: (event: string) => void
  onToggleFlights: () => void
  onToggleDemoMode: () => void
  onScrub?: (stepIdx: number) => void
}

export const ControlBar: React.FC<ControlBarProps> = ({
  mode,
  playing,
  speed,
  strategy,
  scenario,
  scenarios,
  showFlights,
  demoMode,
  step,
  maxStep,
  simTime,
  onTogglePlay,
  onStep,
  onReset,
  onSpeedChange,
  onStrategyChange,
  onScenarioChange,
  onInject,
  onToggleFlights,
  onToggleDemoMode,
  onScrub,
}) => {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2.5 shadow-xs">
      {/* Playback buttons */}
      <div className="flex items-center gap-2">
        <button
          onClick={onTogglePlay}
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-sky-700"
        >
          {playing ? <Pause size={15} /> : <Play size={15} />}
          {playing ? 'Pause' : 'Play'}
        </button>
        <button
          onClick={onStep}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          title="Step +1"
        >
          <SkipForward size={15} /> Step
        </button>
        <button
          onClick={onReset}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          title="Reset simulation"
        >
          <RotateCcw size={15} />
        </button>

        <div className="ml-2 flex flex-wrap items-center gap-1.5 text-xs text-slate-600">
          <span>Speed</span>
          <div className="flex overflow-hidden rounded-md border border-slate-200 bg-slate-50">
            {[0.1, 0.25, 0.5, 1, 2, 4, 10].map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => onSpeedChange(preset)}
                className={`px-1.5 py-0.5 font-mono text-[11px] font-semibold ${
                  Math.abs(speed - preset) < 0.01
                    ? 'bg-sky-600 text-white'
                    : 'text-slate-600 hover:bg-slate-200/70'
                }`}
                title={`${preset} steps/sec (${(1 / preset).toFixed(1)}s per step)`}
              >
                {preset}x
              </button>
            ))}
          </div>
          <input
            type="range"
            min={0.1}
            max={20}
            step={0.1}
            value={speed}
            onChange={(e) => onSpeedChange(parseFloat(e.target.value))}
            className="w-20 accent-sky-600"
          />
          <span className="w-11 font-mono">{Number(speed.toFixed(2))}x</span>
        </div>

        <span className="ml-2 rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">
          Step {step} · {simTime}
        </span>
      </div>

      {/* Strategy & scenario controls (live mode) */}
      {mode === 'live' && (
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex overflow-hidden rounded-lg border border-slate-200 text-xs font-semibold">
            {['mas', 'fcfs'].map((st) => (
              <button
                key={st}
                onClick={() => onStrategyChange(st)}
                className={`px-2.5 py-1.5 uppercase ${
                  strategy === st
                    ? 'bg-sky-600 text-white'
                    : 'bg-white text-slate-600 hover:bg-slate-50'
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          <select
            value={scenario}
            onChange={(e) => onScenarioChange(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700"
          >
            {scenarios.length === 0 ? (
              <option value="e1_normal">e1_normal</option>
            ) : (
              scenarios.map((s) => (
                <option key={s.name} value={s.name}>
                  {s.name}
                </option>
              ))
            )}
          </select>

          <button
            onClick={() => onInject('crane_failure')}
            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
          >
            <Wrench size={13} /> Fail Crane
          </button>
          <button
            onClick={() => onInject('storm')}
            className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
          >
            <CloudLightning size={13} /> Storm
          </button>
          <button
            onClick={() => onInject('unexpected_arrival')}
            className="inline-flex items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-700 hover:bg-amber-100"
          >
            <ShipIcon size={13} /> Extra Ship
          </button>
        </div>
      )}

      {/* Toggles & replay scrubber */}
      <div className="flex items-center gap-2">
        <button
          onClick={onToggleFlights}
          className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
            showFlights
              ? 'border-sky-300 bg-sky-50 text-sky-700'
              : 'border-slate-200 text-slate-600'
          }`}
        >
          Flights: {showFlights ? 'On' : 'Off'}
        </button>
        <button
          onClick={onToggleDemoMode}
          className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
            demoMode
              ? 'border-purple-300 bg-purple-50 text-purple-700'
              : 'border-slate-200 text-slate-600'
          }`}
          title="Auto-slow on key MAS episodes"
        >
          <Sparkles size={13} /> Demo Slow
        </button>
      </div>

      {mode === 'replay' && onScrub && (
        <div className="flex w-full items-center gap-3 border-t border-slate-100 pt-2">
          <span className="text-xs font-medium text-slate-500">Timeline</span>
          <input
            type="range"
            min={0}
            max={Math.max(1, maxStep)}
            value={step}
            onChange={(e) => onScrub(parseInt(e.target.value, 10))}
            className="w-full accent-sky-600"
          />
          <span className="w-20 text-right font-mono text-xs text-slate-600">
            {step}/{maxStep}
          </span>
        </div>
      )}
    </div>
  )
}
