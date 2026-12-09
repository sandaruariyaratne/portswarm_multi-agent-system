import React from 'react'
import { motion } from 'motion/react'
import type { MessageSnapshot } from '../api/types'
import { THEME } from '../theme'

interface Point {
  x: number
  y: number
}

interface MessageFlightsProps {
  messages: MessageSnapshot[]
  anchors: Record<string, Point>
  enabled: boolean
  focusedAgents: Set<string> | null
  reducedMotion: boolean
  stepDurationSec: number
}

export const MessageFlights: React.FC<MessageFlightsProps> = ({
  messages,
  anchors,
  enabled,
  focusedAgents,
  reducedMotion,
  stepDurationSec,
}) => {
  if (!enabled || reducedMotion) return null

  // Exclude blackboard channel events (rendered as square JobTokens in Phase 2)
  const directMsgs = messages.filter((m) => m.channel !== 'blackboard')
  const maxDots = 24
  const stepSlice =
    directMsgs.length > maxDots
      ? directMsgs.filter((_, idx) => idx % Math.ceil(directMsgs.length / maxDots) === 0).slice(0, maxDots)
      : directMsgs

  return (
    <g pointerEvents="none">
      {stepSlice.map((msg, idx) => {
        const from = anchors[msg.sender]
        const to = anchors[msg.receiver]
        if (!from || !to) return null

        const isFocused =
          !focusedAgents || focusedAgents.has(msg.sender) || focusedAgents.has(msg.receiver)
        const color = THEME.colors.performatives[msg.performative] || '#64748b'
        const midX = (from.x + to.x) / 2
        const midY = Math.min(from.y, to.y) - 34 - (idx % 3) * 10
        const dur = Math.min(0.65, Math.max(0.25, stepDurationSec * 1.1))

        return (
          <g key={msg.id} opacity={isFocused ? 1 : 0.15}>
            <motion.path
              d={`M ${from.x} ${from.y} Q ${midX} ${midY} ${to.x} ${to.y}`}
              fill="none"
              stroke={color}
              strokeWidth={1.2}
              strokeOpacity={0.3}
              initial={{ pathLength: 0, opacity: 0.5 }}
              animate={{ pathLength: 1, opacity: [0.5, 0] }}
              transition={{ duration: dur, ease: 'easeOut' }}
            />
            <motion.circle
              r={4.2}
              fill={color}
              stroke="#ffffff"
              strokeWidth={1}
              initial={{ cx: from.x, cy: from.y, opacity: 0.95, scale: 0.8 }}
              animate={{
                cx: [from.x, midX, to.x],
                cy: [from.y, midY, to.y],
                opacity: [1, 1, 0],
                scale: [0.9, 1.15, 0.7],
              }}
              transition={{ duration: dur, ease: 'easeOut' }}
            />
          </g>
        )
      })}
    </g>
  )
}
