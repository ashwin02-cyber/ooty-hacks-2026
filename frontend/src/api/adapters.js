import { GRID_SIZE } from '../data/demoWildfireData'

export const TOTAL_GRID_CELLS = GRID_SIZE * GRID_SIZE

/**
 * Numeric encoding matching demoWildfireData.js FIRE_STATE_KEYS:
 * 0 = unburned
 * 1 = burning
 * 2 = burned
 * 3 = non_fuel
 * 4 = uninitialized
 */
export const FIRE_STATE_TO_CODE = Object.freeze({
  unburned: 0,
  burning: 1,
  burned: 2,
  non_fuel: 3,
  uninitialized: 4,
})

export const RISK_LEVEL_TO_CODE = Object.freeze({
  none: 0,
  low: 0,
  moderate: 1,
  high: 2,
  critical: 3,
})

export function mapFireStateToCode(fireState) {
  if (typeof fireState !== 'string') return 4
  const normalized = fireState.trim().toLowerCase()
  return Object.prototype.hasOwnProperty.call(FIRE_STATE_TO_CODE, normalized)
    ? FIRE_STATE_TO_CODE[normalized]
    : 4
}

export function mapRiskLevelToCode(riskLevel) {
  if (typeof riskLevel !== 'string') return 0
  const normalized = riskLevel.trim().toLowerCase()
  return Object.prototype.hasOwnProperty.call(RISK_LEVEL_TO_CODE, normalized)
    ? RISK_LEVEL_TO_CODE[normalized]
    : 0
}

/**
 * Determine whether backend grid metadata provides a valid geographic CRS and origin.
 * If either is missing, the frontend must render schematically rather than placing
 * cells onto Nilgiris demonstration coordinates.
 */
export function hasValidGeographicOrigin(metadata) {
  if (!metadata || typeof metadata !== 'object') return false
  return Boolean(metadata.crs && metadata.origin)
}

/**
 * Validate integer grid coordinates inside the 64×64 simulation bounds.
 */
export function isValidGridCoordinate(row, col) {
  return (
    Number.isInteger(row) &&
    Number.isInteger(col) &&
    row >= 0 &&
    row < GRID_SIZE &&
    col >= 0 &&
    col < GRID_SIZE
  )
}

/**
 * Validate and normalize region bounds supporting both backend
 * (`row_start`, `row_end`, `col_start`, `col_end`) and demo
 * (`min_row`, `max_row`, `min_col`, `max_col`) shapes.
 * Returns `null` when missing, non-integer, out of range, or inverted.
 */
export function normalizeRegionBounds(bounds) {
  if (!bounds || typeof bounds !== 'object') return null
  const minRow = bounds.min_row ?? bounds.row_start
  const maxRow = bounds.max_row ?? bounds.row_end
  const minCol = bounds.min_col ?? bounds.col_start
  const maxCol = bounds.max_col ?? bounds.col_end

  if (
    !isValidGridCoordinate(minRow, minCol) ||
    !isValidGridCoordinate(maxRow, maxCol) ||
    minRow > maxRow ||
    minCol > maxCol
  ) {
    return null
  }
  return {
    min_row: minRow,
    max_row: maxRow,
    min_col: minCol,
    max_col: maxCol,
  }
}

/**
 * Compute single-cell area in hectares from `cell_size_meters`.
 * Returns `null` when metadata is missing, non-finite, or <= 0.
 */
export function computeCellAreaHectares(cellSizeMeters) {
  if (
    typeof cellSizeMeters !== 'number' ||
    !Number.isFinite(cellSizeMeters) ||
    cellSizeMeters <= 0
  ) {
    return null
  }
  return (cellSizeMeters * cellSizeMeters) / 10000
}

/**
 * Normalize backend `fire_metrics` into UI metrics without fabricating values.
 * Backend `total_burned_area_hectares` counts ONLY burned cells (not active burning cells).
 */
