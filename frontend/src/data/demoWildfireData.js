// Demonstration dataset & deterministic 64x64 (100m resolution) cellular preview
// All values here are clearly labelled DEMONSTRATION DATA for UI/simulation preview
// until live backend telemetry and AI-service predictions are connected.

export const DATA_PROVENANCE = {
  isDemonstration: true,
  label: 'DEMONSTRATION DATA',
  description:
    'Illustrative forest demonstration scenario in the Mudumalai region. Exact reserve-boundary containment has not been independently verified. No real wildfire is represented.',
}

export const GRID_SIZE = 64
export const CELL_METERS = 100
export const SECTOR_KM = (GRID_SIZE * CELL_METERS) / 1000 // 6.4 km x 6.4 km

// Center coordinates: Mudumalai-region forested area (11.60° N, 76.50° E) — illustrative only; reserve boundary unverified
// Illustrative demonstration geography only — exact reserve-boundary containment unverified; no real wildfire is represented.
export const MAP_CENTER = [11.6, 76.5]

// Approximate degrees per 100m at ~11.41° N latitude
const LAT_PER_100M = 100 / 110574
const LNG_PER_100M = 100 / (111320 * Math.cos((MAP_CENTER[0] * Math.PI) / 180))

export const GRID_BOUNDS = {
  north: MAP_CENTER[0] + (GRID_SIZE / 2) * LAT_PER_100M,
  south: MAP_CENTER[0] - (GRID_SIZE / 2) * LAT_PER_100M,
  west: MAP_CENTER[1] - (GRID_SIZE / 2) * LNG_PER_100M,
  east: MAP_CENTER[1] + (GRID_SIZE / 2) * LNG_PER_100M,
  latStep: LAT_PER_100M,
  lngStep: LNG_PER_100M,
}

export function cellToLatLng(row, col) {
  const lat = GRID_BOUNDS.north - (row + 0.5) * GRID_BOUNDS.latStep
  const lng = GRID_BOUNDS.west + (col + 0.5) * GRID_BOUNDS.lngStep
  return [lat, lng]
}

export function cellToBounds(row, col) {
  const north = GRID_BOUNDS.north - row * GRID_BOUNDS.latStep
  const south = north - GRID_BOUNDS.latStep
  const west = GRID_BOUNDS.west + col * GRID_BOUNDS.lngStep
  const east = west + GRID_BOUNDS.lngStep
  return [
    [south, west],
    [north, east],
  ]
}

// Deterministic pseudo-noise for terrain fuel/risk zones (0=Low, 1=Moderate, 2=High, 3=Extreme)
export function buildRiskMatrix() {
  const risk = new Uint8Array(GRID_SIZE * GRID_SIZE)
  for (let r = 0; r < GRID_SIZE; r++) {
    for (let c = 0; c < GRID_SIZE; c++) {
      const idx = r * GRID_SIZE + c
      const ridgeA = Math.sin(r * 0.14 + c * 0.08) + Math.cos(c * 0.11 - r * 0.05)
      const ridgeB = Math.sin((r - 22) * 0.18) * Math.cos((c - 34) * 0.16)
      const val = ridgeA * 0.6 + ridgeB * 0.8 + (r < 28 && c > 22 ? 0.55 : -0.15)
      if (val > 0.95) risk[idx] = 3
      else if (val > 0.35) risk[idx] = 2
      else if (val > -0.25) risk[idx] = 1
      else risk[idx] = 0
    }
  }
  return risk
}

// Agreed backend fire_state enum (snake_case) kept strictly separate from containment & predictions
export const FIRE_STATE_KEYS = ['unburned', 'burning', 'burned', 'non_fuel', 'uninitialized']
export const FIRE_STATE_LABELS = ['Unburned', 'Burning', 'Burned', 'Non-fuel', 'Uninitialized']

const IGNITION_SEEDS = [
  // Primary ridge ignition cluster
  [24, 28], [24, 29], [25, 28], [25, 29], [25, 30], [26, 29],
  // Secondary spot fire
  [33, 38], [33, 39], [34, 38],
]

