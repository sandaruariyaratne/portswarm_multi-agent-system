import React from 'react'
import { motion } from 'motion/react'
import type { TruckSnapshot } from '../../api/types'
import { THEME } from '../../theme'

interface TruckProps {
  truck: TruckSnapshot
  roadStartX: number
  roadWidth: number
  roadY: number
  highlighted: boolean
  dimmed: boolean
  stepDurationSec: number
  onSelect: (id: string) => void
}

export const Truck: React.FC<TruckProps> = ({
  truck,
  roadStartX,
  roadWidth,
  roadY,
  highlighted,
  dimmed,
  stepDurationSec,
  onSelect,
}) => {
  const px = roadStartX + truck.x * roadWidth
  const py = truck.loaded ? roadY + 30 : roadY + 11
  const slowed = truck.speed_factor < 0.55

  return (
    <motion.g
      initial={false}
      animate={{
        x: px,
        y: py,
        opacity: truck.state === 'leaving' ? 0.5 : dimmed ? 0.3 : 1,
      }}
      transition={{
        duration: Math.max(0.18, stepDurationSec),
        ease: 'linear',
      }}
      onClick={() => onSelect(truck.id)}
      className="cursor-pointer"
    >
      {/* Chassis & trailer */}
      <rect
        x={-11}
        y={-5}
        width={16}
        height={8}
        rx={1.5}
        fill={THEME.colors.truckTrailer}
        stroke={highlighted ? THEME.colors.accent : '#0f172a'}
        strokeWidth={highlighted ? 1.8 : 0.6}
      />
      {/* Tractor cab */}
      <rect x={5} y={-7} width={7} height={10} rx={1.5} fill={THEME.colors.truckCab} />
      <rect x={8} y={-5.5} width={3} height={3.5} rx={0.5} fill="#bae6fd" />
      {/* Wheels */}
      <circle cx={-7} cy={4} r={2.2} fill="#0f172a" />
      <circle cx={2} cy={4} r={2.2} fill="#0f172a" />
      <circle cx={9} cy={4} r={2.2} fill="#0f172a" />

      {/* Container on trailer when loaded */}
      {truck.loaded && (
        <rect x={-10} y={-10} width={14} height={5} rx={1} fill="#0d9488" stroke="#ffffff" strokeWidth={0.5} />
      )}

      {/* Brake-light glow when stuck in congestion */}
      {slowed && (
        <circle cx={-12} cy={-1} r={2.5} fill={THEME.colors.truckBrake} fillOpacity={0.9} />
      )}
    </motion.g>
  )
}