export function adaptFireMetrics(
  fireMetrics,
  stateArray = null,
  spreadProbArray = null,
  containmentMask = null,
  cellSizeMeters = null
) {
  const m = fireMetrics || {}
  let activeCells = typeof m.total_burning_cells === 'number' ? m.total_burning_cells : 0
  let burnedCells = typeof m.total_burned_cells === 'number' ? m.total_burned_cells : 0
  let containedCells = typeof m.suppressed_cells === 'number' ? m.suppressed_cells : 0
  let predictedCells = 0

  if (stateArray && typeof stateArray.length === 'number') {
    let b = 0
    let d = 0
    let p = 0
    for (let i = 0; i < stateArray.length; i++) {
      if (stateArray[i] === 1) b++
      else if (stateArray[i] === 2) d++
      else if (
        stateArray[i] === 0 &&
        (!containmentMask || containmentMask[i] === 0) &&
        spreadProbArray &&
        spreadProbArray[i] > 0.28
      ) {
        p++
      }
    }
    if (typeof m.total_burning_cells !== 'number') activeCells = b
    if (typeof m.total_burned_cells !== 'number') burnedCells = d
    predictedCells = p
  }

  const effectiveCellSizeMeters =
    computeCellAreaHectares(cellSizeMeters) !== null
      ? cellSizeMeters
      : computeCellAreaHectares(m.cell_size_meters) !== null
        ? m.cell_size_meters
        : null
  const cellAreaHectares = computeCellAreaHectares(effectiveCellSizeMeters)

  const activeAreaHectares =
    cellAreaHectares !== null
      ? Math.round(activeCells * cellAreaHectares * 100) / 100
      : null

  const burnedAreaHectares =
    typeof m.total_burned_area_hectares === 'number' &&
    Number.isFinite(m.total_burned_area_hectares)
      ? Math.round(m.total_burned_area_hectares * 100) / 100
      : cellAreaHectares !== null
        ? Math.round(burnedCells * cellAreaHectares * 100) / 100
        : null

  const predictedAreaHectares =
    cellAreaHectares !== null
      ? Math.round(predictedCells * cellAreaHectares * 100) / 100
      : null

  const areaHectares =
    burnedAreaHectares !== null && activeAreaHectares !== null
      ? Math.round((burnedAreaHectares + activeAreaHectares) * 100) / 100
      : null

  const containmentDenominator = containedCells + activeCells
  const containmentPct =
    containmentDenominator === 0
      ? 0
      : Math.round((containedCells / containmentDenominator) * 100)

  return {
    activeCells,
    burnedCells,
    containedCells,
    predictedCells,
    cellSizeMeters: effectiveCellSizeMeters,
    cellAreaHectares,
    activeAreaHectares,
    burnedAreaHectares,
    predictedAreaHectares,
    areaHectares,
    containmentPct,
    containmentDenominator,
    containmentTimeMinutes: m.containment_time_minutes ?? null,
    resourceConsumed: m.resource_consumed ?? null,
    peakBurningCells: m.peak_burning_cells ?? null,
  }
}

/**
 * Adapt full 4,096-cell `GET /api/simulations/{id}/grid` snapshot.
 * Initializes `containmentMask` to all zeros (do not fabricate suppression locations).
 */
export function adaptGridSnapshot(gridResponse) {
  if (!gridResponse || !Array.isArray(gridResponse.cells)) {
    throw new Error('Invalid grid response: cells array is required')
  }
  if (gridResponse.cells.length !== TOTAL_GRID_CELLS) {
    throw new Error(
      `Expected ${TOTAL_GRID_CELLS} grid cells, received ${gridResponse.cells.length}`
    )
  }

  const state = new Uint8Array(TOTAL_GRID_CELLS)
  const spreadProb = new Float32Array(TOTAL_GRID_CELLS)
  const riskMatrix = new Uint8Array(TOTAL_GRID_CELLS)
  const containmentMask = new Uint8Array(TOTAL_GRID_CELLS)
  const cellDetails = new Array(TOTAL_GRID_CELLS)

  for (let i = 0; i < gridResponse.cells.length; i++) {
    const cell = gridResponse.cells[i]
    const row = Number(cell.row)
    const col = Number(cell.col)
    if (!Number.isInteger(row) || !Number.isInteger(col) || row < 0 || row >= GRID_SIZE || col < 0 || col >= GRID_SIZE) {
      throw new Error(`Invalid cell coordinates at index ${i}: (${cell.row}, ${cell.col})`)
    }
    const idx = row * GRID_SIZE + col
    state[idx] = mapFireStateToCode(cell.fire_state)
    spreadProb[idx] =
      typeof cell.predicted_spread_probability === 'number'
        ? cell.predicted_spread_probability
        : 0
    riskMatrix[idx] = mapRiskLevelToCode(cell.risk_level)
    cellDetails[idx] = cell
  }

  const cellSizeMeters =
    computeCellAreaHectares(gridResponse.metadata?.cell_size_meters) !== null
      ? gridResponse.metadata.cell_size_meters
      : computeCellAreaHectares(gridResponse.cell_size_meters) !== null
        ? gridResponse.cell_size_meters
        : null
  const metrics = adaptFireMetrics(null, state, spreadProb, containmentMask, cellSizeMeters)

  return {
    state,
    spreadProb,
    riskMatrix,
    containmentMask,
    cellDetails,
    metrics,
    meta: {
      simulationId: gridResponse.simulation_id,
      currentStep: gridResponse.current_step ?? 0,
      elapsedMinutes: gridResponse.elapsed_minutes ?? 0,
      predictionSource: gridResponse.prediction_source || 'simulation_engine_estimate',
      dataSource: gridResponse.data_source || 'synthetic_demo',
      isDemo: Boolean(gridResponse.is_demo ?? true),
      metadata: gridResponse.metadata || null,
      cellSizeMeters,
      hasGeographicOrigin: hasValidGeographicOrigin(gridResponse.metadata),
    },
  }
}

