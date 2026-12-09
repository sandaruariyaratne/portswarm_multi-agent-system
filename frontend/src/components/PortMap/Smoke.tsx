import React from 'react'
import { motion } from 'motion/react'
import { THEME } from '../../theme'

interface SmokeProps {
  x: number
  y: number
  moving: boolean
  reducedMotion: boolean
}

export const Smoke: React.FC<SmokeProps> = ({ x, y, moving, reducedMotion }) => {
  if (reducedMotion) return null
  const puffs = moving ? [0, 1, 2] : [0, 1]
  return (
    <g>
      {puffs.map((idx) => (
        <motion.circle
          key={idx}
          cx={x}
          cy={y}
          r={moving ? 4 : 2.8}
          fill={THEME.colors.smokeGrey}
          initial={{ opacity: 0.55, y: 0, x: 0, scale: 0.6 }}
          animate={{
            opacity: [0.55, 0.35, 0],
            y: [-2, -16 - idx * 4],
            x: [-2, -10 - idx * 4],
            scale: [0.6, 1.4],
          }}
          transition={{
            duration: moving ? 1.4 : 2.2,
            delay: idx * 0.45,
            repeat: Infinity,
            ease: 'easeOut',
          }}
        />
      ))}
    </g>
  )
}
