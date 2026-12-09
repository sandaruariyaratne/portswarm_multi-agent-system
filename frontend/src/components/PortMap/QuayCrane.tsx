import React from 'react'
import { motion } from 'motion/react'
import { THEME } from '../../theme'

interface QuayCraneProps {
  id: string
  x: number
  y: number
  status: string
  highlighted: boolean
  dimmed: boolean
  reducedMotion: boolean
  stepDurationSec: number
  onSelect: (id: string) => void
}

export const QuayCrane: React.FC<QuayCraneProps> = ({
  id,
  x,
  y,
  status,
  highlighted,
  dimmed,
  reducedMotion,
  stepDurationSec,
  onSelect,
}) => {
  const isFailed = status === 'failed'
  const isWeatherStopped = status === 'stopped_weather'
  const isWorking = status === 'working'
  const isWaitingTruck = status === 'waiting_for_truck'

  const bodyColor = isFailed
    ? THEME.colors.craneFailed
    : isWeatherStopped
      ? THEME.colors.craneStoppedWeather
      : THEME.colors.craneYellow

  const strokeColor = highlighted ? THEME.colors.accent : THEME.colors.craneYellowDark

  return (
    <motion.g
      initial={false}
      animate={{
        x,
        y,
        opacity: dimmed ? 0.3 : 1,
      }}
      transition={{
        duration: Math.max(0.2, stepDurationSec),
        ease: THEME.easing.smooth,
      }}
      onClick={() => onSelect(id)}
      className="cursor-pointer"
    >
      <motion.g
        animate={
          isFailed && !reducedMotion
            ? { x: [0, -2, 2, -2, 0] }
            : { x: 0 }
        }
        transition={isFailed ? { duration: 0.4, repeat: Infinity, repeatDelay: 1.5 } : undefined}
      >
        {/* Portal legs on the rail */}
        <line x1={-8} y1={22} x2={-5} y2={-18} stroke={bodyColor} strokeWidth={3.5} />
        <line x1={8} y1={22} x2={5} y2={-18} stroke={bodyColor} strokeWidth={3.5} />
        <line x1={-6} y1={4} x2={6} y2={4} stroke={strokeColor} strokeWidth={2} />

        {/* Top apex & support cables */}
        <polygon points="-6,-18 6,-18 0,-30" fill={bodyColor} stroke={strokeColor} strokeWidth={1} />
        <line x1={0} y1={-30} x2={0} y2={-62} stroke={strokeColor} strokeWidth={1.2} />
        <line x1={0} y1={-30} x2={0} y2={20} stroke={strokeColor} strokeWidth={1} />

        {/* Boom reaching out over the water (-Y direction) */}
        <rect x={-4} y={-64} width={8} height={80} rx={2} fill={bodyColor} stroke={strokeColor} strokeWidth={1.2} />

        {/* Operator cab */}
        <rect x={-7} y={-14} width={14} height={9} rx={2} fill={THEME.colors.craneCab} stroke={strokeColor} strokeWidth={1} />

        {/* Animated trolley & spreader along the boom */}
        <motion.g
          animate={
            reducedMotion
              ? { y: isWorking ? -44 : isWaitingTruck ? -20 : -12 }
              : isWorking
                ? { y: [-46, -16, -46] }
                : isWaitingTruck
                  ? { y: -20 }
                  : { y: -14 }
          }
          transition={
            isWorking && !reducedMotion
              ? { duration: Math.max(0.6, THEME.durations.craneLiftCycle), repeat: Infinity, ease: 'easeInOut' }
              : { duration: 0.3 }
          }
        >
          <rect x={-6} y={-4} width={12} height={6} rx={1} fill="#1e293b" />
          {/* Spreader / container being held */}
          {(isWorking || isWaitingTruck) && (
            <rect
              x={-5}
              y={3}
              width={10}
              height={5}
              rx={1}
              fill={isWaitingTruck ? '#f59e0b' : '#0284c7'}
            />
          )}
        </motion.g>

        {/* Failure warning badge */}
        {isFailed && (
          <g transform="translate(0, -40)">
            <polygon points="0,-9 9,7 -9,7" fill="#dc2626" stroke="#ffffff" strokeWidth={1} />
            <text x={0} y={5} textAnchor="middle" fontSize={9} fontWeight={800} fill="#ffffff">
              !
            </text>
          </g>
        )}

        {/* Waiting for truck hourglass badge (Phase 2) */}
        {isWaitingTruck && (
          <g transform="translate(12, -16)">
            <circle cx={0} cy={0} r={7} fill="#f59e0b" stroke="#ffffff" strokeWidth={1} />
            <text x={0} y={3} textAnchor="middle" fontSize={8} fontWeight={800} fill="#ffffff">
              ⏳
            </text>
          </g>
        )}

        {/* Crane label */}
        <text x={0} y={34} textAnchor="middle" fontSize={8} fontWeight={700} fill="#334155">
          {id.replace('crane-', 'C')}
        </text>
      </motion.g>
    </motion.g>
  )
}