/**
 * Merge `POST /api/simulations/{id}/step` `changed_cells` delta into existing grid state.
 * Only marks `containmentMask[idx] = 1` when `cell.suppressed === true`.
 */
export function applyChangedCells(prevGrid, stepResponse) {
  if (!prevGrid || !prevGrid.state) {
    throw new Error('Cannot apply changed_cells without an initialized grid')
  }

  const nextState = new Uint8Array(prevGrid.state)
  const nextContainment = new Uint8Array(prevGrid.containmentMask || TOTAL_GRID_CELLS)
  const nextCellDetails = Array.isArray(prevGrid.cellDetails)
    ? [...prevGrid.cellDetails]
    : new Array(TOTAL_GRID_CELLS)

  const changedCells = Array.isArray(stepResponse?.changed_cells)
    ? stepResponse.changed_cells
    : []

  for (const delta of changedCells) {
    const row = Number(delta.row)
    const col = Number(delta.col)
    if (!Number.isInteger(row) || !Number.isInteger(col) || row < 0 || row >= GRID_SIZE || col < 0 || col >= GRID_SIZE) {
      continue
    }
    const idx = row * GRID_SIZE + col
    if (delta.fire_state !== undefined) {
      nextState[idx] = mapFireStateToCode(delta.fire_state)
    }
    if (delta.suppressed === true) {
      nextContainment[idx] = 1
    }
    if (nextCellDetails[idx]) {
      nextCellDetails[idx] = {
        ...nextCellDetails[idx],
        fire_state: delta.fire_state ?? nextCellDetails[idx].fire_state,
      }
    }
  }

  const metrics = adaptFireMetrics(
    stepResponse?.fire_metrics,
    nextState,
    prevGrid.spreadProb,
    nextContainment,
    prevGrid.meta?.cellSizeMeters ?? null
  )

  return {
    ...prevGrid,
    state: nextState,
    containmentMask: nextContainment,
    cellDetails: nextCellDetails,
    metrics,
    meta: {
      ...prevGrid.meta,
      currentStep: stepResponse?.current_step ?? prevGrid.meta?.currentStep ?? 0,
      elapsedMinutes: stepResponse?.elapsed_minutes ?? prevGrid.meta?.elapsedMinutes ?? 0,
      predictionSource:
        stepResponse?.prediction_source || prevGrid.meta?.predictionSource || 'simulation_engine_estimate',
    },
  }
}


export const AI_EXPOSURE_AGGREGATE_STATUSES = Object.freeze([
  'available',
  'partial',
  'unavailable',
  'error',
  'not_applicable',
  'not_run',
])

/**
 * Normalize `ai_assessments.exposure` from `POST /api/simulations/{id}/step`.
 * Preserves null fields, failed-unit errors, and heuristic score honesty.
 */
