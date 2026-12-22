import { describe, expect, it } from 'vitest'
import {
  TOTAL_GRID_CELLS,
  adaptAiExposureAssessments,
  adaptAiRegionalImpact,
  adaptBackendAlerts,
  adaptBackendDispatchPlans,
  adaptBackendImpactAssessment,
  adaptBackendRecommendations,
  adaptBackendStations,
  adaptBackendUnits,
  adaptGridSnapshot,
  applyChangedCells,
  hasValidGeographicOrigin,
  mapFireStateToCode,
  resolveDispatchCoordinates,
} from '../adapters'

function make4096Cells(overrides = {}) {
  const cells = []
  for (let r = 0; r < 64; r++) {
    for (let c = 0; c < 64; c++) {
      const key = `${r},${c}`
      cells.push({
        row: r,
        col: c,
        fire_state: overrides[key]?.fire_state ?? 'unburned',
        predicted_spread_probability: overrides[key]?.predicted_spread_probability ?? 0.0,
        risk_level: overrides[key]?.risk_level ?? 'none',
        elevation_m: 1800,
        slope_degrees: 10,
        vegetation_density: 0.78,
        moisture: 0.24,
        wind_speed: 9.5,
        wind_direction_degrees: 80,
      })
    }
  }
  return cells
}

