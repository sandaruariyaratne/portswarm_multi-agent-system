import React from 'react'
import { motion } from 'motion/react'
import type { YardSnapshot } from '../../api/types'
import { THEME } from '../../theme'

interface YardProps {
  width: number
  y: number
  height: number
  yard: YardSnapshot[]
}

export const Yard: React.FC<YardProps> = ({ width, y, height, yard }) => {
  const startX = 270
  const availW = width - startX - 24
  const blockW = availW / Math.max(1, yard.length)

  return (
    <g>
      <rect x={0} y={y} width={width} height={height} fill={THEME.colors.yardGround} />
      <text x={24} y={y + 22} fontSize={10} fontWeight={700} fill="#475569">
        CONTAINER YARD
      </text>

      {yard.map((blk, idx) => {
        const bx = startX + idx * blockW + 8
        const bw = blockW - 16
        const bh = height - 28
        const stackRatio = Math.min(1, Math.max(0.08, blk.fill * 4))
        const stacks = Math.max(1, Math.round(stackRatio * 4))
        return (
          <g key={blk.block} transform={`translate(${bx}, ${y + 10})`}>
            <rect
              x={0}
              y={0}
              width={bw}
              height={bh}
              rx={5}
              fill={THEME.colors.yardSlot}
              stroke="#94a3b8"
              strokeWidth={1}
            />
            {Array.from({ length: stacks }).map((_, sIdx) => (
              <motion.rect
                key={sIdx}
                x={8 + (sIdx % 3) * ((bw - 20) / 3)}
                y={bh - 14 - Math.floor(sIdx / 3) * 10}
                width={(bw - 26) / 3}
                height={8}
                rx={1.5}
                fill={THEME.colors.containers[(idx + sIdx) % THEME.colors.containers.length]}
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.25 }}
              />
            ))}
            <text x={bw / 2} y={bh + 12} textAnchor="middle" fontSize={9.5} fontWeight={700} fill="#334155">
              {blk.block}
            </text>
          </g>
        )
      })}
    </g>
  )
}
