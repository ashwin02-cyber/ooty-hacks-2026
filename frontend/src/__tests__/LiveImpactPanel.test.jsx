import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import LiveImpactPanel from '../components/impact/LiveImpactPanel'
import { adaptAiRegionalImpact, adaptBackendImpactAssessment } from '../api/adapters'

describe('LiveImpactPanel', () => {
  it('renders backend impact limitations explicitly and handles empty region arrays', () => {
    const backendImpact = adaptBackendImpactAssessment({
      ok: true,
      data: {
        assessment_id: 'IMP-1',
        simulation_id: 'SIM-1',
        incident_id: 'INC-SIM-1',
        step: 1,
        elapsed_minutes: 10,
        overall_severity: 'HIGH',
        prediction_source: 'simulation_engine_estimate',
        data_completeness_notice: 'Simulated only.',
        authority_disclaimer: 'Authorised officials only.',
        summary: {
          total_burning_cells: 2,
          total_burned_cells: 0,
          total_burned_area_hectares: 0,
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
            burning_cells: 2,
            burned_cells: 0,
            predicted_threat_cells: 0,
            max_predicted_spread_probability: 0.4,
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

    render(
      <LiveImpactPanel
        backendImpact={backendImpact}
        aiImpact={adaptAiRegionalImpact(null, 1)}
        currentStep={1}
      />
    )

    expect(screen.getByText('Population data unavailable')).toBeInTheDocument()
    expect(screen.getByText('Road accessibility unverified')).toBeInTheDocument()
    expect(screen.getByText('Smoke and air quality not modelled')).toBeInTheDocument()
    expect(screen.getByText('Unverified demo metadata')).toBeInTheDocument()
    expect(screen.getByText('Engine spread est.')).toBeInTheDocument()
    expect(screen.getAllByText('No regions in this category.').length).toBe(2)
    expect(screen.getByTestId('ai-impact-status')).toHaveTextContent('Not run')
  })

  it('renders AI regional impact unavailable/error without substituting LOW severity and shows stale badge', () => {
    const { rerender } = render(
      <LiveImpactPanel
        backendImpact={null}
        aiImpact={adaptAiRegionalImpact({ status: { impact: 'unavailable' }, regional_impact: { available: false, status: 'unavailable', error: 'AI down', assessment: null } }, 1)}
        currentStep={1}
      />
    )
    expect(screen.getByTestId('ai-impact-status')).toHaveTextContent('Unavailable')
    expect(screen.getByRole('alert')).toHaveTextContent('AI down')
    expect(screen.queryByText('LOW')).not.toBeInTheDocument()

    rerender(
      <LiveImpactPanel
        backendImpact={null}
        aiImpact={adaptAiRegionalImpact(
          {
            status: { impact: 'available' },
            regional_impact: {
              available: true,
              status: 'ok',
              error: null,
              fetched_at: '2026-12-21T10:10:00Z',
              assessment: {
                incident_id: 'SIM-1',
                simulation_step: 1,
                grid_burning_cells_count: 2,
                grid_burned_cells_count: 0,
                grid_affected_area_ha: 2.0,
                predicted_threat_status: 'AVAILABLE',
                predicted_threatened_cells_count: 3,
                region_assessments: [
                  {
                    region_id: 'ZONE-C',
                    region_type: 'RESIDENTIAL',
                    already_affected_cells_count: 2,
                    already_affected_area_ha: 2.0,
                    currently_threatened_cells_count: 3,
                    currently_threatened_area_ha: 3.0,
                    exposure_classification: 'PARTIALLY_AFFECTED',
                    asset_assessment_complete: false,
                    supporting_evidence: ['2 cells burning'],
                    reason_codes: ['DEMO_ASSET_METADATA_UNVERIFIED'],
                  },
                ],
                assessment_completeness: 'INCOMPLETE',
                missing_data: ['verified_regional_asset_data'],
                limitations: ['Demo zones only.'],
              },
            },
          },
          3
        )}
        currentStep={3}
      />
    )

    expect(screen.getByTestId('ai-impact-status')).toHaveTextContent('Available · Stale (T+01)')
    expect(screen.getAllByText(/Regional asset assessment incomplete/i).length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText(/verified_regional_asset_data/)).toBeInTheDocument()
  })

  it('triggers Re-assess Impact callback and displays loading/error states', async () => {
    const user = userEvent.setup()
    const onReassess = vi.fn()
    const { rerender } = render(
      <LiveImpactPanel
        backendImpact={null}
        aiImpact={adaptAiRegionalImpact(null, 0)}
        loading={false}
        error="Impact error"
        onReassessImpact={onReassess}
      />
    )

    expect(screen.getByRole('alert')).toHaveTextContent('Impact error')
    await user.click(screen.getByRole('button', { name: 'Re-assess Impact' }))
    expect(onReassess).toHaveBeenCalledTimes(1)

    rerender(
      <LiveImpactPanel
        backendImpact={null}
        aiImpact={adaptAiRegionalImpact(null, 0)}
        loading={true}
        onReassessImpact={onReassess}
      />
    )
    expect(screen.getByRole('button', { name: 'Assessing…' })).toBeDisabled()
  })
})
