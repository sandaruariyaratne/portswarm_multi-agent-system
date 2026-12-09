import React from 'react'
import type { BerthSnapshot } from '../../api/types'
import { THEME } from '../../theme'

interface QuayProps {
  width: number
  quayY: number
  quayHeight: number
  berths: BerthSnapshot[]
  berthPositions: Record<string, { x: number; width: number }>
  selectedAgentId: string | null
  focusedAgents: Set<string> | null
  onSelectAgent: (id: string) => void
}

export const Quay: React.FC<QuayProps> = ({
  width,
  quayY,
  quayHeight,
  berths,
  berthPositions,
  selectedAgentId,
  focusedAgents,
  onSelectAgent,
}) => {
  return (
    <g>
      {/* Concrete quay deck */}
      <rect x={0} y={quayY} width={width} height={quayHeight} fill={THEME.colors.quayConcrete} />
      {/* Quay wall edge */}
      <rect x={0} y={quayY} width={width} height={6} fill={THEME.colors.quayEdge} />
      {/* Crane rail tracks */}
      <line x1={260} y1={quayY + 14} x2={width - 20} y2={quayY + 14} stroke={THEME.colors.railSteel} strokeWidth={2.5} />
      <line x1={260} y1={quayY + 26} x2={width - 20} y2={quayY + 26} stroke={THEME.colors.railSteel} strokeWidth={2.5} />

      {/* Port Authority Tower on left end of quay */}
      <g
        transform={`translate(48, ${quayY + 14})`}
        onClick={() => onSelectAgent('port-authority')}
        className="cursor-pointer"
        opacity={focusedAgents && !focusedAgents.has('port-authority') ? 0.3 : 1}
      >
        <rect
          x={0}
          y={12}
          width={56}
          height={42}
          rx={5}
          fill="#f8fafc"
          stroke={selectedAgentId === 'port-authority' ? THEME.colors.accent : '#475569'}
          strokeWidth={selectedAgentId === 'port-authority' ? 2.5 : 1.5}
        />
        <rect x={8} y={2} width={40} height={14} rx={3} fill="#0284c7" />
        <rect x={13} y={6} width={30} height={6} rx={1} fill="#bae6fd" />
        <line x1={28} y1={-8} x2={28} y2={2} stroke="#334155" strokeWidth={2} />
        <circle cx={28} cy={-9} r={2.5} fill="#ef4444" />
        <text x={28} y={38} textAnchor="middle" fontSize={9.5} fontWeight={700} fill="#0f172a">
          PORT AUTH
        </text>
      </g>

      {/* Berth markings along the quay */}
      {berths.map((berth) => {
        const pos = berthPositions[berth.id]
        if (!pos) return null
        const dimmed = focusedAgents && !focusedAgents.has(berth.id)
        const isSelected = selectedAgentId === berth.id
        return (
          <g
            key={berth.id}
            transform={`translate(${pos.x}, ${quayY})`}
            onClick={() => onSelectAgent(berth.id)}
            className="cursor-pointer"
            opacity={dimmed ? 0.3 : 1}
          >
            {/* Bollard markers */}
            <rect
              x={4}
              y={3}
              width={pos.width - 8}
              height={32}
              rx={4}
              fill="rgba(255,255,255,0.28)"
              stroke={isSelected ? THEME.colors.accent : '#94a3b8'}
              strokeWidth={isSelected ? 2 : 1}
              strokeDasharray="4 3"
            />
            {[0.15, 0.5, 0.85].map((f, i) => (
              <circle key={i} cx={pos.width * f} cy={6} r={3} fill="#334155" />
            ))}
            <text
              x={pos.width / 2}
              y={66}
              textAnchor="middle"
              fontSize={11}
              fontWeight={700}
              fill="#1e293b"
            >
              {berth.id.toUpperCase()} ({Math.round(berth.length_m)}m)
            </text>
          </g>
        )
      })}
    </g>
  )
}
