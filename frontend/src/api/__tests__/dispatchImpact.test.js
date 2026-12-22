import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiClient, CONFIRMED_ENDPOINTS } from '../client'
import {
  acknowledgeAlert,
  approveSimulationDispatch,
  createSimulationDispatch,
  evaluateSimulationAlerts,
  getSimulationAlerts,
  getSimulationDispatch,
  getSimulationStations,
} from '../dispatch'
import { allocateSimulationResources, getSimulationUnits } from '../units'
import { getSimulationMetrics, listEvaluations, runEvaluation } from '../metrics'
import {
  assessSimulationImpact,
  getSimulationImpact,
  getSimulationRecommendations,
  updateRecommendationStatus,
} from '../impact'

describe('provisional dispatch and impact API services', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('calls alert and dispatch endpoints with encoded simulation id', async () => {
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { ok: true } })
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({ data: { ok: true } })

    await getSimulationAlerts('sim 01')
    expect(getSpy).toHaveBeenCalledWith(CONFIRMED_ENDPOINTS.simulationAlerts('sim 01'), {})

    await evaluateSimulationAlerts('sim-01')
    expect(postSpy).toHaveBeenCalledWith(
      CONFIRMED_ENDPOINTS.simulationAlertsEvaluate('sim-01'),
      undefined,
      {}
    )

    await acknowledgeAlert('sim-01', 'ALT-1', { acknowledged_by: 'incident_commander' })
    expect(postSpy).toHaveBeenCalledWith(
      CONFIRMED_ENDPOINTS.simulationAlertAcknowledge('sim-01', 'ALT-1'),
      { acknowledged_by: 'incident_commander' },
      {}
    )

    await getSimulationDispatch('sim-01')
    expect(getSpy).toHaveBeenCalledWith(CONFIRMED_ENDPOINTS.simulationDispatch('sim-01'), {})

    await approveSimulationDispatch('sim-01', 'DSP-1', {
      approved_by: 'authorized_operator',
      decision: 'approve',
    })
    expect(postSpy).toHaveBeenCalledWith(
      CONFIRMED_ENDPOINTS.simulationDispatchApprove('sim-01', 'DSP-1'),
      { approved_by: 'authorized_operator', decision: 'approve' },
      {}
    )

    await getSimulationStations('sim-01')
    expect(getSpy).toHaveBeenCalledWith(CONFIRMED_ENDPOINTS.simulationStations('sim-01'), {})

    await createSimulationDispatch('sim-01', {
      incident_id: 'INC-sim-01',
      incident_row: 30,
      incident_col: 24,
      personnel_required: 12,
    })
    expect(postSpy).toHaveBeenCalledWith(
      CONFIRMED_ENDPOINTS.simulationDispatch('sim-01'),
      {
        incident_id: 'INC-sim-01',
        incident_row: 30,
        incident_col: 24,
        personnel_required: 12,
      },
      {}
    )

    await getSimulationUnits('sim-01')
    expect(getSpy).toHaveBeenCalledWith(CONFIRMED_ENDPOINTS.simulationUnits('sim-01'), {})

    await allocateSimulationResources('sim-01', { strategy: 'baseline' })
    expect(postSpy).toHaveBeenCalledWith(
      CONFIRMED_ENDPOINTS.simulationAllocate('sim-01'),
      { strategy: 'baseline' },
      {}
    )

    await getSimulationMetrics('sim-01')
    expect(getSpy).toHaveBeenCalledWith(CONFIRMED_ENDPOINTS.simulationMetrics('sim-01'), {})

    await runEvaluation({ steps: 12, seed: 42 })
    expect(postSpy).toHaveBeenCalledWith(
      CONFIRMED_ENDPOINTS.evaluationsRun,
      { steps: 12, seed: 42 },
      {}
    )

    await listEvaluations({ limit: 20 })
    expect(getSpy).toHaveBeenCalledWith(CONFIRMED_ENDPOINTS.evaluations, {
      params: { limit: 20 },
    })
  })

  it('calls impact and recommendation endpoints with encoded simulation id', async () => {
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { ok: true } })
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({ data: { ok: true } })

    await getSimulationImpact('sim-01')
    expect(getSpy).toHaveBeenCalledWith(CONFIRMED_ENDPOINTS.simulationImpact('sim-01'), {})

    await assessSimulationImpact('sim-01')
    expect(postSpy).toHaveBeenCalledWith(
      CONFIRMED_ENDPOINTS.simulationImpactAssess('sim-01'),
      undefined,
      {}
    )

    await getSimulationRecommendations('sim-01')
    expect(getSpy).toHaveBeenCalledWith(CONFIRMED_ENDPOINTS.simulationRecommendations('sim-01'), {})

    await updateRecommendationStatus('sim-01', 'REC-1', { status: 'acknowledged' })
    expect(postSpy).toHaveBeenCalledWith(
      CONFIRMED_ENDPOINTS.simulationRecommendationStatus('sim-01', 'REC-1'),
      { status: 'acknowledged' },
      {}
    )
  })

  it('rejects missing simulation id or action ids', async () => {
    await expect(getSimulationAlerts('')).rejects.toThrow('A valid simulation id is required')
    await expect(acknowledgeAlert('sim-01', '')).rejects.toThrow('A valid alert_id is required')
    await expect(approveSimulationDispatch('sim-01', '')).rejects.toThrow(
      'A valid dispatch_id is required'
    )
    await expect(updateRecommendationStatus('sim-01', '')).rejects.toThrow(
      'A valid recommendation_id is required'
    )
  })
})
