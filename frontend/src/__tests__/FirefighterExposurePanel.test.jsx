import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import FirefighterExposurePanel from '../components/dispatch/FirefighterExposurePanel'
import { adaptAiExposureAssessments } from '../api/adapters'

describe('FirefighterExposurePanel', () => {
  it('renders not_run and not_applicable explanations clearly', () => {
    const { rerender } = render(
      <FirefighterExposurePanel
        exposureData={adaptAiExposureAssessments(null, 0)}
        currentStep={0}
      />
    )
    expect(screen.getByTestId('exposure-aggregate-status')).toHaveTextContent('Not run')
    expect(screen.getByText(/Exposure assessment has not yet been produced/i)).toBeInTheDocument()

    rerender(
      <FirefighterExposurePanel
        exposureData={adaptAiExposureAssessments(
          { status: { exposure: 'not_applicable' }, exposure: {} },
          1
        )}
        currentStep={1}
      />
    )
    expect(screen.getByTestId('exposure-aggregate-status')).toHaveTextContent('Not applicable')
    expect(screen.getByText(/No firefighter units are registered/i)).toBeInTheDocument()
  })

  it('renders unavailable and error states without substituting LOW severity', () => {
    const { rerender } = render(
      <FirefighterExposurePanel
        exposureData={adaptAiExposureAssessments(
          { status: { exposure: 'unavailable' }, exposure: {} },
          1
        )}
        currentStep={1}
      />
    )
    expect(screen.getByRole('alert')).toHaveTextContent(/unavailable or timed out/i)
    expect(screen.queryByText('LOW')).not.toBeInTheDocument()

    rerender(
      <FirefighterExposurePanel
        exposureData={adaptAiExposureAssessments(
          { status: { exposure: 'error' }, exposure: {} },
          1
        )}
        currentStep={1}
      />
    )
    expect(screen.getByRole('alert')).toHaveTextContent(/Never treated as LOW risk/i)
  })

  it('renders partial availability, heuristic score label, null fields, missing data, limitations, and stale badge', () => {
    const adapted = adaptAiExposureAssessments(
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
              exposure_severity: 'HIGH',
              heuristic_score: 0.72,
              score_type: 'HEURISTIC_RULE_BASED',
              is_calibrated_probability: false,
              reason_codes: ['DOWNWIND_PROXIMITY'],
              recommended_precaution: 'Prepare withdrawal route.',
              assessment_completeness: 'PARTIAL',
              missing_data: ['wind_data'],
              limitations: ['Heuristic rule-based score only.'],
            },
          },
          'FF-02': {
            available: false,
            status: 'timeout',
            error: 'AI service timed out',
            assessment: null,
          },
        },
      },
      2
    )

    render(<FirefighterExposurePanel exposureData={adapted} currentStep={2} />)

    expect(screen.getByTestId('exposure-aggregate-status')).toHaveTextContent('Partial · T+01')
    expect(screen.getByText('Heuristic score (not calibrated probability)')).toBeInTheDocument()
    expect(screen.getByText(/0.72 · HEURISTIC_RULE_BASED/)).toBeInTheDocument()
    expect(screen.getByText('Stale (T+01)')).toBeInTheDocument()
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText(/wind_data/)).toBeInTheDocument()
    expect(screen.getByText(/Heuristic rule-based score only/)).toBeInTheDocument()
    expect(screen.getByTestId('exposure-unit-FF-02')).toHaveTextContent('TIMEOUT')
    expect(screen.getByTestId('exposure-unit-FF-02')).toHaveTextContent('AI service timed out')
  })
})