export function adaptAiExposureAssessments(aiAssessments, currentStep = 0) {
  if (!aiAssessments || typeof aiAssessments !== 'object') {
    return {
      aggregateStatus: 'not_run',
      units: [],
      lastStep: null,
      fetchedAt: null,
    }
  }

  const rawStatus = aiAssessments?.status?.exposure
  const aggregateStatus = AI_EXPOSURE_AGGREGATE_STATUSES.includes(rawStatus)
    ? rawStatus
    : 'not_run'

  const rawExposureMap =
    aiAssessments.exposure && typeof aiAssessments.exposure === 'object' && !Array.isArray(aiAssessments.exposure)
      ? aiAssessments.exposure
      : {}

  let lastStep = null
  let fetchedAt = null

  const units = Object.entries(rawExposureMap).map(([unitId, envelope]) => {
    const env = envelope && typeof envelope === 'object' ? envelope : {}
    const available = env.available === true && env.assessment !== null && typeof env.assessment === 'object'
    const assessment = available ? env.assessment : null

    if (assessment && typeof assessment.simulation_step === 'number') {
      lastStep = lastStep === null ? assessment.simulation_step : Math.max(lastStep, assessment.simulation_step)
    }
    if (typeof env.fetched_at === 'string' && env.fetched_at) {
      if (!fetchedAt || env.fetched_at > fetchedAt) {
        fetchedAt = env.fetched_at
      }
    }

    const assessmentStep =
      assessment && typeof assessment.simulation_step === 'number'
        ? assessment.simulation_step
        : null

    const isStale =
      assessmentStep !== null &&
      typeof currentStep === 'number' &&
      assessmentStep < currentStep

    return {
      unitId,
      available,
      status: typeof env.status === 'string' ? env.status : available ? 'ok' : 'error',
      error: typeof env.error === 'string' ? env.error : null,
      source: typeof env.source === 'string' ? env.source : null,
      fetchedAt: typeof env.fetched_at === 'string' ? env.fetched_at : null,
      meta: env.meta && typeof env.meta === 'object' ? env.meta : null,
      isStale,
      assessment: assessment
        ? {
            incident_id: assessment.incident_id ?? null,
            simulation_step: assessmentStep,
            firefighter_id: assessment.firefighter_id || unitId,
            station_id: assessment.station_id ?? null,
            firefighter_row:
              typeof assessment.firefighter_row === 'number' ? assessment.firefighter_row : null,
            firefighter_col:
              typeof assessment.firefighter_col === 'number' ? assessment.firefighter_col : null,
            firefighter_cell_state: assessment.firefighter_cell_state ?? null,
            in_active_fire:
              typeof assessment.in_active_fire === 'boolean' ? assessment.in_active_fire : null,
            in_burned_cell:
              typeof assessment.in_burned_cell === 'boolean' ? assessment.in_burned_cell : null,
            nearest_active_fire_distance_m:
              typeof assessment.nearest_active_fire_distance_m === 'number'
                ? assessment.nearest_active_fire_distance_m
                : null,
            nearest_active_fire_cell: Array.isArray(assessment.nearest_active_fire_cell)
              ? assessment.nearest_active_fire_cell
              : null,
            predicted_threat_status: assessment.predicted_threat_status ?? null,
            intersects_predicted_threat:
              typeof assessment.intersects_predicted_threat === 'boolean'
                ? assessment.intersects_predicted_threat
                : null,
            wind_speed_mps:
              typeof assessment.wind_speed_mps === 'number' ? assessment.wind_speed_mps : null,
            wind_direction_deg:
              typeof assessment.wind_direction_deg === 'number'
                ? assessment.wind_direction_deg
                : null,
            wind_alignment:
              typeof assessment.wind_alignment === 'number' ? assessment.wind_alignment : null,
            is_downwind_of_fire:
              typeof assessment.is_downwind_of_fire === 'boolean'
                ? assessment.is_downwind_of_fire
                : null,
            exposure_severity: assessment.exposure_severity ?? null,
            heuristic_score:
              typeof assessment.heuristic_score === 'number' ? assessment.heuristic_score : null,
            score_type: assessment.score_type || 'HEURISTIC_RULE_BASED',
            is_calibrated_probability: assessment.is_calibrated_probability === true,
            reason_codes: Array.isArray(assessment.reason_codes) ? assessment.reason_codes : [],
            recommended_precaution: assessment.recommended_precaution ?? null,
            assessment_completeness: assessment.assessment_completeness ?? null,
            missing_data: Array.isArray(assessment.missing_data) ? assessment.missing_data : [],
            limitations: Array.isArray(assessment.limitations) ? assessment.limitations : [],
          }
        : null,
    }
  })

  return {
    aggregateStatus,
    units,
    lastStep,
    fetchedAt,
  }
}


export const AI_IMPACT_AGGREGATE_STATUSES = Object.freeze([
  'available',
  'unavailable',
  'error',
  'not_applicable',
  'not_run',
])

