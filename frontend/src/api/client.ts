import type { ReplayPayload, ReplaySummary, ScenarioInfo } from './types'

export async function fetchScenarios(): Promise<ScenarioInfo[]> {
  const res = await fetch('/api/scenarios')
  if (!res.ok) return []
  return res.json()
}

export async function fetchReplays(): Promise<ReplaySummary[]> {
  const res = await fetch('/api/replays')
  if (!res.ok) return []
  return res.json()
}

export async function fetchReplay(name: string): Promise<ReplayPayload | null> {
  const res = await fetch(`/api/replays/${encodeURIComponent(name)}`)
  if (!res.ok) return null
  return res.json()
}

export async function fetchResults(): Promise<{ experiments: Record<string, unknown> }> {
  const res = await fetch('/api/results')
  if (!res.ok) return { experiments: {} }
  return res.json()
}

export function getLiveWsUrl(): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}/ws/live`
}
