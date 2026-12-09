import React, { useEffect, useMemo, useState } from 'react'
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation } from 'd3-force'
import type { MessageSnapshot } from '../api/types'

interface InteractionGraphProps {
  messages: MessageSnapshot[]
  activeStep: number
  onSelectAgent: (id: string) => void
}

interface GraphNode {
  id: string
  group: string
  x: number
  y: number
}

interface GraphEdge {
  source: string
  target: string
  count: number
  isBlackboard: boolean
}

function nodeColor(id: string): string {
  if (id === 'blackboard') return '#0284c7'
  if (id === 'port-authority') return '#9333ea'
  if (id.startsWith('berth')) return '#0d9488'
  if (id.startsWith('crane')) return '#eab308'
  if (id.startsWith('truck')) return '#ea580c'
  return '#2563eb'
}

export const InteractionGraph: React.FC<InteractionGraphProps> = ({
  messages,
  activeStep,
  onSelectAgent,
}) => {
  const width = 620
  const height = 340

  // The Port Authority talks to everyone (registration, weather, departures), which
  // turns the graph into one big star. Hide that admin traffic unless asked for.
  const [showAuthority, setShowAuthority] = useState(false)

  const { nodes, edges, recentSenders, hiddenAuthority } = useMemo(() => {
    const edgeMap = new Map<string, GraphEdge>()
    const nodeIds = new Set<string>()
    const recent = new Set<string>()
    let hidden = 0

    messages.forEach((m) => {
      const isBb = m.channel === 'blackboard'
      const src = m.sender
      const dst = isBb ? 'blackboard' : m.receiver
      if (!src || !dst || dst === 'broadcast') return
      if (!showAuthority && (src === 'port-authority' || dst === 'port-authority')) {
        hidden += 1
        return
      }
      nodeIds.add(src)
      nodeIds.add(dst)
      if (m.step === activeStep) recent.add(src)

      const key = `${src}__${dst}__${isBb ? 'bb' : 'acl'}`
      const existing = edgeMap.get(key)
      if (existing) {
        existing.count += 1
      } else {
        edgeMap.set(key, { source: src, target: dst, count: 1, isBlackboard: isBb })
      }
    })

    const topEdges = Array.from(edgeMap.values())
      .sort((a, b) => b.count - a.count)
      .slice(0, 70)
    const activeNodeIds = new Set<string>()
    topEdges.forEach((e) => {
      activeNodeIds.add(e.source)
      activeNodeIds.add(e.target)
    })

    const nodeList: GraphNode[] = Array.from(activeNodeIds).map((id, idx) => ({
      id,
      group: id.split('-')[0],
      x: width / 2 + Math.cos(idx) * 80,
      y: height / 2 + Math.sin(idx) * 80,
    }))

    return { nodes: nodeList, edges: topEdges, recentSenders: recent, hiddenAuthority: hidden }
  }, [messages, activeStep, showAuthority])

  const [layout, setLayout] = useState<{ nodes: GraphNode[]; edges: { s: GraphNode; t: GraphNode; count: number; isBlackboard: boolean }[] }>({
    nodes: [],
    edges: [],
  })

  useEffect(() => {
    if (nodes.length === 0) {
      setLayout({ nodes: [], edges: [] })
      return
    }
    const simNodes = nodes.map((n) => ({ ...n }))
    const simLinks = edges.map((e) => ({ ...e }))
    const sim = forceSimulation(simNodes)
      .force(
        'link',
        forceLink<GraphNode, (typeof simLinks)[number]>(simLinks)
          .id((d) => d.id)
          .distance(75)
      )
      .force('charge', forceManyBody().strength(-160))
      .force('center', forceCenter(width / 2, height / 2))
      .force('collide', forceCollide(22))
      .stop()

    for (let i = 0; i < 120; i++) sim.tick()

    // Scale the finished layout so every node sits inside the frame
    const pad = 28
    const xs = simNodes.map((n) => n.x)
    const ys = simNodes.map((n) => n.y)
    const minX = Math.min(...xs)
    const maxX = Math.max(...xs)
    const minY = Math.min(...ys)
    const maxY = Math.max(...ys)
    const scale = Math.min(
      1.4,
      (width - 2 * pad) / Math.max(1, maxX - minX),
      (height - 2 * pad) / Math.max(1, maxY - minY)
    )
    const offX = (width - (maxX - minX) * scale) / 2
    const offY = (height - (maxY - minY) * scale) / 2
    simNodes.forEach((n) => {
      n.x = offX + (n.x - minX) * scale
      n.y = offY + (n.y - minY) * scale
    })

    const byId = new Map(simNodes.map((n) => [n.id, n]))
    const resolvedEdges = edges
      .map((e) => {
        const s = byId.get(e.source)
        const t = byId.get(e.target)
        return s && t ? { s, t, count: e.count, isBlackboard: e.isBlackboard } : null
      })
      .filter((x): x is NonNullable<typeof x> => x !== null)

    setLayout({ nodes: simNodes, edges: resolvedEdges })
  }, [nodes, edges])

  if (layout.nodes.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-xl border border-slate-200 bg-white text-sm text-slate-400">
        No agent interactions recorded yet. Step or Play the MAS simulation.
      </div>
    )
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
      <div className="mb-2 flex items-center justify-between text-xs text-slate-600">
        <span className="font-semibold text-slate-800">
          Agent Interaction Graph ({layout.nodes.length} nodes, {layout.edges.length} links)
        </span>
        <span className="flex items-center gap-3">
          <span>Solid = ACL message · Dashed = Blackboard (indirect)</span>
          <button
            onClick={() => setShowAuthority((v) => !v)}
            className="rounded-md border border-slate-200 px-2 py-0.5 text-[11px] font-semibold text-slate-600 hover:bg-slate-50"
          >
            {showAuthority ? 'Hide' : 'Show'} Port Authority admin
            {!showAuthority && hiddenAuthority > 0 ? ` (${hiddenAuthority})` : ''}
          </button>
        </span>
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full rounded-lg bg-slate-50">
        {layout.edges.map((e, idx) => (
          <line
            key={idx}
            x1={e.s.x}
            y1={e.s.y}
            x2={e.t.x}
            y2={e.t.y}
            stroke={e.isBlackboard ? '#0284c7' : '#94a3b8'}
            strokeOpacity={0.55}
            strokeWidth={Math.min(5, 1 + Math.log2(e.count + 1))}
            strokeDasharray={e.isBlackboard ? '5 4' : undefined}
          />
        ))}
        {layout.nodes.map((n) => {
          const isPulse = recentSenders.has(n.id)
          const isBb = n.id === 'blackboard'
          return (
            <g
              key={n.id}
              transform={`translate(${n.x}, ${n.y})`}
              onClick={() => !isBb && onSelectAgent(n.id)}
              className="cursor-pointer"
            >
              {isBb ? (
                <rect
                  x={-11}
                  y={-11}
                  width={22}
                  height={22}
                  rx={4}
                  fill={nodeColor(n.id)}
                  stroke="#ffffff"
                  strokeWidth={2}
                />
              ) : (
                <circle
                  r={isPulse ? 12 : 9}
                  fill={nodeColor(n.id)}
                  stroke={isPulse ? '#0f172a' : '#ffffff'}
                  strokeWidth={2}
                />
              )}
              <text
                y={19}
                textAnchor="middle"
                fontSize={9}
                fontWeight={600}
                fill="#334155"
              >
                {n.id}
              </text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}