describe('api/adapters', () => {
  it('maps all five backend fire states explicitly', () => {
    expect(mapFireStateToCode('unburned')).toBe(0)
    expect(mapFireStateToCode('burning')).toBe(1)
    expect(mapFireStateToCode('burned')).toBe(2)
    expect(mapFireStateToCode('non_fuel')).toBe(3)
    expect(mapFireStateToCode('uninitialized')).toBe(4)
  })

  it('requires exactly 4096 cells and indexes row-major with zeroed containmentMask', () => {
    expect(() => adaptGridSnapshot({ cells: [] })).toThrow('Expected 4096 grid cells')

    const snapshot = adaptGridSnapshot({
      simulation_id: 'SIM-1',
      current_step: 0,
      elapsed_minutes: 0,
      prediction_source: 'simulation_engine_estimate',
      data_source: 'synthetic_demo',
      is_demo: true,
      metadata: { rows: 64, cols: 64, cell_size_meters: 100, crs: null, origin: null },
      cells: make4096Cells({
        '30,24': { fire_state: 'burning', risk_level: 'critical', predicted_spread_probability: 0.8 },
        '1,2': { fire_state: 'non_fuel' },
        '2,3': { fire_state: 'uninitialized' },
      }),
    })

    expect(snapshot.state).toHaveLength(TOTAL_GRID_CELLS)
    expect(snapshot.state[30 * 64 + 24]).toBe(1)
    expect(snapshot.state[1 * 64 + 2]).toBe(3)
    expect(snapshot.state[2 * 64 + 3]).toBe(4)
    expect(snapshot.riskMatrix[30 * 64 + 24]).toBe(3)
    expect(snapshot.spreadProb[30 * 64 + 24]).toBeCloseTo(0.8, 4)
    expect(snapshot.containmentMask.every((v) => v === 0)).toBe(true)
    expect(snapshot.meta.hasGeographicOrigin).toBe(false)
  })

  it('merges changed_cells deltas and tracks suppressed: true without fabricating others', () => {
    const initial = adaptGridSnapshot({
      simulation_id: 'SIM-1',
      metadata: { crs: null, origin: null },
      cells: make4096Cells({ '30,24': { fire_state: 'burning' } }),
    })

    const next = applyChangedCells(initial, {
      current_step: 1,
      elapsed_minutes: 10,
      prediction_source: 'simulation_engine_estimate',
      fire_metrics: {
        total_burning_cells: 1,
        total_burned_cells: 1,
        total_burned_area_hectares: 1.0,
        suppressed_cells: 1,
        containment_time_minutes: null,
      },
      changed_cells: [
        { row: 30, col: 24, fire_state: 'burned', suppressed: true },
        { row: 30, col: 25, fire_state: 'burning' },
      ],
    })

    expect(next.state[30 * 64 + 24]).toBe(2)
    expect(next.containmentMask[30 * 64 + 24]).toBe(1)
    expect(next.state[30 * 64 + 25]).toBe(1)
    expect(next.containmentMask[30 * 64 + 25]).toBe(0)
    expect(next.metrics.containedCells).toBe(1)
    expect(next.metrics.activeCells).toBe(1)
    expect(next.meta.currentStep).toBe(1)
  })

  it('validates geographic origin presence accurately', () => {
    expect(hasValidGeographicOrigin(null)).toBe(false)
    expect(hasValidGeographicOrigin({ crs: null, origin: null })).toBe(false)
    expect(hasValidGeographicOrigin({ crs: 'EPSG:32643', origin: [11.4, 76.6] })).toBe(true)
  })

  it('normalizes ai_assessments.exposure across all six aggregate statuses and preserves nulls', () => {
    expect(adaptAiExposureAssessments(null, 0).aggregateStatus).toBe('not_run')

    for (const status of ['available', 'partial', 'unavailable', 'error', 'not_applicable', 'not_run']) {
      const adapted = adaptAiExposureAssessments({ status: { exposure: status }, exposure: {} }, 1)
      expect(adapted.aggregateStatus).toBe(status)
    }

    const partial = adaptAiExposureAssessments(
      {
        status: { exposure: 'partial' },
        exposure: {
          'FF-01': {
            available: true,
            status: 'ok',
            error: null,
            fetched_at: '2026-12-21T10:15:00Z',
            assessment: {
              incident_id: 'SIM-1',
              simulation_step: 1,
              firefighter_id: 'FF-01',
              station_id: 'STN-NORTH',
              firefighter_row: 22,
              firefighter_col: 20,
              firefighter_cell_state: 'UNBURNED',
              in_active_fire: false,
              in_burned_cell: false,
              nearest_active_fire_distance_m: null,
              nearest_active_fire_cell: null,
              predicted_threat_status: 'MISSING',
              intersects_predicted_threat: null,
              wind_speed_mps: null,
              wind_direction_deg: null,
              wind_alignment: null,
              is_downwind_of_fire: null,
              exposure_severity: 'MODERATE',
              heuristic_score: 0.42,
              score_type: 'HEURISTIC_RULE_BASED',
              is_calibrated_probability: false,
              reason_codes: ['MISSING_PREDICTION'],
              recommended_precaution: 'Hold perimeter',
              assessment_completeness: 'PARTIAL',
              missing_data: ['predicted_threatened_cells'],
              limitations: ['Heuristic rule-based score only.'],
            },
          },
          'FF-02': {
            available: false,
            status: 'timeout',
            error: 'AI service timed out after 3.0s',
            assessment: null,
          },
        },
      },
      2
    )

    expect(partial.aggregateStatus).toBe('partial')
    expect(partial.lastStep).toBe(1)
    expect(partial.units).toHaveLength(2)
    expect(partial.units[0].isStale).toBe(true)
    expect(partial.units[0].assessment.nearest_active_fire_distance_m).toBeNull()
    expect(partial.units[0].assessment.is_downwind_of_fire).toBeNull()
    expect(partial.units[1].available).toBe(false)
    expect(partial.units[1].status).toBe('timeout')
    expect(partial.units[1].assessment).toBeNull()
  })

  it('unwraps backend impact assessment and normalizes ai_assessments.regional_impact statuses', () => {
    const adaptedBackend = adaptBackendImpactAssessment({
      ok: true,
      data: {
        assessment_id: 'IMP-1234',
        simulation_id: 'SIM-1',
        incident_id: 'INC-SIM-1',
        step: 2,
        elapsed_minutes: 20,
        overall_severity: 'HIGH',
        prediction_source: 'simulation_engine_estimate',
        data_completeness_notice: 'Simulated only.',
        authority_disclaimer: 'Decision support only.',
        summary: {
          total_burning_cells: 4,
          total_burned_cells: 1,
          total_burned_area_hectares: 1.0,
          currently_affected_count: 1,
          predicted_affected_count: 0,
          potentially_vulnerable_count: 0,
        },
        currently_affected_regions: [
          {
            region_id: 'ZONE-C',
            name: 'Valley',
            category: 'residential',
            is_demo_metadata: true,
            bounds: { row_start: 20, row_end: 30, col_start: 20, col_end: 30 },
            classification: 'currently_affected',
            burning_cells: 4,
            burned_cells: 1,
            predicted_threat_cells: 0,
            max_predicted_spread_probability: 0.65,
            distance_to_active_fire_cells: null,
            distance_to_active_fire_meters: null,
            consequences: {
              human_and_residential: { population_count: null },
              infrastructure: { road_accessibility: 'unverified_no_road_graph' },
              smoke_and_air_quality: { data_status: 'unmodelled' },
            },
          },
        ],
        predicted_affected_regions: [],
        potentially_vulnerable_regions: [],
        all_regions: [],
      },
    })

    expect(adaptedBackend.assessment_id).toBe('IMP-1234')
    expect(adaptedBackend.currently_affected_regions).toHaveLength(1)
    expect(adaptedBackend.currently_affected_regions[0].consequences.human_and_residential.population_count).toBeNull()
    expect(adaptedBackend.predicted_affected_regions).toEqual([])

    expect(adaptAiRegionalImpact(null, 0).aggregateStatus).toBe('not_run')
    for (const s of ['available', 'unavailable', 'error', 'not_applicable', 'not_run']) {
      expect(adaptAiRegionalImpact({ status: { impact: s }, regional_impact: null }, 1).aggregateStatus).toBe(s)
    }

    const aiImp = adaptAiRegionalImpact(
      {
        status: { impact: 'available' },
        regional_impact: {
          available: true,
          status: 'ok',
          error: null,
          fetched_at: '2026-12-21T10:15:00Z',
          assessment: {
            incident_id: 'SIM-1',
            simulation_step: 1,
            grid_burning_cells_count: 4,
            grid_burned_cells_count: 0,
            grid_affected_area_ha: 4.0,
            predicted_threat_status: 'AVAILABLE',
            predicted_threatened_cells_count: 6,
            region_assessments: [
              {
                region_id: 'ZONE-C',
                region_type: 'RESIDENTIAL',
                already_affected_cells_count: 4,
                already_affected_area_ha: 4.0,
                currently_threatened_cells_count: 6,
                currently_threatened_area_ha: 6.0,
                exposure_classification: 'PARTIALLY_AFFECTED',
                asset_assessment_complete: false,
                supporting_evidence: ['4 burning cells'],
                reason_codes: ['DEMO_ASSET_METADATA_UNVERIFIED'],
              },
            ],
            assessment_completeness: 'INCOMPLETE',
            missing_data: ['verified_regional_asset_data'],
            limitations: ['Demo metadata only.'],
          },
        },
      },
      2
    )

    expect(aiImp.available).toBe(true)
    expect(aiImp.isStale).toBe(true)
    expect(aiImp.assessment.region_assessments[0].asset_assessment_complete).toBe(false)
  })

  it('adapts backend alerts and recommendations including empty lists and supporting_evidence objects', () => {
    expect(adaptBackendAlerts({ ok: true, data: [] })).toEqual([])
    expect(adaptBackendRecommendations({ ok: true, data: [] })).toEqual([])

    const alerts = adaptBackendAlerts({
      ok: true,
      data: [
        {
          alert_id: 'ALT-100',
          incident_id: 'INC-SIM-1',
          firefighter_id: 'FF-01',
          station_id: 'STN-NORTH',
          severity: 'HIGH',
          location: { row: 22, col: 20 },
          distance_to_fire_meters: 350,
          risk_reason: 'Proximity alert',
          recommended_action: 'Maintain egress',
          created_at: '2026-12-22T06:00:00Z',
          acknowledgement_status: 'unacknowledged',
          acknowledged_by: null,
          acknowledged_at: null,
        },
      ],
    })
    expect(alerts).toHaveLength(1)
    expect(alerts[0].alert_severity).toBe('HIGH')
    expect(alerts[0].assigned_station).toBe('STN-NORTH')
    expect(alerts[0].row).toBe(22)

    const recs = adaptBackendRecommendations({
      ok: true,
      data: [
        {
          action_id: 'REC-100',
          incident_id: 'INC-SIM-1',
          region_id: 'ZONE-C',
          priority: 'CRITICAL',
          recommended_action: 'Deploy flank team',
          reason: '4 burning cells',
          supporting_evidence: {
            classification: 'currently_affected',
            burning_cells: 4,
            is_demo_metadata: true,
          },
          expected_benefit: 'Contains spread',
          potential_consequence_if_delayed: 'Escalation',
          authority_note: 'Decision support only',
          status: 'proposed',
          updated_by: null,
          created_at: '2026-12-22T06:00:00Z',
        },
      ],
    })
    expect(recs).toHaveLength(1)
    expect(recs[0].recommendation_id).toBe('REC-100')
    expect(recs[0].action_title).toBe('Deploy flank team')
    expect(recs[0].supporting_evidence).toContain('Burning cells: 4')
  })

  it('adapts backend units, stations, and multi-station dispatch plans', () => {
    const units = adaptBackendUnits({
      ok: true,
      data: [
        {
          unit_id: 'FF-01',
          callsign: 'Engine 01',
          station_id: 'STN-NORTH',
          row: 22,
          col: 20,
          status: 'available',
          capacity: 100,
          remaining_resource: 85,
          assignment: null,
        },
      ],
    })
    expect(units[0]).toMatchObject({
      unit_id: 'FF-01',
      callsign: 'Engine 01',
      remaining_resource: 85,
    })

    const stations = adaptBackendStations({
      ok: true,
      data: [
        {
          station_id: 'STN-NORTH',
          station_name: 'North Base',
          location: { row: 10, col: 15 },
          total_personnel: 16,
          available_personnel: 12,
          deployed_personnel: 4,
          station_status: 'operational',
          is_demo: true,
        },
      ],
    })
    expect(stations[0]).toMatchObject({
      station_id: 'STN-NORTH',
      row: 10,
      col: 15,
      available_personnel: 12,
    })

    const plans = adaptBackendDispatchPlans({
      ok: true,
      data: [
        {
          dispatch_id: 'DSP-1',
          incident_id: 'INC-1',
          incident_severity: 'HIGH',
          personnel_required: 12,
          personnel_requested: 12,
          personnel_assigned: 0,
          remaining_shortage: 0,
          approval_status: 'pending_approval',
          supporting_stations: [{ station_id: 'STN-NORTH', personnel_requested: 12 }],
          assigned_units: ['FF-01'],
        },
      ],
    })
    expect(plans[0].approval_status).toBe('pending_approval')
    expect(plans[0].assigned_units).toEqual(['FF-01'])
  })

  it('resolves dispatch coordinates from explicit input, selected alert, or single burning cell, and rejects ambiguous/missing cases', () => {
    expect(
      resolveDispatchCoordinates({ explicitRow: 12, explicitCol: 34 })
    ).toEqual({ valid: true, row: 12, col: 34, source: 'operator_input', error: null })

    expect(
      resolveDispatchCoordinates({ explicitRow: 70, explicitCol: 10 }).valid
    ).toBe(false)

    expect(
      resolveDispatchCoordinates({ selectedAlert: { alert_id: 'A1', row: 5, col: 9 } })
    ).toEqual({ valid: true, row: 5, col: 9, source: 'selected_alert', error: null })

    const singleFire = new Uint8Array(TOTAL_GRID_CELLS)
    singleFire[10 * 64 + 20] = 1
    expect(
      resolveDispatchCoordinates({ liveGrid: { state: singleFire } })
    ).toEqual({ valid: true, row: 10, col: 20, source: 'authoritative_grid', error: null })

    const multiFire = new Uint8Array(TOTAL_GRID_CELLS)
    multiFire[10 * 64 + 20] = 1
    multiFire[11 * 64 + 21] = 1
    expect(
      resolveDispatchCoordinates({ liveGrid: { state: multiFire } }).valid
    ).toBe(false)

    expect(
      resolveDispatchCoordinates({ liveGrid: { state: new Uint8Array(TOTAL_GRID_CELLS) } }).valid
    ).toBe(false)
  })
})
