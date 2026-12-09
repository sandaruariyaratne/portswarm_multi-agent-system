import React, { useMemo } from 'react'
import type { StepSnapshot } from '../../api/types'
import { MessageFlights } from '../MessageFlights'
import { JobToken } from './JobToken'
import { Quay } from './Quay'
import { QuayCrane } from './QuayCrane'
import { Road } from './Road'
import { Ship } from './Ship'
import { Truck } from './Truck'
import { Water } from './Water'
import { WeatherOverlay } from './WeatherOverlay'
import { Yard } from './Yard'

interface PortMapProps {
  snapshot: StepSnapshot
  selectedAgentId: string | null
  hoveredAgents: Set<string>
  focusedAgents: Set<string> | null
  showFlights: boolean
  reducedMotion: boolean
  stepDurationSec: number
  onSelectAgent: (id: string) => void
  phase2Overlay?: React.ReactNode
}

export const PORT_SVG_WIDTH = 1120
export const PORT_SVG_HEIGHT = 480

export const PortMap: React.FC<PortMapProps> = ({
  snapshot,
  selectedAgentId,
  hoveredAgents,
  focusedAgents,
  showFlights,
  reducedMotion,
  stepDurationSec,
  onSelectAgent,
  phase2Overlay,
}) => {
  const seaHeight = 250
  const quayY = seaHeight
  const hasPhase2 = snapshot.trucks.length > 0 || snapshot.yard.length > 0
  const quayHeight = hasPhase2 ? 78 : PORT_SVG_HEIGHT - seaHeight
  const roadY = quayY + quayHeight
  const yardY = roadY + 42
  const yardHeight = PORT_SVG_HEIGHT - yardY

  const roadStartX = 270
  const roadWidth = PORT_SVG_WIDTH - roadStartX - 24

  const berthPositions = useMemo(() => {
    const map: Record<string, { x: number; width: number }> = {}
    const startX = 290
    const availW = PORT_SVG_WIDTH - startX - 24
    const count = Math.max(1, snapshot.berths.length)
    const slotW = availW / count
    snapshot.berths.forEach((b, idx) => {
      map[b.id] = { x: startX + idx * slotW, width: slotW }
    })
    return map
  }, [snapshot.berths])

  const maxRailPos = Math.max(1, snapshot.berths.length * 4 - 1)
  const railStartX = 306
  const railEndX = PORT_SVG_WIDTH - 40
  const craneX = (pos: number) =>
    railStartX + (pos / maxRailPos) * (railEndX - railStartX)

  const swappingIds = useMemo(() => {
    const s = new Set<string>()
    snapshot.events
      .filter((e) => e.type === 'slot_swap')
      .forEach((e) => {
        const meta = e.meta as Record<string, unknown> | undefined
        if (meta?.ship_a) s.add(String(meta.ship_a))
        if (meta?.ship_b) s.add(String(meta.ship_b))
      })
    return s
  }, [snapshot.events])

  // Compute ship screen coordinates and agent anchor map for message flights
  const { shipCoords, anchors } = useMemo(() => {
    const coords: Record<string, { x: number; y: number }> = {}
    const anc: Record<string, { x: number; y: number }> = {}

    anc['port-authority'] = { x: 76, y: quayY + 28 }

    snapshot.berths.forEach((b) => {
      const bp = berthPositions[b.id]
      if (bp) anc[b.id] = { x: bp.x + bp.width / 2, y: quayY + 24 }
    })

    snapshot.cranes.forEach((c) => {
      anc[c.id] = { x: craneX(c.position), y: quayY + 18 }
    })

    snapshot.trucks.forEach((t) => {
      anc[t.id] = {
        x: roadStartX + t.x * roadWidth,
        y: t.loaded ? roadY + 30 : roadY + 11,
      }
    })

    // Ships that have arrived wait inside the anchorage box; ships still at sea
    // approach in a lane along the top of the map, outside the box.
    const anchorageShips = snapshot.ships.filter((s) => s.state === 'anchorage')
    const atSeaShips = snapshot.ships.filter((s) => s.state === 'at_sea')

    snapshot.ships.forEach((s) => {
      let x = 80
      let y = 100
      if (s.state === 'berthed' && s.berth_id && berthPositions[s.berth_id]) {
        const bp = berthPositions[s.berth_id]
        x = bp.x + bp.width / 2
        y = quayY - 6
      } else if (s.state === 'berthing' && s.berth_id && berthPositions[s.berth_id]) {
        const bp = berthPositions[s.berth_id]
        x = bp.x + bp.width / 2 - 48
        y = quayY - 46
      } else if (s.state === 'departing' && s.berth_id && berthPositions[s.berth_id]) {
        const bp = berthPositions[s.berth_id]
        x = bp.x + bp.width / 2 + 55
        y = 75
      } else if (s.state === 'departed') {
        x = PORT_SVG_WIDTH + 90
        y = 45
      } else if (s.state === 'at_sea') {
        const idx = Math.max(0, atSeaShips.findIndex((a) => a.id === s.id))
        x = 400 + (idx % 6) * 118
        y = 74 + (Math.floor(idx / 6) % 2) * 34
      } else {
        const idx = Math.max(0, anchorageShips.findIndex((a) => a.id === s.id))
        const col = idx % 2
        const row = Math.floor(idx / 2)
        x = 95 + col * 125
        y = 104 + (row % 3) * 46
      }
      coords[s.id] = { x, y }
      anc[s.id] = { x: x - 20, y: y - 18 }
    })

    return { shipCoords: coords, anchors: anc }
  }, [snapshot, berthPositions])

  return (
    <div className="relative w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-900 shadow-sm">
      <svg
        viewBox={`0 0 ${PORT_SVG_WIDTH} ${PORT_SVG_HEIGHT}`}
        className="h-auto w-full select-none"
      >
        <Water
          width={PORT_SVG_WIDTH}
          seaHeight={seaHeight}
          storm={snapshot.weather.storm}
          reducedMotion={reducedMotion}
        />

        <Quay
          width={PORT_SVG_WIDTH}
          quayY={quayY}
          quayHeight={quayHeight}
          berths={snapshot.berths}
          berthPositions={berthPositions}
          selectedAgentId={selectedAgentId}
          focusedAgents={focusedAgents}
          onSelectAgent={onSelectAgent}
        />

        {/* Phase 2 Road, Yard, Trucks & Blackboard JobTokens */}
        {hasPhase2 && (
          <g>
            <Road width={PORT_SVG_WIDTH} y={roadY} road={snapshot.road} />
            <Yard width={PORT_SVG_WIDTH} y={yardY} height={yardHeight} yard={snapshot.yard} />
            {snapshot.trucks.map((truck) => (
              <Truck
                key={truck.id}
                truck={truck}
                roadStartX={roadStartX}
                roadWidth={roadWidth}
                roadY={roadY}
                highlighted={selectedAgentId === truck.id || hoveredAgents.has(truck.id)}
                dimmed={Boolean(focusedAgents && !focusedAgents.has(truck.id))}
                stepDurationSec={stepDurationSec}
                onSelect={onSelectAgent}
              />
            ))}
            {snapshot.blackboard.open.map((job) => {
              const crane = snapshot.cranes.find((c) => c.id === job.crane_id)
              if (!crane) return null
              const truck = job.claimed_by
                ? snapshot.trucks.find((t) => t.id === job.claimed_by)
                : undefined
              return (
                <JobToken
                  key={job.job_id}
                  job={job}
                  craneX={craneX(crane.position)}
                  craneY={quayY + 12}
                  truckPos={
                    truck
                      ? {
                          x: roadStartX + truck.x * roadWidth,
                          y: truck.loaded ? roadY + 30 : roadY + 11,
                        }
                      : undefined
                  }
                />
              )
            })}
          </g>
        )}
        {phase2Overlay}

        {/* Ships */}
        {snapshot.ships.map((ship) => {
          const pos = shipCoords[ship.id] || { x: 90, y: 120 }
          const highlighted =
            selectedAgentId === ship.id || hoveredAgents.has(ship.id)
          const dimmed = Boolean(focusedAgents && !focusedAgents.has(ship.id))
          return (
            <Ship
              key={ship.id}
              id={ship.id}
              shipClass={ship.class}
              state={ship.state}
              movesTotal={ship.moves_total}
              movesLeft={ship.moves_left}
              targetX={pos.x}
              targetY={pos.y}
              atRisk={ship.at_risk}
              late={ship.late}
              storm={snapshot.weather.storm}
              highlighted={highlighted}
              dimmed={dimmed}
              swapping={swappingIds.has(ship.id)}
              reducedMotion={reducedMotion}
              durationSec={stepDurationSec}
              onSelect={onSelectAgent}
            />
          )
        })}

        {/* Quay Cranes */}
        {snapshot.cranes.map((crane) => {
          const cx = craneX(crane.position)
          const highlighted =
            selectedAgentId === crane.id || hoveredAgents.has(crane.id)
          const dimmed = Boolean(focusedAgents && !focusedAgents.has(crane.id))
          return (
            <QuayCrane
              key={crane.id}
              id={crane.id}
              x={cx}
              y={quayY + 12}
              status={crane.status}
              highlighted={highlighted}
              dimmed={dimmed}
              reducedMotion={reducedMotion}
              stepDurationSec={stepDurationSec}
              onSelect={onSelectAgent}
            />
          )
        })}

        {/* Animated ACL message flights */}
        <MessageFlights
          messages={snapshot.messages}
          anchors={anchors}
          enabled={showFlights}
          focusedAgents={focusedAgents}
          reducedMotion={reducedMotion}
          stepDurationSec={stepDurationSec}
        />

        <WeatherOverlay
          width={PORT_SVG_WIDTH}
          height={PORT_SVG_HEIGHT}
          storm={snapshot.weather.storm}
          windKmh={snapshot.weather.wind_kmh}
          reducedMotion={reducedMotion}
        />
      </svg>
    </div>
  )
}
