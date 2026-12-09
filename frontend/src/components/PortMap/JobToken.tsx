import React from 'react'
import { motion } from 'motion/react'
import type { BlackboardJobSnapshot } from '../../api/types'

interface JobTokenProps {
  job: BlackboardJobSnapshot
  craneX: number
  craneY: number
  truckPos?: { x: number; y: number }
}

export const JobToken: React.FC<JobTokenProps> = ({ job, craneX, craneY, truckPos }) => {
  const fill = job.stale ? '#f59e0b' : job.claimed_by ? '#16a34a' : '#0284c7'

  return (
    <g pointerEvents="none">
      {/* Dashed tether to claiming truck (indirect blackboard coordination) */}
      {job.claimed_by && truckPos && (
        <line
          x1={craneX}
          y1={craneY + 26}
          x2={truckPos.x}
          y2={truckPos.y}
          stroke="#16a34a"
          strokeWidth={1.3}
          strokeDasharray="4 3"
          strokeOpacity={0.75}
        />
      )}

      {/* Square pinned note tag (distinct from round direct ACL balls) */}
      <motion.g
        transform={`translate(${craneX - 8}, ${craneY + 22})`}
        initial={{ scale: 0.5, opacity: 0 }}
        animate={{ scale: job.stale ? [1, 1.12, 1] : 1, opacity: 1 }}
        transition={job.stale ? { duration: 1.2, repeat: Infinity } : { duration: 0.2 }}
      >
        <rect x={0} y={0} width={16} height={14} rx={2.5} fill={fill} stroke="#ffffff" strokeWidth={1.2} />
        <text x={8} y={10} textAnchor="middle" fontSize={7.5} fontWeight={800} fill="#ffffff">
          {job.job_id.slice(-2)}
        </text>
      </motion.g>
    </g>
  )
}
