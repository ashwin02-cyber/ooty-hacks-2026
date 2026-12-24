import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import HistoryAnalyticsView from '../components/HistoryAnalyticsView'
import * as metricsApi from '../api/metrics'

vi.mock('../api/metrics', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    getIntensityModelEvaluation: vi.fn(),
  }
})

describe('HistoryAnalyticsView — Wildfire Intensity ML Evaluation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders 3-model temporal holdout comparison when backend artifact is available', async () => {
    metricsApi.getIntensityModelEvaluation.mockResolvedValue({
      ok: true,
      available: true,
      data: {
        selected_model: 'rf_balanced_subsample',
        split_strategy: 'strict_temporal_holdout (train=2024, val=2025)',
        train_rows: 7703,
        val_rows: 7797,
        frp_mw_excluded_to_avoid_target_leakage: true,
        model_comparison: [
          {
            model_name: 'rf_baseline',
            val_accuracy: 0.4848,
            val_macro_f1: 0.3789,
            val_weighted_f1: 0.4355,
            per_class: { Low: { f1_score: 0.0695 }, Extreme: { f1_score: 0.4778 } },
          },
          {
            model_name: 'rf_balanced_subsample',
            val_accuracy: 0.4336,
            val_macro_f1: 0.425,
            val_weighted_f1: 0.4365,
            per_class: { Low: { f1_score: 0.313 }, Extreme: { f1_score: 0.4887 } },
          },
          {
            model_name: 'extra_trees_balanced',
            val_accuracy: 0.3569,
            val_macro_f1: 0.3522,
            val_weighted_f1: 0.3606,
            per_class: { Low: { f1_score: 0.3399 }, Extreme: { f1_score: 0.3376 } },
          },
        ],
      },
    })

    render(<HistoryAnalyticsView isLiveMode backendConnected liveMetrics={null} evaluations={[]} />)

    await waitFor(() => {
      expect(screen.getByText('rf_balanced_subsample (selected)')).toBeInTheDocument()
    })
    expect(screen.getByText('0.4250')).toBeInTheDocument()
    expect(screen.getByText(/frp_mw excluded/i)).toBeInTheDocument()
    expect(screen.getByText('rf_baseline')).toBeInTheDocument()
    expect(screen.getByText('extra_trees_balanced')).toBeInTheDocument()
  })

  it('shows honest unavailable state when evaluation artifact is missing', async () => {
    metricsApi.getIntensityModelEvaluation.mockResolvedValue({
      ok: true,
      available: false,
      data: null,
    })

    render(<HistoryAnalyticsView isLiveMode backendConnected liveMetrics={null} evaluations={[]} />)

    await waitFor(() => {
      expect(screen.getByText(/Model evaluation artifact unavailable/i)).toBeInTheDocument()
    })
  })
})