export function simulateGridAtTimestep(timestep, riskMatrix) {
  // Deterministic progression from T=0 to T=24
  const state = new Uint8Array(GRID_SIZE * GRID_SIZE)
  const spreadProb = new Float32Array(GRID_SIZE * GRID_SIZE)
  const containmentMask = new Uint8Array(GRID_SIZE * GRID_SIZE)

  // Track burn time for each cell
  const burnStep = new Int16Array(GRID_SIZE * GRID_SIZE).fill(-1)

  for (const [r, c] of IGNITION_SEEDS) {
    const idx = r * GRID_SIZE + c
    burnStep[idx] = 0
  }

  // Wind vector: blowing predominantly NE-to-E (dr = -0.35, dc = +0.65)
  for (let step = 1; step <= timestep + 2; step++) {
    const newlyIgnited = []
    for (let r = 1; r < GRID_SIZE - 1; r++) {
      for (let c = 1; c < GRID_SIZE - 1; c++) {
        const idx = r * GRID_SIZE + c
        if (burnStep[idx] !== -1) continue

        // Check 8 neighbors
        let pressure = 0
        for (let dr = -1; dr <= 1; dr++) {
          for (let dc = -1; dc <= 1; dc++) {
            if (dr === 0 && dc === 0) continue
            const nr = r + dr
            const nc = c + dc
            const nIdx = nr * GRID_SIZE + nc
            if (burnStep[nIdx] !== -1 && burnStep[nIdx] < step) {
              // Directional wind bias (spreading toward North-East: dr=+1 means neighbor is south of us, dc=-1 means neighbor is west)
              const windBias = (dr === 1 ? 1.35 : dr === -1 ? 0.65 : 1.0) * (dc === -1 ? 1.45 : dc === 1 ? 0.6 : 1.0)
              const fuelFactor = 0.7 + riskMatrix[idx] * 0.25
              pressure += 0.36 * windBias * fuelFactor
            }
          }
        }

        // Containment line along col 43 and row 16 after step 4
        const isFireline =
          (c === 43 && r >= 16 && r <= 40 && step >= 4) ||
          (r === 16 && c >= 22 && c <= 43 && step >= 6)

        if (isFireline && pressure > 0.35) {
          if (step <= timestep) {
            containmentMask[idx] = 1 // Separate containment overlay; fire_state remains unburned (0)
          }
          continue
        }

        // Deterministic hash threshold
        const hash = ((r * 73856093) ^ (c * 19349663) ^ (step * 83492791)) & 255
        const threshold = 0.78 + (hash / 255) * 0.45

        if (pressure >= threshold) {
          newlyIgnited.push(idx)
          if (step > timestep) {
            spreadProb[idx] = Math.min(0.95, 0.45 + (pressure - threshold) * 0.6)
          }
        } else if (step === timestep + 1 && pressure > 0.42) {
          spreadProb[idx] = Math.min(0.65, pressure * 0.55)
        }
      }
    }

    for (const idx of newlyIgnited) {
      burnStep[idx] = step
    }
  }

  let activeCount = 0
  let burnedCount = 0
  let containedCount = 0
  let predictedCount = 0

  for (let i = 0; i < state.length; i++) {
    if (containmentMask[i] === 1) {
      containedCount++
      continue
    }
    const bs = burnStep[i]
    if (bs !== -1 && bs <= timestep) {
      if (timestep - bs <= 2) {
        state[i] = 1 // burning
        activeCount++
      } else {
        state[i] = 2 // burned
        burnedCount++
      }
    } else if (spreadProb[i] > 0.28) {
      // Keep actual fire_state as 0 (unburned); prediction lives strictly in spreadProb
      predictedCount++
    }
  }

  const totalAffected = activeCount + burnedCount
  const areaHectares = totalAffected // 100m x 100m = 1 hectare per cell
  const containmentDenominator = containedCount + activeCount
  // Containment percentage = contained cells / (contained + active fire front cells)
  const containmentPct =
    containmentDenominator === 0
      ? 0
      : Math.round((containedCount / containmentDenominator) * 100)

  return {
    state,
    spreadProb,
    containmentMask,
    metrics: {
      activeCells: activeCount,
      burnedCells: burnedCount,
      containedCells: containedCount,
      predictedCells: predictedCount,
      areaHectares,
      containmentPct,
      containmentDenominator,
    },
  }
}

export const DEMO_FIRE_ZONES = [
  {
    id: 'SEC-01',
    name: 'Upper Ridge Crown',
    risk: 'Critical',
    spreadRate: '1.4 km/h NE',
    areaHa: 48,
    containment: 32,
    status: 'Active Front',
    centerCell: [24, 29],
  },
  {
    id: 'SEC-02',
    name: 'Moyar Ravine East',
    risk: 'High',
    spreadRate: '0.9 km/h ENE',
    areaHa: 31,
    containment: 54,
    status: 'Flanking',
    centerCell: [33, 39],
  },
  {
    id: 'SEC-03',
    name: 'Timberline Access Rd',
    risk: 'Moderate',
    spreadRate: '0.3 km/h E',
    areaHa: 14,
    containment: 81,
    status: 'Holding',
    centerCell: [20, 41],
  },
  {
    id: 'SEC-04',
    name: 'South Reservoir Buffer',
    risk: 'Low',
    spreadRate: '0.0 km/h',
    areaHa: 4,
    containment: 95,
    status: 'Contained',
    centerCell: [44, 28],
  },
]