function normalizeZoneReport(zone) {
  if (!zone || typeof zone !== 'object') return null
  const bounds = zone.bounds && typeof zone.bounds === 'object' ? zone.bounds : {}
  const consequences = zone.consequences && typeof zone.consequences === 'object' ? zone.consequences : {}

  return {
    region_id: zone.region_id || 'UNKNOWN-REGION',
    name: zone.name || zone.region_id || 'Unnamed Region',
    category: zone.category || 'unknown',
    is_demo_metadata: Boolean(zone.is_demo_metadata ?? true),
    bounds: {
      row_start: typeof bounds.row_start === 'number' ? bounds.row_start : null,
      row_end: typeof bounds.row_end === 'number' ? bounds.row_end : null,
      col_start: typeof bounds.col_start === 'number' ? bounds.col_start : null,
      col_end: typeof bounds.col_end === 'number' ? bounds.col_end : null,
    },
    priority_weight: typeof zone.priority_weight === 'number' ? zone.priority_weight : null,
    classification: zone.classification || 'unaffected',
    burning_cells: typeof zone.burning_cells === 'number' ? zone.burning_cells : 0,
    burned_cells: typeof zone.burned_cells === 'number' ? zone.burned_cells : 0,
    predicted_threat_cells:
      typeof zone.predicted_threat_cells === 'number' ? zone.predicted_threat_cells : 0,
    max_predicted_spread_probability:
      typeof zone.max_predicted_spread_probability === 'number'
        ? zone.max_predicted_spread_probability
        : null,
    distance_to_active_fire_cells:
      typeof zone.distance_to_active_fire_cells === 'number'
        ? zone.distance_to_active_fire_cells
        : null,
    distance_to_active_fire_meters:
      typeof zone.distance_to_active_fire_meters === 'number'
        ? zone.distance_to_active_fire_meters
        : null,
    consequences: {
      environmental: consequences.environmental || null,
      human_and_residential: consequences.human_and_residential || null,
      infrastructure: consequences.infrastructure || null,
      smoke_and_air_quality: consequences.smoke_and_air_quality || null,
    },
  }
}

/**
 * Unwrap `{ ok: true, data: BackendImpactAssessment }` (or accept unwrapped assessment)
 * and normalize all regions and limitation notices without fabricating missing data.
 */
export function adaptBackendImpactAssessment(rawResponse) {
  if (!rawResponse || typeof rawResponse !== 'object') {
    return null
  }
  const data =
    rawResponse.ok === true && rawResponse.data && typeof rawResponse.data === 'object'
      ? rawResponse.data
      : rawResponse.assessment_id
        ? rawResponse
        : null

  if (!data) {
    return null
  }

  const normalizeList = (list) =>
    Array.isArray(list) ? list.map(normalizeZoneReport).filter(Boolean) : []

  const summary = data.summary && typeof data.summary === 'object' ? data.summary : {}

  return {
    assessment_id: data.assessment_id || null,
    simulation_id: data.simulation_id || null,
    incident_id: data.incident_id || null,
    step: typeof data.step === 'number' ? data.step : 0,
    elapsed_minutes: typeof data.elapsed_minutes === 'number' ? data.elapsed_minutes : 0,
    overall_severity: data.overall_severity || null,
    prediction_source: data.prediction_source || 'simulation_engine_estimate',
    thresholds: data.thresholds || null,
    data_completeness_notice: data.data_completeness_notice || null,
    authority_disclaimer: data.authority_disclaimer || null,
    created_at: data.created_at || null,
    summary: {
      total_burning_cells:
        typeof summary.total_burning_cells === 'number' ? summary.total_burning_cells : 0,
      total_burned_cells:
        typeof summary.total_burned_cells === 'number' ? summary.total_burned_cells : 0,
      total_burned_area_hectares:
        typeof summary.total_burned_area_hectares === 'number'
          ? summary.total_burned_area_hectares
          : 0,
      currently_affected_count:
        typeof summary.currently_affected_count === 'number'
          ? summary.currently_affected_count
          : 0,
      predicted_affected_count:
        typeof summary.predicted_affected_count === 'number'
          ? summary.predicted_affected_count
          : 0,
      potentially_vulnerable_count:
        typeof summary.potentially_vulnerable_count === 'number'
          ? summary.potentially_vulnerable_count
          : 0,
    },
    currently_affected_regions: normalizeList(data.currently_affected_regions),
    predicted_affected_regions: normalizeList(data.predicted_affected_regions),
    potentially_vulnerable_regions: normalizeList(data.potentially_vulnerable_regions),
    all_regions: normalizeList(data.all_regions),
  }
}

/**
 * Normalize supplementary `ai_assessments.regional_impact` from `POST /step`.
 * Never substitutes LOW severity when AI is unavailable or errored.
 */
