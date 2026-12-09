import React, { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ErrorBar,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { fetchReplay, fetchResults } from '../../api/client'
import type { ReplayPayload, ReplaySummary } from '../../api/types'
import { PortMap } from '../PortMap/PortMap'
import { EmergenceView } from './EmergenceView'
import { ScalingView } from './ScalingView'

interface ComparisonViewProps {
  replays: ReplaySummary[]
  reducedMotion: boolean
  extraPhase2Tabs?: React.ReactNode
}

export const ComparisonView: React.FC<ComparisonViewProps> = ({
  replays,
  reducedMotion,
  extraPhase2Tabs,
}) => {
  const [results, setResults] = useState<Record<string, unknown>>({})
  const [masReplay, setMasReplay] = useState<ReplayPayload | null>(null)
  const [fcfsReplay, setFcfsReplay] = useState<ReplayPayload | null>(null)
  const [splitStep, setSplitStep] = useState(0)
  const [playingSplit, setPlayingSplit] = useState(false)

  useEffect(() => {
    fetchResults().then((d) => setResults(d.experiments || {}))
  }, [])

  useEffect(() => {
    // Pick a scenario + seed recorded for BOTH strategies, so the split view is a fair pair
    const pair = replays
      .filter((r) => r.strategy === 'mas')
      .map((mas) => ({
        mas,
        fcfs: replays.find(
          (r) => r.strategy === 'fcfs' && r.scenario === mas.scenario && r.seed === mas.seed
        ),
      }))
      .find((p) => p.fcfs !== undefined)
    if (!pair || !pair.fcfs) return
    fetchReplay(pair.mas.name).then(setMasReplay)
    fetchReplay(pair.fcfs.name).then(setFcfsReplay)
  }, [replays])

  useEffect(() => {
    if (!playingSplit || !masReplay || !fcfsReplay) return
    const maxLen = Math.min(masReplay.snapshots.length, fcfsReplay.snapshots.length) - 1
    const id = window.setInterval(() => {
      setSplitStep((prev) => (prev >= maxLen ? 0 : prev + 1))
    }, 220)
    return () => window.clearInterval(id)
  }, [playingSplit, masReplay, fcfsReplay])

  type Stat = { mean: number; ci_low: number; ci_high: number }
  type MetricEntry = { mas?: Stat; fcfs?: Stat; p_value?: number }
  const CHART_METRICS: { key: string; label: string; scale: number; better: 'lower' | 'higher' }[] = [
    { key: 'avg_wait_hours', label: 'Avg wait (h)', scale: 1, better: 'lower' },
    { key: 'deadline_miss_rate', label: 'Deadline misses (%)', scale: 100, better: 'lower' },
    { key: 'throughput_moves_per_hour', label: 'Throughput (moves/h)', scale: 1, better: 'higher' },
    { key: 'recovery_steps', label: 'Recovery (steps)', scale: 1, better: 'lower' },
  ]
  const comparisonCharts = ['e1_normal', 'e2_crane_failure', 'e3_storm_butterfly']
    .map((key) => {
      const exp = results[key] as { metrics?: Record<string, MetricEntry> } | undefined
      if (!exp?.metrics) return null
      const panels = CHART_METRICS.filter((m) => {
        const e = exp.metrics?.[m.key]
        // Recovery only matters where there is a disruption
        return e?.mas && e?.fcfs && !(m.key === 'recovery_steps' && key === 'e1_normal')
      }).map((m) => {
        const e = exp.metrics![m.key]
        const row = (name: string, st: Stat, fill: string) => ({
          name,
          value: Number((st.mean * m.scale).toFixed(2)),
          err: [
            Math.max(0, (st.mean - st.ci_low) * m.scale),
            Math.max(0, (st.ci_high - st.mean) * m.scale),
          ],
          fill,
        })
        return {
          ...m,
          p: e.p_value,
          rows: [row('MAS', e.mas!, '#0284c7'), row('FCFS', e.fcfs!, '#64748b')],
        }
      })
      return { key, panels }
    })
    .filter((x): x is NonNullable<typeof x> => x !== null)

  const butterflyData = (results.e3_butterfly as { divergence_curve?: Record<string, number>[] } | undefined)
    ?.divergence_curve
  const e4Metrics = (results.e4_emergence as { metrics?: Record<string, unknown> } | undefined)?.metrics
  const e5Rows = (results.e5_truck_scaling as { rows?: any[] } | undefined)?.rows || []

  const masSnap = masReplay?.snapshots[splitStep]
  const fcfsSnap = fcfsReplay?.snapshots[splitStep]
  const maxSplit = Math.max(
    1,
    Math.min(masReplay?.snapshots.length ?? 1, fcfsReplay?.snapshots.length ?? 1) - 1
  )

  return (
    <div className="space-y-5">
      {/* Side-by-side MAS vs FCFS replay */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              MAS vs. Centralised FCFS Split Replay
            </h3>
            <p className="text-xs text-slate-500">
              Identical ships, seed, and disruptions — only the coordination strategy differs.
            </p>
          </div>
          {masReplay && fcfsReplay && (
            <div className="flex items-center gap-2">
              <button
                onClick={() => setPlayingSplit((p) => !p)}
                className="rounded-lg bg-sky-600 px-3 py-1 text-xs font-semibold text-white"
              >
                {playingSplit ? 'Pause' : 'Play Both'}
              </button>
              <input
                type="range"
                min={0}
                max={maxSplit}
                value={splitStep}
                onChange={(e) => setSplitStep(parseInt(e.target.value, 10))}
                className="w-40 accent-sky-600"
              />
              <span className="font-mono text-xs text-slate-600">step {splitStep}</span>
            </div>
          )}
        </div>

        {masSnap && fcfsSnap ? (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div>
              <div className="mb-1.5 flex justify-between text-xs font-semibold text-sky-700">
                <span>PortSwarm (MAS)</span>
                <span>
                  Wait: {masSnap.metrics.avg_wait_hours}h · Rebalances:{' '}
                  {masSnap.metrics.crane_rebalance_count}
                </span>
              </div>
              <PortMap
                snapshot={masSnap}
                selectedAgentId={null}
                hoveredAgents={new Set()}
                focusedAgents={null}
                showFlights={true}
                reducedMotion={reducedMotion}
                stepDurationSec={0.22}
                onSelectAgent={() => {}}
              />
            </div>
            <div>
              <div className="mb-1.5 flex justify-between text-xs font-semibold text-slate-700">
                <span>Centralised FCFS Baseline</span>
                <span>
                  Wait: {fcfsSnap.metrics.avg_wait_hours}h · Rebalances: 0
                </span>
              </div>
              <PortMap
                snapshot={fcfsSnap}
                selectedAgentId={null}
                hoveredAgents={new Set()}
                focusedAgents={null}
                showFlights={false}
                reducedMotion={reducedMotion}
                stepDurationSec={0.22}
                onSelectAgent={() => {}}
              />
            </div>
          </div>
        ) : (
          <div className="py-6 text-center text-xs text-slate-400">
            Record paired MAS and FCFS replays in runs/ to view the live split-screen playback.
          </div>
        )}
      </div>

      {/* E1-E3: one small chart per metric, with 95% confidence intervals */}
      {comparisonCharts.map((ch) => (
        <div key={ch.key} className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-bold uppercase text-slate-800">{ch.key.replace(/_/g, ' ')}</span>
            <span className="text-[11px] text-slate-500">
              Mean of all seeds · whiskers = 95% CI · p = Mann–Whitney U
            </span>
          </div>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {ch.panels.map((panel) => (
              <div key={panel.key} className="rounded-lg bg-slate-50 p-2">
                <div className="flex items-baseline justify-between text-[11px]">
                  <span className="font-semibold text-slate-700">{panel.label}</span>
                  {panel.p !== undefined && (
                    <span className={panel.p < 0.05 ? 'font-semibold text-emerald-700' : 'text-slate-500'}>
                      p={panel.p < 0.001 ? '<0.001' : panel.p.toFixed(3)}
                    </span>
                  )}
                </div>
                <div className="text-[10px] text-slate-400">{panel.better} is better</div>
                <div className="h-36">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={panel.rows} margin={{ top: 14, right: 4, left: -18, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip formatter={(v: number) => v.toFixed(2)} />
                      <Bar dataKey="value" radius={[4, 4, 0, 0]} isAnimationActive={!reducedMotion}>
                        {panel.rows.map((r) => (
                          <Cell key={r.name} fill={r.fill} />
                        ))}
                        <ErrorBar dataKey="err" width={6} strokeWidth={1.5} stroke="#0f172a" />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}

      {/* Butterfly Effect divergence curve */}
      {butterflyData && butterflyData.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="mb-2 text-xs font-bold uppercase text-slate-800">
            E3 Butterfly Effect — Cumulative Wait-Time Divergence (Storm vs. No-Storm)
          </h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={butterflyData.filter((_, idx) => idx % 8 === 0)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="step" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="cumulative_divergence"
                  stroke="#4f46e5"
                  strokeWidth={2}
                  dot={false}
                  name="Cumulative Divergence (h)"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <EmergenceView metrics={e4Metrics as any} />
      <ScalingView rows={e5Rows} />
      {extraPhase2Tabs}
    </div>
  )
}
