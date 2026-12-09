import React from 'react'
import { motion } from 'motion/react'

interface WeatherOverlayProps {
  width: number
  height: number
  storm: boolean
  windKmh: number
  reducedMotion: boolean
}

export const WeatherOverlay: React.FC<WeatherOverlayProps> = ({
  width,
  height,
  storm,
  windKmh,
  reducedMotion,
}) => {
  if (!storm) return null

  const drops = Array.from({ length: 24 }, (_, i) => ({
    x: ((i * 53) % (width - 40)) + 20,
    y: ((i * 79) % (height - 60)) + 10,
    delay: (i % 6) * 0.15,
  }))

  return (
    <g pointerEvents="none">
      {/* Storm tint */}
      <rect x={0} y={0} width={width} height={height} fill="#0f172a" fillOpacity={0.25} />

      {/* Animated rain streaks */}
      {!reducedMotion &&
        drops.map((d, idx) => (
          <motion.line
            key={idx}
            x1={d.x}
            y1={d.y}
            x2={d.x - 10}
            y2={d.y + 18}
            stroke="#bae6fd"
            strokeOpacity={0.45}
            strokeWidth={1.3}
            animate={{ x: [0, -18], y: [0, 36], opacity: [0.55, 0] }}
            transition={{ duration: 0.7, delay: d.delay, repeat: Infinity, ease: 'linear' }}
          />
        ))}

      {/* Pulsing storm & wind indicator */}
      <motion.g
        transform={`translate(${width - 175}, 14)`}
        animate={reducedMotion ? undefined : { opacity: [0.8, 1, 0.8] }}
        transition={{ duration: 1.2, repeat: Infinity }}
      >
        <rect x={0} y={0} width={155} height={28} rx={14} fill="#1e1b4b" fillOpacity={0.9} stroke="#818cf8" />
        <text x={78} y={18} textAnchor="middle" fontSize={11} fontWeight={700} fill="#e0e7ff">
          STORM · {Math.round(windKmh)} km/h
        </text>
      </motion.g>
    </g>
  )
}