export function adaptAiRegionalImpact(aiAssessments, currentStep = 0) {
  if (!aiAssessments || typeof aiAssessments !== 'object') {
    return {
      aggregateStatus: 'not_run',
      available: false,
      status: 'not_run',
      error: null,
      fetchedAt: null,
      source: null,
      meta: null,
      isStale: false,
      assessment: null,
    }
  }

  const rawAggStatus = aiAssessments?.status?.impact
  const aggregateStatus = AI_IMPACT_AGGREGATE_STATUSES.includes(rawAggStatus)
    ? rawAggStatus
    : 'not_run'

  const env =
    aiAssessments.regional_impact && typeof aiAssessments.regional_impact === 'object'
      ? aiAssessments.regional_impact
      : null

  if (!env) {
    return {
      aggregateStatus,
      available: false,
      status: aggregateStatus,
      error: null,
      fetchedAt: null,
      source: null,
      meta: null,
      isStale: false,
      assessment: null,
    }
  }

  const available = env.available === true && env.assessment !== null && typeof env.assessment === 'object'
  const a = available ? env.assessment : null
  const assessmentStep = a && typeof a.simulation_step === 'number' ? a.simulation_step : null
  const isStale =
    assessmentStep !== null &&
    typeof currentStep === 'number' &&
    assessmentStep < currentStep

  return {
    aggregateStatus,
    available,
    status: typeof env.status === 'string' ? env.status : available ? 'ok' : 'error',
    error: typeof env.error === 'string' ? env.error : null,
    fetchedAt: typeof env.fetched_at === 'string' ? env.fetched_at : null,
    source: typeof env.source === 'string' ? env.source : null,
    meta: env.meta && typeof env.meta === 'object' ? env.meta : null,
    isStale,
    assessment: a
      ? {
          incident_id: a.incident_id ?? null,
          simulation_step: assessmentStep,
          grid_burning_cells_count:
            typeof a.grid_burning_cells_count === 'number' ? a.grid_burning_cells_count : 0,
          grid_burned_cells_count:
            typeof a.grid_burned_cells_count === 'number' ? a.grid_burned_cells_count : 0,
          grid_affected_area_ha:
            typeof a.grid_affected_area_ha === 'number' ? a.grid_affected_area_ha : 0,
          predicted_threat_status: a.predicted_threat_status ?? null,
          predicted_threatened_cells_count:
            typeof a.predicted_threatened_cells_count === 'number'
              ? a.predicted_threatened_cells_count
              : null,
          region_assessments: Array.isArray(a.region_assessments) ? a.region_assessments : [],
          assessment_completeness: a.assessment_completeness ?? 'INCOMPLETE',
          missing_data: Array.isArray(a.missing_data) ? a.missing_data : [],
          limitations: Array.isArray(a.limitations) ? a.limitations : [],
        }
      : null,
  }
}


export function adaptBackendAlert(alert) {
  if (!alert || typeof alert !== 'object') return null
  const loc = alert.location && typeof alert.location === 'object' ? alert.location : {}

  return {
    alert_id: alert.alert_id || 'UNKNOWN-ALERT',
    incident_id: alert.incident_id || '',
    firefighter_id: alert.firefighter_id || 'UNKNOWN-UNIT',
    assigned_station: alert.station_id || 'Unassigned',
    row: typeof loc.row === 'number' ? loc.row : null,
    col: typeof loc.col === 'number' ? loc.col : null,
    alert_severity: alert.severity || 'LOW',
    distance_to_fire_meters:
      typeof alert.distance_to_fire_meters === 'number' ? alert.distance_to_fire_meters : null,
    alert_reason: alert.risk_reason || alert.message || 'Alert reason unavailable',
    recommended_precaution: alert.recommended_action || 'No recommended action provided',
    acknowledgement_status:
      alert.acknowledgement_status === 'acknowledged' ? 'acknowledged' : 'unacknowledged',
    acknowledged_by: alert.acknowledged_by ?? null,
    acknowledged_at: alert.acknowledged_at ?? null,
    timestamp: alert.created_at || null,
  }
}

export function adaptBackendAlerts(rawResponse) {
  const list = Array.isArray(rawResponse)
    ? rawResponse
    : rawResponse && Array.isArray(rawResponse.data)
      ? rawResponse.data
      : []

  return list.map(adaptBackendAlert).filter(Boolean)
}