export const DEMO_RESPONSE_UNITS = [
  {
    id: 'ENG-104',
    callsign: 'Engine 104',
    type: 'Type-3 Engine',
    sector: 'SEC-01',
    status: 'DEPLOYED',
    crew: 5,
    row: 22,
    col: 42,
    labelPos: 'right',
    task: 'Direct attack on eastern flank',
  },
  {
    id: 'DZR-03',
    callsign: 'Dozer 03',
    type: 'Heavy Dozer',
    sector: 'SEC-01',
    status: 'DEPLOYED',
    crew: 2,
    row: 16,
    col: 35,
    labelPos: 'top',
    task: 'Cutting north perimeter fireline',
  },
  {
    id: 'CRW-07',
    callsign: 'Hotshot 07',
    type: 'Hand Crew',
    sector: 'SEC-02',
    status: 'DEPLOYED',
    crew: 18,
    row: 33,
    col: 43,
    labelPos: 'right',
    task: 'Anchor & hold Moyar Ravine line',
  },
  {
    id: 'HTK-02',
    callsign: 'Helitack 02',
    type: 'Bambi Bucket',
    sector: 'SEC-01',
    status: 'AIRBORNE',
    crew: 4,
    row: 25,
    col: 33,
    labelPos: 'top',
    task: 'Rotorcraft water drops on head fire',
  },
  {
    id: 'WTR-11',
    callsign: 'Tender 11',
    type: 'Water Tender',
    sector: 'SEC-03',
    status: 'STAGING',
    crew: 2,
    row: 44,
    col: 28,
    labelPos: 'bottom',
    task: 'Supplying Engine 104 & hydrants',
  },
  {
    id: 'AIR-01',
    callsign: 'Recon UAV-01',
    type: 'Thermal Drone',
    sector: 'ALL',
    status: 'AIRBORNE',
    crew: 2,
    row: 28,
    col: 22,
    labelPos: 'left',
    task: 'IR perimeter mapping (100m grid)',
  },
]

export const DEMO_SPREAD_HISTORY = [
  { step: 'T+00', baselineHa: 9, interventionHa: 9, containmentPct: 5 },
  { step: 'T+03', baselineHa: 24, interventionHa: 21, containmentPct: 14 },
  { step: 'T+06', baselineHa: 47, interventionHa: 36, containmentPct: 28 },
  { step: 'T+09', baselineHa: 78, interventionHa: 52, containmentPct: 41 },
  { step: 'T+12', baselineHa: 118, interventionHa: 67, containmentPct: 56 },
  { step: 'T+15', baselineHa: 164, interventionHa: 79, containmentPct: 68 },
  { step: 'T+18', baselineHa: 215, interventionHa: 88, containmentPct: 77 },
  { step: 'T+21', baselineHa: 271, interventionHa: 93, containmentPct: 84 },
  { step: 'T+24', baselineHa: 334, interventionHa: 97, containmentPct: 89 },
]

export const DEMO_RISK_TRENDS = [
  { time: '06:00', riskIndex: 48, windKmh: 12, humidityPct: 62 },
  { time: '09:00', riskIndex: 61, windKmh: 18, humidityPct: 49 },
  { time: '12:00', riskIndex: 76, windKmh: 26, humidityPct: 34 },
  { time: '15:00', riskIndex: 84, windKmh: 31, humidityPct: 26 },
  { time: '18:00', riskIndex: 79, windKmh: 24, humidityPct: 31 },
  { time: '21:00', riskIndex: 64, windKmh: 16, humidityPct: 44 },
]

export const DEMO_RESOURCE_METRICS = [
  { category: 'Engines', deployed: 4, available: 6, efficiency: 82 },
  { category: 'Hand Crews', deployed: 3, available: 4, efficiency: 78 },
  { category: 'Dozers', deployed: 2, available: 2, efficiency: 91 },
  { category: 'Rotorcraft', deployed: 2, available: 3, efficiency: 86 },
  { category: 'Water Tenders', deployed: 2, available: 4, efficiency: 74 },
]

export const DEMO_INCIDENT_LOG = [
  {
    id: 'INC-204',
    time: '18:24 IST',
    sector: 'SEC-01',
    event: 'Spotting observed 200m NE of primary crown front',
    severity: 'CRITICAL',
    source: 'Demo Thermal Feed',
  },
  {
    id: 'INC-203',
    time: '18:10 IST',
    sector: 'SEC-01',
    event: 'Dozer 03 completed 1.2 km mineral-soil break along Row 16',
    severity: 'INFO',
    source: 'Demo Dispatch',
  },
  {
    id: 'INC-202',
    time: '17:52 IST',
    sector: 'SEC-02',
    event: 'Wind shift ENE at 28 km/h; predicted spread envelope updated',
    severity: 'HIGH',
    source: 'Demo Met Station',
  },
  {
    id: 'INC-201',
    time: '17:30 IST',
    sector: 'SEC-03',
    event: 'Timberline Access Rd flank stabilized at 81% containment',
    severity: 'CONTAINED',
    source: 'Demo Field Unit',
  },
  {
    id: 'INC-200',
    time: '17:05 IST',
    sector: 'SEC-04',
    event: 'South Reservoir buffer wet-line established; zero active cells',
    severity: 'CONTAINED',
    source: 'Demo Field Unit',
  },
]
