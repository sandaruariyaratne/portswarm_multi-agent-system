import React from 'react'
import { motion } from 'motion/react'
import { THEME } from '../../theme'
import { Smoke } from './Smoke'

interface ShipProps {
  id: string
  shipClass: string
  state: string
  movesTotal: number
  movesLeft: number
  targetX: number
  targetY: number
  heading?: number
  atRisk: boolean
  late: boolean
  storm: boolean
  highlighted: boolean
  dimmed: boolean
  swapping?: boolean
  reducedMotion: boolean
  durationSec: number
  onSelect: (id: string) => void
}

export const Ship: React.FC<ShipProps> = ({
  id,
  shipClass,
  state,
  movesTotal,
  movesLeft,
  targetX,
  targetY,
  atRisk,
  late,
  storm,
  highlighted,
  dimmed,
  swapping,
  reducedMotion,
  durationSec,
  onSelect,
}) => {
  const isMainline = shipClass === 'mainline'
  const hullLength = isMainline ? 132 : 76
  const hullHeight = isMainline ? 20 : 15
  const isMoving = state === 'berthing' || state === 'departing'
  const isDeparted = state === 'departed'

  const ratioLeft = movesTotal > 0 ? Math.max(0, Math.min(1, movesLeft / movesTotal)) : 0
  const progressDone = 1 - ratioLeft

  const cols = isMainline ? 7 : 4
  const tiers = isMainline ? 2 : 1
  const totalBoxes = cols * tiers
  const visibleBoxes = Math.ceil(totalBoxes * ratioLeft)

  const glowColor = late
    ? THEME.colors.lateGlow
    : atRisk
      ? THEME.colors.atRiskGlow
      : highlighted
        ? THEME.colors.accent
        : null

  const bobOffset = reducedMotion ? 0 : storm ? 4 : state === 'berthed' ? 1 : 2.2
  const hash = id.split('').reduce((acc, ch) => acc + ch.charCodeAt(0), 0)
  const bobDuration = 2.6 + (hash % 5) * 0.25

  return (
    <motion.g
      initial={false}
      animate={{
        x: targetX,
        y: targetY,
        opacity: isDeparted ? 0 : dimmed ? 0.3 : 1,
      }}
      transition={{
        duration: Math.max(0.18, durationSec),
        ease: THEME.easing.smooth,
      }}
      onClick={() => onSelect(id)}
      className="cursor-pointer"
    >
      {/* Swap badge */}
      {swapping && (
        <g transform="translate(0, -44)">
          <rect x={-26} y={-10} width={52} height={18} rx={9} fill="#9333ea" />
          <text x={0} y={3} textAnchor="middle" fontSize={9.5} fontWeight={700} fill="#ffffff">
            SWAP
          </text>
        </g>
      )}

      {/* Bobbing & storm rocking wrapper */}
      <motion.g
        animate={
          reducedMotion
            ? undefined
            : {
                y: [0, -bobOffset, 0, bobOffset * 0.6, 0],
                rotate: storm ? [-1.5, 1.5, -1.5] : 0,
              }
        }
        transition={{
          duration: storm ? 1.5 : bobDuration,
          repeat: Infinity,
          ease: 'easeInOut',
        }}
      >
        {/* Status / selection glow */}
        {glowColor && (
          <motion.rect
            x={-hullLength / 2 - 4}
            y={-hullHeight - 16}
            width={hullLength + 8}
            height={hullHeight + 22}
            rx={10}
            fill="none"
            stroke={glowColor}
            strokeWidth={highlighted ? 2.5 : 2}
            animate={reducedMotion ? undefined : { opacity: [0.35, 0.95, 0.35] }}
            transition={{ duration: 1.4, repeat: Infinity }}
          />
        )}

        {/* Wake lines behind stern when moving */}
        {isMoving && !reducedMotion && (
          <motion.g
            animate={{ opacity: [0.7, 0.2, 0.7], x: [0, -8, 0] }}
            transition={{ duration: 0.9, repeat: Infinity }}
          >
            <line
              x1={-hullLength / 2 - 6}
              y1={-2}
              x2={-hullLength / 2 - 26}
              y2={-5}
              stroke="#bae6fd"
              strokeWidth={1.6}
              strokeDasharray="4 3"
            />
            <line
              x1={-hullLength / 2 - 6}
              y1={3}
              x2={-hullLength / 2 - 24}
              y2={6}
              stroke="#bae6fd"
              strokeWidth={1.6}
              strokeDasharray="4 3"
            />
          </motion.g>
        )}

        {/* Hull */}
        <path
          d={`M ${-hullLength / 2} ${-hullHeight}
              L ${hullLength / 2 - 14} ${-hullHeight}
              L ${hullLength / 2} ${-hullHeight / 2}
              L ${hullLength / 2 - 6} 0
              L ${-hullLength / 2 + 4} 0 Z`}
          fill={isMainline ? THEME.colors.hullMainline : THEME.colors.hullFeeder}
        />
        {/* Red anti-fouling waterline stripe */}
        <path
          d={`M ${-hullLength / 2 + 3} -4 L ${hullLength / 2 - 3} -4 L ${hullLength / 2 - 6} 0 L ${-hullLength / 2 + 4} 0 Z`}
          fill={THEME.colors.hullStripe}
        />

        {/* Stern bridge superstructure */}
        <rect
          x={-hullLength / 2 + 6}
          y={-hullHeight - 16}
          width={18}
          height={16}
          rx={2}
          fill={THEME.colors.bridgeWhite}
        />
        {/* Bridge windows */}
        <rect x={-hullLength / 2 + 8} y={-hullHeight - 13} width={14} height={4} rx={1} fill={THEME.colors.windowBlue} />
        {/* Red funnel */}
        <rect
          x={-hullLength / 2 + 11}
          y={-hullHeight - 23}
          width={7}
          height={7}
          rx={1}
          fill={THEME.colors.funnelRed}
        />
        <Smoke x={-hullLength / 2 + 13} y={-hullHeight - 26} moving={isMoving} reducedMotion={reducedMotion} />

        {/* Container stacks on deck (reflects movesLeft / movesTotal) */}
        {Array.from({ length: visibleBoxes }).map((_, idx) => {
          const tier = Math.floor(idx / cols)
          const col = idx % cols
          const boxW = (hullLength - 42) / cols - 1.5
          const bx = -hullLength / 2 + 27 + col * (boxW + 1.5)
          const by = -hullHeight - 7 - tier * 7
          const color = THEME.colors.containers[(idx + hash) % THEME.colors.containers.length]
          return (
            <rect
              key={idx}
              x={bx}
              y={by}
              width={boxW}
              height={6}
              rx={1}
              fill={color}
              stroke="#0f172a"
              strokeOpacity={0.2}
              strokeWidth={0.5}
            />
          )
        })}

        {/* Floating name + handling progress bar */}
        <g transform={`translate(0, ${-hullHeight - 28})`}>
          <rect x={-32} y={-11} width={64} height={14} rx={4} fill="rgba(15, 23, 42, 0.85)" />
          <text x={0} y={-1} textAnchor="middle" fontSize={8.5} fontWeight={600} fill="#f8fafc">
            {id}
          </text>
          {state === 'berthed' && (
            <g transform="translate(-26, 4)">
              <rect x={0} y={0} width={52} height={3.5} rx={1.5} fill="#334155" />
              <rect x={0} y={0} width={52 * progressDone} height={3.5} rx={1.5} fill="#22c55e" />
            </g>
          )}
        </g>
      </motion.g>
    </motion.g>
  )
}
