import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Activity, Anchor, GitCompare, Network, Presentation, Radio } from 'lucide-react'
import {
  fetchReplay,
  fetchReplays,
  fetchScenarios,
  getLiveWsUrl,
} from './api/client'
import type {
  AgentDetail,
  CaptionSnapshot,
  MessageSnapshot,
  ReplayPayload,
  ReplaySummary,
  ScenarioInfo,
  StepSnapshot,
} from './api/types'
import { BerthGantt } from './components/BerthGantt'
import { BlackboardPanel } from './components/BlackboardPanel'
import { ComparisonView } from './components/Comparison/ComparisonView'
import { ControlBar } from './components/ControlBar'
import { AgentInspector } from './components/Explain/AgentInspector'
import { EventCaptions } from './components/Explain/EventCaptions'
import { FocusMode } from './components/Explain/FocusMode'
import { Legend } from './components/Explain/Legend'
import { StoryMode } from './components/Explain/StoryMode'
import { FleetControl } from './components/FleetControl'
import { InteractionGraph } from './components/InteractionGraph'
import { MessageLog } from './components/MessageLog'
import { MetricCards } from './components/MetricCards'
import { PortMap } from './components/PortMap/PortMap'

const EMPTY_SNAPSHOT: StepSnapshot = {
  step: 0,
  sim_time: 'Day 1 00:00',
  strategy: 'mas',
  scenario: 'e1_normal',
  weather: { wind_kmh: 15, storm: false },
  berths: [],
  ships: [],
  cranes: [],
  trucks: [],
  blackboard: { open: [], events: [] },
  road: { active_trucks: 0, capacity: 20, congestion: 0, segments: [] },
  yard: [],
  messages: [],
  events: [],
  decisions: [],
  captions: [],
  metrics: {
    avg_wait_hours: 0,
    berth_utilisation: 0,
    throughput_moves_per_hour: 0,
    deadline_misses: 0,
    swap_count: 0,
    crane_rebalance_count: 0,
    road_congestion: 0,
  },
}

type TabKey = 'map' | 'graph' | 'gantt' | 'compare'

