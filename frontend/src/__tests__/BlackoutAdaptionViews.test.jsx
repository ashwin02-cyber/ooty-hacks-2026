import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import BlackoutView from '../components/blackout/BlackoutView'
import AdaptionStatusView from '../components/adaption/AdaptionStatusView'
import * as blackoutApi from '../api/blackout'
import * as adaptionApi from '../api/adaption'

describe('BlackoutView and AdaptionStatusView', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('renders BLACKOUT reconstruction, distinct 30m/60m forecasts, sensor health, and containment recommendations', async () => {
    vi.spyOn(blackoutApi, 'getBlackoutStatus').mockResolvedValue({
      ok: true,
      data: {
        strict_temporal_filter: 'available_step <= current_step',
        supplied_datasets: {
          CAL01: 'not_found_locally',
          BLIND01: 'not_found_locally',
          BLIND02: 'not_found_locally',
        },
      },
    })
    vi.spyOn(blackoutApi, 'getBlackoutDemo').mockResolvedValue({
      ok: true,
      data: {
        dataset_label: 'SYNTHETIC_DEMO_BLACKOUT',
        current_step: 4,
        temporal_filter: {
          accepted_packets: 6,
          future_packets_blocked: 1,
          duplicate_packets_ignored: 1,
          implausible_packets_rejected: 1,
          invalid_coordinate_packets: 0,
        },
        reconstruction_summary: {
          observed_cells: 4,
          unobserved_cells: 4092,
          confirmed_burning_cells: 1,
          confirmed_burning_area_ha: 1,
          estimated_burning_cells: 1,
          estimated_burning_area_ha: 1,
          conflicting_cells: 1,
          mean_uncertainty: 0.84,
        },
        forecasts: {
          horizon_30m: { newly_affected_cells_ge_15pct: 3, newly_affected_area_ha_est: 3 },
          horizon_60m: { newly_affected_cells_ge_15pct: 12, newly_affected_area_ha_est: 12 },
        },
        sensor_health: [
          {
            sensor_id: 'SNS-E5',
            status: 'dropout',
            reliability_score: 0.7,
            total_packets_received: 1,
            delayed_packets: 0,
            duplicate_packets_ignored: 0,
            implausible_packets: 0,
            conflict_events: 0,
          },
        ],
        containment_recommendations: [
          {
            priority_rank: 1,
            row: 28,
            col: 28,
            recommended_unit_id: 'FF-01',
            travel_distance_meters: 141.4,
            reason: 'High composite risk',
          },
        ],
      },
    })

    render(<BlackoutView backendConnected={true} />)

    await waitFor(() => {
      expect(screen.getByText('SNS-E5')).toBeInTheDocument()
    })
    expect(screen.getByText('3 cells')).toBeInTheDocument()
    expect(screen.getByText('12 cells')).toBeInTheDocument()
    expect(screen.getByText('FF-01')).toBeInTheDocument()
    expect(screen.getByText('High composite risk')).toBeInTheDocument()
  })

  it('renders honest unexecuted Adaption AI status without fabricating successful operations', async () => {
    vi.spyOn(adaptionApi, 'getAdaptionStatus').mockResolvedValue({
      ok: true,
      data: {
        provider: 'Adaption AI',
        docs_url: 'https://docs.adaptionlabs.ai/',
        sdk_package: 'adaption',
        sdk_installed: false,
        api_key_configured: false,
        connection_status: 'sdk_not_installed',
        credit_balance_note: 'User reported 1,000 credits; additional 1,250 unverified.',
        adaptation_status: 'not_executed',
        autoscientist_status: 'not_executed',
        dataset_id: null,
        last_operation_id: null,
        offline_fallback_available: false,
        cache_error: null,
        note: 'No Adaption API calls are fabricated.',
      },
    })

    render(<AdaptionStatusView backendConnected={true} />)

    await waitFor(() => {
      expect(screen.getByText('A. Historical Adaptive Data Execution')).toBeInTheDocument()
    })
    expect(screen.getByText('Not configured')).toBeInTheDocument()
    expect(screen.getByText('DISCONNECTED')).toBeInTheDocument()
    expect(screen.getAllByText('NOT EXECUTED').length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText(/additional 1,250 unverified/i)).toBeInTheDocument()
  })

  it('highlights completed historical run & offline artifact even when API key is missing, and refreshes safely', async () => {
    const spy = vi.spyOn(adaptionApi, 'getAdaptionStatus').mockResolvedValue({
      ok: true,
      data: {
        provider: 'Adaption AI',
        docs_url: 'https://docs.adaptionlabs.ai/',
        sdk_package: 'adaption',
        sdk_installed: true,
        api_key_configured: false,
        connection_status: 'api_key_missing',
        credit_balance_note: 'User reported 1,000 credits; additional 1,250 unverified.',
        adaptation_status: 'completed_cached',
        autoscientist_status: 'not_executed',
        dataset_id: '8f63f42b-6daa-41aa-9251-dfddba72576d',
        output_dataset_id: 'f47cffc5-fc9b-4130-8cbd-210d6dec480c',
        last_operation_id: 'dataset-f47cffc5-fc9b-4130-8cbd-210d6dec480c-1798037685625',
        rows: 500,
        exported_rows: 500,
        exported_artifact: 'E:\\ooty-hacks-2026-regression\\data\\adaption_cache\\adapted_fireline_500.csv',
        artifact_exists: true,
        artifact_bytes: 2794312,
        finished_at: '2026-12-23T15:29:45.639391+00:00',
        estimated_credits_consumed: 5.0,
        estimated_minutes: 17.0,
        estimate_flag: false,
        training_type: 'instruction_dataset',
        offline_fallback_available: true,
        cache_error: null,
        note: 'Genuine Adaptive Data run completed.',
      },
    })

    render(<AdaptionStatusView backendConnected={true} />)

    await waitFor(() => {
      expect(screen.getByText('ADAPTIVE DATA — COMPLETED')).toBeInTheDocument()
    })
    expect(screen.getByText('REAL API EXECUTION VERIFIED')).toBeInTheDocument()
    expect(screen.getByText('500 / 500 ROWS PROCESSED')).toBeInTheDocument()
    expect(screen.getByText('OFFLINE ARTIFACT AVAILABLE')).toBeInTheDocument()
    expect(screen.getByText(/adapted_fireline_500\.csv · 2\.66 MB/)).toBeInTheDocument()
    expect(screen.getByText(/5 credits quoted · Actual charged credits not exposed by SDK/)).toBeInTheDocument()
    expect(screen.getByText('DISCONNECTED')).toBeInTheDocument()
    expect(screen.getByText('NOT EXECUTED')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Refresh Status' }))
    await waitFor(() => {
      expect(spy).toHaveBeenCalledTimes(2)
    })
  })

  it('flags missing offline artifact honestly and shows READY when API key is configured', async () => {
    vi.spyOn(adaptionApi, 'getAdaptionStatus').mockResolvedValue({
      ok: true,
      data: {
        provider: 'Adaption AI',
        docs_url: 'https://docs.adaptionlabs.ai/',
        sdk_package: 'adaption',
        sdk_installed: true,
        api_key_configured: true,
        connection_status: 'ready_not_executed',
        credit_balance_note: '',
        adaptation_status: 'completed_cached',
        autoscientist_status: 'not_executed',
        dataset_id: 'ds-src',
        output_dataset_id: 'ds-out',
        last_operation_id: 'run-1',
        rows: 500,
        exported_rows: 500,
        exported_artifact: 'E:\\missing\\adapted_fireline_500.csv',
        artifact_exists: false,
        artifact_bytes: null,
        offline_fallback_available: true,
        cache_error: null,
        note: 'Manifest loaded.',
      },
    })

    render(<AdaptionStatusView backendConnected={true} />)

    await waitFor(() => {
      expect(screen.getByText('OFFLINE ARTIFACT MISSING')).toBeInTheDocument()
    })
    expect(screen.getByText('READY (KEY CONFIGURED)')).toBeInTheDocument()
  })
})
