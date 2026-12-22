import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import HistoryAnalyticsView from '../components/HistoryAnalyticsView'

describe('HistoryAnalyticsView (Live vs Demo Mode)', () => {
  it('renders live flat backend metrics, Run Evaluation action, and methodology_note', async () => {
    const user = userEvent.setup()
    const onRunEval = vi.fn()

    render(
      <HistoryAnalyticsView
        isLiveMode={true}
        backendConnected={true}
        liveMetrics={{
          simulation_id: 'SIM-LIVE-1',
          current_step: 2,
          elapsed_minutes: 20,
          total_burning_cells: 5,
          total_burned_cells: 3,
          total_burned_area_hectares: 3.0,
          suppressed_cells: 2,
          containment_time_minutes: null,
          resource_consumed: 40,
          history: [
            { step: 0, total_burning_cells: 1, total_burned_area_hectares: 0 },
            { step: 1, total_burning_cells: 3, total_burned_area_hectares: 1 },
          ],
        }}
        evaluations={[
          {
            evaluation_id: 'EVAL-1',
            scenario_name: 'demo_nilgiris_ridge',
            steps: 24,
            baseline: { burned_area_ha: 18.0, suppressed_cells: 0, peak_burning_cells: 9 },
            optimised: { burned_area_ha: 6.0, suppressed_cells: 5, peak_burning_cells: 4 },
            methodology_note: 'Identical 64x64 synthetic terrain and seed.',
            created_at: '2026-12-22T07:00:00Z',
          },
        ]}
        onRunEvaluation={onRunEval}
      />
    )

    expect(screen.getByText('LIVE BACKEND')).toBeInTheDocument()
    expect(screen.getByText('3 ha')).toBeInTheDocument()
    expect(screen.getByText('Not yet contained')).toBeInTheDocument()
    expect(screen.getByText('EVAL-1')).toBeInTheDocument()
    expect(screen.getByText(/Identical 64x64 synthetic terrain and seed/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Run Evaluation' }))
    expect(onRunEval).toHaveBeenCalledWith({ steps: 24, seed: 42 })
  })

  it('keeps Demo Mode analytics completely separate when isLiveMode is false', () => {
    render(<HistoryAnalyticsView isLiveMode={false} />)
    expect(screen.getByText('Demonstration dataset · 100 m grid')).toBeInTheDocument()
    expect(screen.getByText('Baseline vs. Intervention Spread')).toBeInTheDocument()
  })

  it('handles empty history and missing optional fields safely in Live Mode without legacy field fallback', () => {
    render(
      <HistoryAnalyticsView
        isLiveMode={true}
        backendConnected={true}
        liveMetrics={{
          simulation_id: 'SIM-LIVE-2',
          current_step: 0,
          elapsed_minutes: 0,
          total_burning_cells: 0,
          total_burned_cells: 0,
          total_burned_area_hectares: 0,
          suppressed_cells: 0,
          containment_time_minutes: null,
          resource_consumed: 0,
          history: [],
        }}
        evaluations={[]}
      />
    )
    expect(screen.getByText('LIVE BACKEND')).toBeInTheDocument()
    expect(screen.getByText('Simulation Metrics History')).toBeInTheDocument()
    expect(screen.getByText('No simulation metrics history recorded yet.')).toBeInTheDocument()
    expect(screen.getByText('0 ha')).toBeInTheDocument()
  })
})
