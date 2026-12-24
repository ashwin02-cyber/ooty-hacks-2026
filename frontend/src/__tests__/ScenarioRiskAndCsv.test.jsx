import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ScenarioRiskPanel from '../components/ScenarioRiskPanel'
import HistoryAnalyticsView from '../components/HistoryAnalyticsView'
import * as metricsApi from '../api/metrics'

vi.mock('../api/metrics', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    predictWildfireIntensity: vi.fn(),
    getIntensityModelEvaluation: vi.fn().mockResolvedValue({ ok: true, available: false, data: null }),
  }
})

describe('ScenarioRiskPanel & History CSV export', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('calls backend predict-intensity API and shows 1h/3h/6h forecast + unit suggestion', async () => {
    metricsApi.predictWildfireIntensity.mockResolvedValue({
      ok: true,
      data: {
        predicted_intensity: 'Extreme',
        risk_score: 0.7508,
        probabilities: { Extreme: 0.4341, High: 0.2441, Moderate: 0.2126, Low: 0.1092 },
        model_version: '2.0.0',
        model_name: 'rf_warm_start_finetuned',
        inference_ms: 42.5,
      },
    })

    render(<ScenarioRiskPanel />)
    fireEvent.change(screen.getByLabelText('Temperature (°C)'), { target: { value: '40' } })
    fireEvent.click(screen.getByRole('button', { name: 'Run Risk Prediction' }))

    await waitFor(() => {
      expect(metricsApi.predictWildfireIntensity).toHaveBeenCalledWith(
        expect.objectContaining({ temp_max_c: 40, humidity_pct: 22, wind_max_kmh: 28 })
      )
    })
    expect(screen.getByText('Extreme')).toBeInTheDocument()
    expect(screen.getByText(/0\.7508/)).toBeInTheDocument()
    expect(screen.getByText('1-hour')).toBeInTheDocument()
    expect(screen.getByText('3-hour')).toBeInTheDocument()
    expect(screen.getByText('6-hour')).toBeInTheDocument()
    expect(screen.getByText(/4–6 units/)).toBeInTheDocument()
  })

  it('shows honest error banner and never substitutes mock predictions on API failure', async () => {
    metricsApi.predictWildfireIntensity.mockRejectedValue(new Error('Backend unavailable'))
    render(<ScenarioRiskPanel />)
    fireEvent.click(screen.getByRole('button', { name: 'Run Risk Prediction' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Backend unavailable')
    })
    expect(screen.queryByText('1-hour')).not.toBeInTheDocument()
  })

  it('triggers valid CSV download from live evaluation history', () => {
    const createObj = vi.fn(() => 'blob:mock-csv')
    const revokeObj = vi.fn()
    globalThis.URL.createObjectURL = createObj
    globalThis.URL.revokeObjectURL = revokeObj
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    try {
      render(
        <HistoryAnalyticsView
          isLiveMode
          backendConnected
          evaluations={[
            {
              evaluation_id: 'EVAL-1',
              scenario_name: 'demo_nilgiris_ridge',
              steps: 24,
              baseline: { burned_area_ha: 190 },
              optimised: { burned_area_ha: 233 },
              created_at: '2026-12-23T15:00:00Z',
            },
          ]}
        />
      )
      fireEvent.click(screen.getByRole('button', { name: 'Download CSV' }))
      expect(createObj).toHaveBeenCalledTimes(1)
      expect(clickSpy).toHaveBeenCalledTimes(1)
      expect(revokeObj).toHaveBeenCalledWith('blob:mock-csv')
    } finally {
      clickSpy.mockRestore()
    }
  })
})