function formatEvidenceObject(evidence) {
  if (Array.isArray(evidence)) {
    return evidence.map((item) => String(item))
  }
  if (!evidence || typeof evidence !== 'object') {
    return []
  }
  const lines = []
  if (evidence.classification) {
    lines.push(`Classification: ${evidence.classification}`)
  }
  if (typeof evidence.burning_cells === 'number') {
    lines.push(`Burning cells: ${evidence.burning_cells}`)
  }
  if (typeof evidence.total_burning_cells === 'number') {
    lines.push(`Total burning cells: ${evidence.total_burning_cells}`)
  }
  if (typeof evidence.burned_cells === 'number') {
    lines.push(`Burned cells: ${evidence.burned_cells}`)
  }
  if (typeof evidence.total_burned_area_hectares === 'number') {
    lines.push(`Total burned area: ${evidence.total_burned_area_hectares} ha`)
  }
  if (typeof evidence.predicted_threat_cells === 'number') {
    lines.push(`Predicted threat cells: ${evidence.predicted_threat_cells}`)
  }
  if (typeof evidence.max_predicted_spread_probability === 'number') {
    lines.push(
      `Max spread probability (${evidence.prediction_source || 'estimate'}): ${evidence.max_predicted_spread_probability}`
    )
  }
  if (typeof evidence.distance_to_active_fire_meters === 'number') {
    lines.push(`Distance to active fire: ${evidence.distance_to_active_fire_meters} m`)
  }
  if (evidence.is_demo_metadata === true) {
    lines.push('Zone metadata is unverified demonstration metadata.')
  }
  return lines
}

export function adaptBackendRecommendation(rec) {
  if (!rec || typeof rec !== 'object') return null

  return {
    recommendation_id: rec.action_id || rec.recommendation_id || 'UNKNOWN-REC',
    incident_id: rec.incident_id || '',
    region_id: rec.region_id || '',
    priority: rec.priority || 'LOW',
    action_title: rec.recommended_action || rec.action_title || 'Untitled recommendation',
    status: rec.status || 'proposed',
    reason: rec.reason || '',
    supporting_evidence: formatEvidenceObject(rec.supporting_evidence),
    expected_benefit: rec.expected_benefit || '',
    potential_consequences:
      rec.potential_consequence_if_delayed || rec.potential_consequences || '',
    authority_note: rec.authority_note || null,
    updated_by: rec.updated_by ?? null,
    timestamp: rec.created_at || rec.timestamp || null,
  }
}

export function adaptBackendRecommendations(rawResponse) {
  const list = Array.isArray(rawResponse)
    ? rawResponse
    : rawResponse && Array.isArray(rawResponse.data)
      ? rawResponse.data
      : []

  return list.map(adaptBackendRecommendation).filter(Boolean)
}


export function adaptBackendUnits(rawResponse) {
  const list = Array.isArray(rawResponse)
    ? rawResponse
    : rawResponse && Array.isArray(rawResponse.data)
      ? rawResponse.data
      : []

  return list
    .filter((u) => u && typeof u === 'object')
    .map((u) => ({
      unit_id: u.unit_id || 'UNKNOWN-UNIT',
      callsign: u.callsign || u.unit_id || 'Unknown',
      station_id: u.station_id ?? null,
      row: typeof u.row === 'number' ? u.row : null,
      col: typeof u.col === 'number' ? u.col : null,
      status: u.status || 'unknown',
      capacity: typeof u.capacity === 'number' ? u.capacity : null,
      remaining_resource:
        typeof u.remaining_resource === 'number' ? u.remaining_resource : null,
      movement_range: typeof u.movement_range === 'number' ? u.movement_range : null,
      cooldown_remaining:
        typeof u.cooldown_remaining === 'number' ? u.cooldown_remaining : 0,
      assignment: u.assignment && typeof u.assignment === 'object' ? u.assignment : null,
      total_travel_distance:
        typeof u.total_travel_distance === 'number' ? u.total_travel_distance : 0,
      total_resource_consumed:
        typeof u.total_resource_consumed === 'number' ? u.total_resource_consumed : 0,
    }))
}

export function adaptBackendStations(rawResponse) {
  const list = Array.isArray(rawResponse)
    ? rawResponse
    : rawResponse && Array.isArray(rawResponse.data)
      ? rawResponse.data
      : []

  return list
    .filter((s) => s && typeof s === 'object')
    .map((s) => ({
      station_id: s.station_id || 'UNKNOWN-STN',
      station_name: s.station_name || s.station_id || 'Unnamed Station',
      row: typeof s.location?.row === 'number' ? s.location.row : null,
      col: typeof s.location?.col === 'number' ? s.location.col : null,
      total_personnel: typeof s.total_personnel === 'number' ? s.total_personnel : 0,
      available_personnel:
        typeof s.available_personnel === 'number' ? s.available_personnel : 0,
      deployed_personnel:
        typeof s.deployed_personnel === 'number' ? s.deployed_personnel : 0,
      station_status: s.station_status || 'unknown',
      is_demo: Boolean(s.is_demo ?? true),
      created_at: s.created_at || null,
    }))
}

