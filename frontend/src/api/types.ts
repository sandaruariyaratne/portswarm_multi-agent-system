export interface WeatherSnapshot {
  wind_kmh: number
  storm: boolean
}

export interface BerthSnapshot {
  id: string
  x: number
  length_m: number
  ship_id: string | null
}

export interface ShipSnapshot {
  id: string
  class: 'mainline' | 'feeder' | string
  state: 'at_sea' | 'anchorage' | 'berthing' | 'berthed' | 'departing' | 'departed' | string
  berth_id: string | null
  moves_total: number
  moves_left: number
  eta_step: number
  deadline_step: number
  late: boolean
  at_risk: boolean
  priority: number
  slot_start: number | null
  slot_finish: number | null
}

export interface CraneSnapshot {
  id: string
  position: number
  berth_id: string | null
  status: 'idle' | 'moving' | 'working' | 'waiting_for_truck' | 'failed' | 'stopped_weather' | string
  active_ship_id: string | null
}

export interface TruckSnapshot {
  id: string
  state: 'idle' | 'to_pickup' | 'waiting_at_crane' | 'loaded' | 'unloading' | 'returning' | 'joining' | 'leaving' | string
  x: number
  job_id: string | null
  speed_factor: number
  loaded: boolean
  target_x: number
}

export interface BlackboardJobSnapshot {
  job_id: string
  crane_id: string
  posted_step: number
  stale: boolean
  claimed_by: string | null
  drop_block: string
}

export interface BlackboardEventSnapshot {
  type: 'post' | 'claim' | 'complete' | 'stale' | string
  job_id: string
  crane_id: string
  truck_id: string | null
  step: number
}

export interface BlackboardSnapshot {
  open: BlackboardJobSnapshot[]
  events: BlackboardEventSnapshot[]
}

export interface RoadSegmentSnapshot {
  from: number
  to: number
  density: number
}

export interface RoadSnapshot {
  active_trucks: number
  capacity: number
  congestion: number
  segments: RoadSegmentSnapshot[]
}

export interface YardSnapshot {
  block: string
  x: number
  fill: number
  capacity: number
}

export interface MessageSnapshot {
  id: string
  step: number
  performative: string
  sender: string
  receiver: string
  summary: string
  channel: string
  kind?: string
}

export interface EventSnapshot {
  type: string
  target: string
  meta?: Record<string, unknown>
}

export interface DecisionSnapshot {
  agent: string
  type: string
  step: number
  options: Record<string, unknown>[]
  chosen: unknown
  reason: string
}

export interface CaptionSnapshot {
  id: string
  step: number
  concept: string
  concept_label: string
  agents: string[]
  text: string
}

export interface MetricsSnapshot {
  avg_wait_hours: number
  berth_utilisation: number
  throughput_moves_per_hour: number
  deadline_misses: number
  swap_count: number
  crane_rebalance_count: number
  road_congestion: number
}

export interface StepSnapshot {
  step: number
  sim_time: string
  strategy: 'mas' | 'fcfs' | string
  scenario: string
  weather: WeatherSnapshot
  berths: BerthSnapshot[]
  ships: ShipSnapshot[]
  cranes: CraneSnapshot[]
  trucks: TruckSnapshot[]
  blackboard: BlackboardSnapshot
  road: RoadSnapshot
  yard: YardSnapshot[]
  messages: MessageSnapshot[]
  events: EventSnapshot[]
  decisions: DecisionSnapshot[]
  captions: CaptionSnapshot[]
  metrics: MetricsSnapshot
}

export interface AgentDetail {
  id: string
  role: string
  agent_type: string
  goal: string
  suspended: boolean
  beliefs: Record<string, unknown>
  inbox: Record<string, unknown>[]
  outbox: Record<string, unknown>[]
  decisions: DecisionSnapshot[]
}

export interface StoryChapter {
  id: string
  title: string
  concept: string
  start_step: number
  end_step: number
  focus_agents: string[]
  explanation: string
  action: 'play' | 'comparison'
}

export interface ReplayPayload {
  name: string
  scenario: string
  strategy: string
  seed: number
  steps: number
  story_chapters: StoryChapter[]
  snapshots: StepSnapshot[]
  agent_details: Record<string, AgentDetail>
}

export interface ScenarioInfo {
  name: string
  description: string
}

export interface ReplaySummary {
  name: string
  scenario: string
  strategy: string
  seed: number
  size_kb: number
}
