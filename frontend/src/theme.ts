/**
 * Centralised visual theme for PortSwarm: colours, durations, and easing curves.
 */

export const THEME = {
  colors: {
    // Sea & sky
    seaDeep: '#0c2d48',
    seaMid: '#14426b',
    seaLight: '#1e5c8a',
    waveLine: '#3b82b6',
    anchorageFill: 'rgba(255, 255, 255, 0.08)',
    anchorageStroke: 'rgba(186, 230, 253, 0.45)',

    // Quay & yard
    quayConcrete: '#cbd5e1',
    quayEdge: '#64748b',
    quayMarking: '#f8fafc',
    railSteel: '#334155',
    roadSurface: '#94a3b8',
    roadFree: '#64748b',
    roadModerate: '#f59e0b',
    roadJammed: '#ef4444',
    yardGround: '#e2e8f0',
    yardSlot: '#cbd5e1',

    // Ships
    hullMainline: '#1e293b',
    hullFeeder: '#334155',
    hullStripe: '#dc2626',
    bridgeWhite: '#f8fafc',
    windowBlue: '#38bdf8',
    funnelRed: '#e11d48',
    smokeGrey: '#94a3b8',
    atRiskGlow: '#f59e0b',
    lateGlow: '#ef4444',
    containers: ['#0284c7', '#0d9488', '#ea580c', '#4f46e5', '#059669', '#d97706'],

    // Cranes
    craneYellow: '#eab308',
    craneYellowDark: '#ca8a04',
    craneFailed: '#ef4444',
    craneStoppedWeather: '#94a3b8',
    craneCab: '#fef08a',

    // Trucks
    truckCab: '#0284c7',
    truckTrailer: '#475569',
    truckBrake: '#ef4444',

    // UI & Accent
    accent: '#0284c7',
    panelBg: '#ffffff',
    panelBorder: '#e2e8f0',

    // Performative dot colours (CLAUDE.md section 12)
    performatives: {
      cfp: '#64748b',
      propose: '#2563eb',
      'accept-proposal': '#16a34a',
      'reject-proposal': '#94a3b8',
      refuse: '#94a3b8',
      request: '#d97706',
      agree: '#0d9488',
      failure: '#dc2626',
      inform: '#9333ea',
      cancel: '#6b7280',
      subscribe: '#0891b2',
      // Blackboard events
      post: '#0284c7',
      claim: '#16a34a',
      complete: '#0d9488',
      stale: '#f59e0b',
    } as Record<string, string>,

    concepts: {
      contract_net: '#2563eb',
      constraint_relaxation: '#d97706',
      emergent_behaviour: '#9333ea',
      self_organisation: '#0d9488',
      self_organisation_trigger: '#dc2626',
      butterfly_effect: '#4f46e5',
      storm_onset: '#4f46e5',
      coordination_monitoring: '#e11d48',
      blackboard_communication: '#0284c7',
      more_agents_not_better: '#ea580c',
      loosely_coupled_mas: '#16a34a',
    } as Record<string, string>,
  },

  durations: {
    stepTransition: 0.35,
    flightDot: 0.55,
    craneLiftCycle: 1.4,
    bobbing: 3.2,
    captionHoldMs: 5000,
  },

  easing: {
    smooth: [0.22, 1, 0.36, 1] as [number, number, number, number],
  },
}
