import React from 'react'
import { motion } from 'motion/react'
import { THEME } from '../../theme'

interface WaterProps {
  width: number
  seaHeight: number
  storm: boolean
  reducedMotion: boolean
}

export const Water: React.FC<WaterProps> = ({ width, seaHeight, storm, reducedMotion }) => {
  const waveRows = [0.22, 0.42, 0.62, 0.82]
  return (
    <g>
      <defs>
        <linearGradient id="seaGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={storm ? '#091f36' : THEME.colors.seaDeep} />
          <stop offset="100%" stopColor={storm ? '#102e4a' : THEME.colors.seaLight} />
        </linearGradient>
      </defs>
      <rect x={0} y={0} width={width} height={seaHeight} fill="url(#seaGrad)" />

      {/* Anchorage zone */}
      <rect
        x={24}
        y={26}
        width={260}
        height={seaHeight - 52}
        rx={12}
        fill={THEME.colors.anchorageFill}
        stroke={THEME.colors.anchorageStroke}
        strokeWidth={1.5}
        strokeDasharray="6 4"
      />
      <text
        x={38}
        y={46}
        fill="#bae6fd"
        fontSize={11}
        fontWeight={600}
        letterSpacing="0.06em"
      >
        ANCHORAGE ZONE
      </text>

      {/* Scrolling wave lines */}
      {waveRows.map((frac, idx) => {
        const y = seaHeight * frac
        return (
          <motion.path
            key={idx}
            d={`M -60 ${y} Q 40 ${y - (storm ? 6 : 3)} 140 ${y} T 340 ${y} T 540 ${y} T 740 ${y} T 940 ${y} T 1140 ${y} T 1340 ${y}`}
            fill="none"
            stroke={THEME.colors.waveLine}
            strokeOpacity={storm ? 0.45 : 0.25}
            strokeWidth={storm ? 2 : 1.3}
            animate={
              reducedMotion
                ? undefined
                : {
                    x: [0, 60, 0],
                    y: storm ? [0, 3, 0] : [0, 1, 0],
                  }
            }
            transition={{
              duration: storm ? 1.8 + idx * 0.2 : 4.5 + idx * 0.4,
              repeat: Infinity,
              ease: 'easeInOut',
            }}
          />
        )
      })}
    </g>
  )
}