export function adaptBackendDispatchPlan(plan) {
  if (!plan || typeof plan !== 'object') return null

  return {
    dispatch_id: plan.dispatch_id || 'UNKNOWN-DSP',
    simulation_id: plan.simulation_id || null,
    incident_id: plan.incident_id || '',
    incident_location: plan.incident_location || null,
    incident_severity: plan.incident_severity || 'HIGH',
    nearest_station: plan.nearest_station ?? null,
    supporting_stations: Array.isArray(plan.supporting_stations)
      ? plan.supporting_stations
      : [],
    assigned_units: Array.isArray(plan.assigned_units) ? plan.assigned_units : [],
    personnel_required:
      typeof plan.personnel_required === 'number' ? plan.personnel_required : 0,
    personnel_assigned:
      typeof plan.personnel_assigned === 'number' ? plan.personnel_assigned : 0,
    personnel_requested:
      typeof plan.personnel_requested === 'number' ? plan.personnel_requested : 0,
    remaining_shortage:
      typeof plan.remaining_shortage === 'number' ? plan.remaining_shortage : 0,
    approval_status: plan.approval_status || 'pending_approval',
    requires_human_approval: Boolean(plan.requires_human_approval ?? true),
    approved_by: plan.approved_by ?? null,
    approved_at: plan.approved_at ?? null,
    notes: plan.notes || '',
    created_at: plan.created_at || null,
  }
}

export function adaptBackendDispatchPlans(rawResponse) {
  const list = Array.isArray(rawResponse)
    ? rawResponse
    : rawResponse && Array.isArray(rawResponse.data)
      ? rawResponse.data
      : []

  return list.map(adaptBackendDispatchPlan).filter(Boolean)
}


/**
 * Derive and validate dispatch incident coordinates (0..63) for Live Mode.
 * Priority:
 * 1. Explicit operator input (both row and col must be integers in 0..63).
 * 2. Selected live alert coordinates (if valid integers in 0..63).
 * 3. Unambiguous single active burning cell in authoritative liveGrid.state.
 * Never falls back to hardcoded or demonstration coordinates.
 */
export function resolveDispatchCoordinates({
  explicitRow,
  explicitCol,
  selectedAlert = null,
  liveGrid = null,
} = {}) {
  const hasExplicitRow = explicitRow !== '' && explicitRow !== null && explicitRow !== undefined
  const hasExplicitCol = explicitCol !== '' && explicitCol !== null && explicitCol !== undefined

  if (hasExplicitRow || hasExplicitCol) {
    const r = Number(explicitRow)
    const c = Number(explicitCol)
    if (
      !hasExplicitRow ||
      !hasExplicitCol ||
      !Number.isInteger(r) ||
      !Number.isInteger(c) ||
      r < 0 ||
      r >= GRID_SIZE ||
      c < 0 ||
      c >= GRID_SIZE
    ) {
      return {
        valid: false,
        row: null,
        col: null,
        source: null,
        error: `Incident row and column must be integers between 0 and ${GRID_SIZE - 1}.`,
      }
    }
    return { valid: true, row: r, col: c, source: 'operator_input', error: null }
  }

  if (
    selectedAlert &&
    Number.isInteger(selectedAlert.row) &&
    Number.isInteger(selectedAlert.col) &&
    selectedAlert.row >= 0 &&
    selectedAlert.row < GRID_SIZE &&
    selectedAlert.col >= 0 &&
    selectedAlert.col < GRID_SIZE
  ) {
    return {
      valid: true,
      row: selectedAlert.row,
      col: selectedAlert.col,
      source: 'selected_alert',
      error: null,
    }
  }

  if (liveGrid?.state && typeof liveGrid.state.length === 'number') {
    const burningCoords = []
    for (let idx = 0; idx < liveGrid.state.length; idx++) {
      if (liveGrid.state[idx] === 1) {
        burningCoords.push({
          row: Math.floor(idx / GRID_SIZE),
          col: idx % GRID_SIZE,
        })
        if (burningCoords.length > 1) break
      }
    }
    if (burningCoords.length === 1) {
      return {
        valid: true,
        row: burningCoords[0].row,
        col: burningCoords[0].col,
        source: 'authoritative_grid',
        error: null,
      }
    }
  }

  return {
    valid: false,
    row: null,
    col: null,
    source: null,
    error:
      'Valid incident row and column (0–63) are required. Select an alert or enter coordinates.',
  }
}