export function App() {
  const [mode, setMode] = useState<'live' | 'replay'>('live')
  const [activeTab, setActiveTab] = useState<TabKey>('map')
  const [snapshot, setSnapshot] = useState<StepSnapshot>(EMPTY_SNAPSHOT)
  const [history, setHistory] = useState<StepSnapshot[]>([])
  const [allMessages, setAllMessages] = useState<MessageSnapshot[]>([])
  const [allCaptions, setAllCaptions] = useState<CaptionSnapshot[]>([])
  const [activeCaption, setActiveCaption] = useState<CaptionSnapshot | null>(null)

  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(4)
  const [strategy, setStrategy] = useState('mas')
  const [scenario, setScenario] = useState('e1_normal')
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([])
  const [replays, setReplays] = useState<ReplaySummary[]>([])
  const [selectedReplayName, setSelectedReplayName] = useState('')
  const [replayPayload, setReplayPayload] = useState<ReplayPayload | null>(null)
  const [replayIdx, setReplayIdx] = useState(0)

  const [showFlights, setShowFlights] = useState(true)
  const [demoMode, setDemoMode] = useState(true)
  const [autoFocus, setAutoFocus] = useState(true)
  const [manualFocusAgents, setManualFocusAgents] = useState<string[]>([])
  const [hoveredAgents, setHoveredAgents] = useState<string[]>([])
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null)
  const [agentDetail, setAgentDetail] = useState<AgentDetail | null>(null)
  const [storyActive, setStoryActive] = useState(false)
  const [storyChapterIdx, setStoryChapterIdx] = useState(0)
  const [sideTab, setSideTab] = useState<'messages' | 'blackboard'>('messages')

  const [reducedMotion] = useState(() =>
    typeof window !== 'undefined'
      ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
      : false
  )

  const wsRef = useRef<WebSocket | null>(null)
  const captionTimerRef = useRef<number | null>(null)
  // Last live step whose messages were added; the server re-sends the current
  // snapshot after commands (pause, speed, inject), which must not be added twice.
  const lastLiveStepRef = useRef<number>(-1)

  useEffect(() => {
    fetchScenarios().then(setScenarios)
    fetchReplays().then((list) => {
      setReplays(list)
      if (list.length > 0) setSelectedReplayName(list[0].name)
    })
  }, [])

  // Live WebSocket connection
  useEffect(() => {
    if (mode !== 'live') return
    const ws = new WebSocket(getLiveWsUrl())
    wsRef.current = ws

    ws.onmessage = (evt) => {
      const msg = JSON.parse(evt.data)
      if (msg.type === 'snapshot') {
        const snap: StepSnapshot = msg.data
        setSnapshot(snap)
        setStrategy(snap.strategy)
        setScenario(snap.scenario)
        if (snap.step === 0 || snap.step < lastLiveStepRef.current) {
          // New run (reset, scenario or strategy change)
          lastLiveStepRef.current = snap.step
          setHistory([snap])
          setAllMessages([])
          setAllCaptions([])
          setActiveCaption(null)
        } else if (snap.step === lastLiveStepRef.current) {
          // Same step re-sent after a command: refresh the view only
        } else {
          lastLiveStepRef.current = snap.step
          setHistory((prev) => [...prev.slice(-600), snap])
          if (snap.messages.length > 0) {
            setAllMessages((prev) => [...snap.messages.slice().reverse(), ...prev].slice(0, 400))
          }
          if (snap.captions.length > 0) {
            const latest = snap.captions[snap.captions.length - 1]
            setAllCaptions((prev) => [...snap.captions.slice().reverse(), ...prev].slice(0, 120))
            setActiveCaption(latest)
            if (captionTimerRef.current) window.clearTimeout(captionTimerRef.current)
            captionTimerRef.current = window.setTimeout(() => setActiveCaption(null), 5000)

            // Demo auto-slow when a key MAS episode triggers
            if (demoMode && ws.readyState === WebSocket.OPEN && speed > 0.25) {
              ws.send(JSON.stringify({ cmd: 'set_speed', steps_per_second: Math.max(0.05, speed * 0.25) }))
              window.setTimeout(() => {
                if (ws.readyState === WebSocket.OPEN) {
                  ws.send(JSON.stringify({ cmd: 'set_speed', steps_per_second: speed }))
                }
              }, 2200)
            }
          }
        }
      } else if (msg.type === 'agent_detail') {
        setAgentDetail(msg.data)
      }
    }

    return () => {
      ws.close()
      wsRef.current = null
    }
  }, [mode])

  // Replay loader
  const openReplay = useCallback(async (name: string) => {
    const data = await fetchReplay(name)
    if (!data || data.snapshots.length === 0) return
    setReplayPayload(data)
    setReplayIdx(0)
    setPlaying(false)
    setSnapshot(data.snapshots[0])
    setHistory([data.snapshots[0]])
    setAllMessages([])
    setAllCaptions([])
    setActiveCaption(null)
    setMode('replay')
  }, [])

  // Replay playback loop
  useEffect(() => {
    if (mode !== 'replay' || !playing || !replayPayload) return
    const ms = Math.max(40, 1000 / Math.max(0.05, speed))
    const timer = window.setInterval(() => {
      setReplayIdx((prev) => {
        const next = prev + 1
        if (next >= replayPayload.snapshots.length) {
          setPlaying(false)
          return prev
        }
        if (storyActive && replayPayload.story_chapters[storyChapterIdx]) {
          const ch = replayPayload.story_chapters[storyChapterIdx]
          if (next >= ch.end_step) {
            setPlaying(false)
          }
        }
        return next
      })
    }, ms)
    return () => window.clearInterval(timer)
  }, [mode, playing, speed, replayPayload, storyActive, storyChapterIdx])

  // Sync replay index -> snapshot & accumulated logs
  useEffect(() => {
    if (mode !== 'replay' || !replayPayload) return
    const snap = replayPayload.snapshots[replayIdx]
    if (!snap) return
    setSnapshot(snap)
    const slice = replayPayload.snapshots.slice(0, replayIdx + 1)
    setHistory(slice)
    setAllMessages(slice.flatMap((s) => s.messages).reverse().slice(0, 400))
    const caps = slice.flatMap((s) => s.captions).reverse()
    setAllCaptions(caps)
    setActiveCaption(snap.captions[0] ?? null)
  }, [mode, replayIdx, replayPayload])

  const sendWs = useCallback((payload: Record<string, unknown>) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload))
    }
  }, [])

  const handleTogglePlay = () => {
    const next = !playing
    setPlaying(next)
    if (mode === 'live') sendWs({ cmd: next ? 'play' : 'pause' })
  }

  const handleStep = () => {
    setPlaying(false)
    if (mode === 'live') {
      sendWs({ cmd: 'step' })
    } else if (replayPayload) {
      setReplayIdx((i) => Math.min(replayPayload.snapshots.length - 1, i + 1))
    }
  }

  const handleReset = () => {
    setPlaying(false)
    if (mode === 'live') {
      sendWs({ cmd: 'reset' })
    } else {
      setReplayIdx(0)
    }
  }

  const handleSelectAgent = (id: string) => {
    setSelectedAgentId(id)
    setManualFocusAgents([id])
    if (mode === 'live') {
      sendWs({ cmd: 'inspect', agent_id: id })
    } else if (replayPayload?.agent_details?.[id]) {
      setAgentDetail(replayPayload.agent_details[id])
    }
  }

  const handleSelectCaption = (cap: CaptionSnapshot) => {
    setManualFocusAgents(cap.agents)
    setActiveCaption(cap)
    if (mode === 'replay' && replayPayload) {
      const idx = replayPayload.snapshots.findIndex((s) => s.step >= cap.step)
      if (idx >= 0) setReplayIdx(idx)
    }
  }

  const startStoryChapter = (idx: number) => {
    if (!replayPayload?.story_chapters?.length) return
    const clamped = Math.max(0, Math.min(replayPayload.story_chapters.length - 1, idx))
    const ch = replayPayload.story_chapters[clamped]
    setStoryChapterIdx(clamped)
    setManualFocusAgents(ch.focus_agents)
    if (ch.action === 'comparison') {
      setPlaying(false)
      setActiveTab('compare')
    } else {
      setActiveTab('map')
      const snapIdx = replayPayload.snapshots.findIndex((s) => s.step >= ch.start_step)
      setReplayIdx(Math.max(0, snapIdx))
      setPlaying(true)
    }
  }

  const focusedAgents = useMemo(() => {
    if (manualFocusAgents.length > 0) return new Set(manualFocusAgents)
    if (autoFocus && activeCaption && activeCaption.agents.length > 0) {
      return new Set(activeCaption.agents)
    }
    return null
  }, [manualFocusAgents, autoFocus, activeCaption])

  const hasPhase2 = snapshot.trucks.length > 0 || snapshot.yard.length > 0

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      {/* Top header */}
      <header className="border-b border-slate-200 bg-white px-5 py-3">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-600 text-white">
              <Anchor size={19} />
            </div>
            <div>
              <h1 className="text-base font-bold leading-tight text-slate-900">PortSwarm</h1>
              <p className="text-xs text-slate-500">
                Multi-Agent Container Port Coordination (Colombo Model)
              </p>
            </div>
          </div>

          {/* Mode switch + navigation tabs */}
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex overflow-hidden rounded-lg border border-slate-200 text-xs font-semibold">
              <button
                onClick={() => {
                  setPlaying(false)
                  setStoryActive(false)
                  setMode('live')
                }}
                className={`inline-flex items-center gap-1 px-3 py-1.5 ${
                  mode === 'live' ? 'bg-slate-900 text-white' : 'bg-white text-slate-600'
                }`}
              >
                <Radio size={13} /> Live
              </button>
              <button
                onClick={() => selectedReplayName && openReplay(selectedReplayName)}
                className={`inline-flex items-center gap-1 px-3 py-1.5 ${
                  mode === 'replay' ? 'bg-slate-900 text-white' : 'bg-white text-slate-600'
                }`}
              >
                Replay
              </button>
            </div>

            {replays.length > 0 && (
              <select
                value={selectedReplayName}
                onChange={(e) => {
                  setSelectedReplayName(e.target.value)
                  openReplay(e.target.value)
                }}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700"
              >
                {replays.map((r) => (
                  <option key={r.name} value={r.name}>
                    {r.name} ({r.size_kb} KB)
                  </option>
                ))}
              </select>
            )}

            {replayPayload?.story_chapters && replayPayload.story_chapters.length > 0 && (
              <button
                onClick={() => {
                  setStoryActive(true)
                  startStoryChapter(0)
                }}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <Presentation size={14} /> Story Mode
              </button>
            )}

            <div className="ml-2 flex overflow-hidden rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs font-semibold">
              {(
                [
                  { k: 'map', label: 'Port Map', icon: Anchor },
                  { k: 'graph', label: 'Interaction Graph', icon: Network },
                  { k: 'gantt', label: 'Berth Gantt', icon: Activity },
                  { k: 'compare', label: 'MAS vs FCFS', icon: GitCompare },
                ] as const
              ).map(({ k, label, icon: Icon }) => (
                <button
                  key={k}
                  onClick={() => setActiveTab(k)}
                  className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 ${
                    activeTab === k ? 'bg-white text-sky-700 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  <Icon size={13} /> {label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </header>

      {/* Main container */}
      <main className="mx-auto max-w-[1440px] space-y-4 p-4">
        <MetricCards
          metrics={snapshot.metrics}
          history={history.map((h) => h.metrics)}
        />

        <ControlBar
          mode={mode}
          playing={playing}
          speed={speed}
          strategy={strategy}
          scenario={scenario}
          scenarios={scenarios}
          showFlights={showFlights}
          demoMode={demoMode}
          step={snapshot.step}
          maxStep={replayPayload ? replayPayload.snapshots.length - 1 : 2016}
          simTime={snapshot.sim_time}
          onTogglePlay={handleTogglePlay}
          onStep={handleStep}
          onReset={handleReset}
          onSpeedChange={(s) => {
            setSpeed(s)
            if (mode === 'live') sendWs({ cmd: 'set_speed', steps_per_second: s })
          }}
          onStrategyChange={(st) => {
            setStrategy(st)
            setPlaying(false)
            sendWs({ cmd: 'set_strategy', strategy: st })
          }}
          onScenarioChange={(sc) => {
            setScenario(sc)
            setPlaying(false)
            sendWs({ cmd: 'set_scenario', name: sc })
          }}
          onInject={(ev) => sendWs({ cmd: 'inject', event: ev })}
          onToggleFlights={() => setShowFlights((f) => !f)}
          onToggleDemoMode={() => setDemoMode((d) => !d)}
          onScrub={(idx) => {
            setPlaying(false)
            setReplayIdx(idx)
          }}
        />

        {storyActive && replayPayload?.story_chapters && (
          <StoryMode
            chapters={replayPayload.story_chapters}
            currentIndex={storyChapterIdx}
            onSelectChapter={startStoryChapter}
            onClose={() => {
              setStoryActive(false)
              setManualFocusAgents([])
            }}
          />
        )}

        {activeTab === 'map' && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <div className="space-y-3 lg:col-span-8">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <FocusMode
                  autoFocus={autoFocus}
                  activeFocusAgents={Array.from(focusedAgents || [])}
                  onToggleAutoFocus={() => setAutoFocus((a) => !a)}
                  onClearFocus={() => {
                    setManualFocusAgents([])
                    setActiveCaption(null)
                    setSelectedAgentId(null)
                  }}
                />
                <Legend hasPhase2={hasPhase2} />
              </div>

              <PortMap
                snapshot={snapshot}
                selectedAgentId={selectedAgentId}
                hoveredAgents={new Set(hoveredAgents)}
                focusedAgents={focusedAgents}
                showFlights={showFlights}
                reducedMotion={reducedMotion}
                stepDurationSec={Math.min(0.85, Math.max(0.18, 0.7 / Math.max(0.2, speed)))}
                onSelectAgent={handleSelectAgent}
              />

              {hasPhase2 && mode === 'live' && (
                <FleetControl
                  currentCount={snapshot.trucks.length}
                  throughput={snapshot.metrics.throughput_moves_per_hour}
                  onSetTrucks={(count) => sendWs({ cmd: 'set_trucks', count })}
                />
              )}

              <EventCaptions
                captions={allCaptions}
                activeCaption={activeCaption}
                onSelectCaption={handleSelectCaption}
              />
            </div>

            <div className="space-y-4 lg:col-span-4">
              {agentDetail && (
                <AgentInspector
                  detail={agentDetail}
                  onClose={() => {
                    setAgentDetail(null)
                    setSelectedAgentId(null)
                    setManualFocusAgents([])
                  }}
                />
              )}
              {hasPhase2 && (
                <div className="flex overflow-hidden rounded-lg border border-slate-200 bg-white text-xs font-semibold">
                  <button
                    onClick={() => setSideTab('messages')}
                    className={`flex-1 py-1.5 ${
                      sideTab === 'messages' ? 'bg-sky-600 text-white' : 'text-slate-600'
                    }`}
                  >
                    Messages ({allMessages.length})
                  </button>
                  <button
                    onClick={() => setSideTab('blackboard')}
                    className={`flex-1 py-1.5 ${
                      sideTab === 'blackboard' ? 'bg-sky-600 text-white' : 'text-slate-600'
                    }`}
                  >
                    Blackboard ({snapshot.blackboard.open.length})
                  </button>
                </div>
              )}
              {(!hasPhase2 || sideTab === 'messages') ? (
                <MessageLog
                  messages={allMessages}
                  onHoverAgents={setHoveredAgents}
                  onSelectAgent={handleSelectAgent}
                />
              ) : (
                <BlackboardPanel
                  blackboard={snapshot.blackboard}
                  currentStep={snapshot.step}
                  onHoverAgents={setHoveredAgents}
                />
              )}
            </div>
          </div>
        )}

        {activeTab === 'graph' && (
          <InteractionGraph
            messages={allMessages}
            activeStep={snapshot.step}
            onSelectAgent={handleSelectAgent}
          />
        )}

        {activeTab === 'gantt' && (
          <BerthGantt
            history={history}
            currentStep={snapshot.step}
            onSelectStep={(st) => {
              if (mode === 'replay' && replayPayload) {
                const idx = replayPayload.snapshots.findIndex((s) => s.step >= st)
                if (idx >= 0) setReplayIdx(idx)
              }
            }}
            onSelectAgent={handleSelectAgent}
          />
        )}

        {activeTab === 'compare' && (
          <ComparisonView replays={replays} reducedMotion={reducedMotion} />
        )}
      </main>
    </div>
  )
}

export default App
