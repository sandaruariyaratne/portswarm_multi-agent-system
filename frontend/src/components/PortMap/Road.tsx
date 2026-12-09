import React from 'react'
import type { RoadSnapshot } from '../../api/types'
import { THEME } from '../../theme'

interface RoadProps {
  width: number
  y: number
  road: RoadSnapshot
}

function densityColor(density: number): string {
  if (density >= 0.75) return THEME.colors.roadJammed
  if (density >= 0.45) return THEME.colors.roadModerate
  return THEME.colors.roadFree
}

export const Road: React.FC<RoadProps> = ({ width, y, road }) => {
  const startX = 270
  const roadWidth = width - startX - 24

  return (
    <g>
      {/* Road base */}
      <rect x={startX} y={y} width={roadWidth} height={42} rx={4} fill="#334155" />

      {/* Congestion-tinted road segments */}
      {road.segments.map((seg, idx) => {
        const sx = startX + seg.from * roadWidth
        const sw = (seg.to - seg.from) * roadWidth
        return (
          <rect
            key={idx}
            x={sx}
            y={y + 2}
            width={sw}
            height={38}
            fill={densityColor(seg.density)}
            fillOpacity={0.38}
          />
        )
      })}

      {/* Lane divider */}
      <line
        x1={startX + 8}
        y1={y + 21}
        x2={startX + roadWidth - 8}
        y2={y + 21}
        stroke="#e2e8f0"
        strokeWidth={1.5}
        strokeDasharray="10 8"
        strokeOpacity={0.7}
      />

      {/* Gate entrance on left */}
      <rect x={startX - 18} y={y + 6} width={18} height={30} rx={3} fill="#0f172a" />
      <text x={startX - 9} y={y + 24} textAnchor="middle" fontSize={7.5} fontWeight={700} fill="#38bdf8">
        GATE
      </text>

      {/* Congestion gauge badge */}
      <g transform={`translate(${width - 135}, ${y - 16})`}>
        <rect x={0} y={0} width={112} height={16} rx={8} fill="#0f172a" fillOpacity={0.85} />
        <text x={56} y={11} textAnchor="middle" fontSize={8.5} fontWeight={600} fill="#f8fafc">
          Road: {road.active_trucks}/{Math.round(road.capacity)} ({Math.round(road.congestion * 100)}%)
        </text>
      </g>
    </g>
  )
}
