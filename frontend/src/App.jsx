import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { checkBackendHealth } from './api/client'
import {
  createSimulation,
  pauseSimulation,
  resetSimulation,
  startSimulation,
  stepSimulation,
} from './api/simulations'
import { getSimulationGrid } from './api/grid'
import {
  acknowledgeAlert,
  approveSimulationDispatch,
  createSimulationDispatch,
  evaluateSimulationAlerts,
  getSimulationAlerts,
  getSimulationDispatch,
  getSimulationStations,
} from './api/dispatch'
import {
  assessSimulationImpact,
  getSimulationImpact,
  getSimulationRecommendations,
  updateRecommendationStatus,
} from './api/impact'
import { getSimulationMetrics, listEvaluations, runEvaluation } from './api/metrics'
import { allocateSimulationResources, getSimulationUnits } from './api/units'
import {
  adaptAiExposureAssessments,
  adaptAiRegionalImpact,
  adaptBackendAlert,
  adaptBackendAlerts,
  adaptBackendDispatchPlan,
  adaptBackendDispatchPlans,
  adaptBackendImpactAssessment,
  adaptBackendRecommendation,
  adaptBackendRecommendations,
  adaptBackendStations,
  adaptBackendUnits,
  adaptFireMetrics,
  adaptGridSnapshot,
  applyChangedCells,
  resolveDispatchCoordinates,
} from './api/adapters'
import './App.css'
import { buildRiskMatrix, simulateGridAtTimestep } from './data/demoWildfireData'
import CommandOverview from './components/CommandOverview'
import TacticalMapView from './components/TacticalMapView'
import DispatchAlertsView from './components/dispatch/DispatchAlertsView'
import ImpactRecommendationsView from './components/impact/ImpactRecommendationsView'
import HistoryAnalyticsView from './components/HistoryAnalyticsView'
import BlackoutView from './components/blackout/BlackoutView'
import AdaptionStatusView from './components/adaption/AdaptionStatusView'
import ErrorBoundary from './components/ErrorBoundary'

const TABS = [
  'Command Overview',
  'Tactical Map',
  'Dispatch & Alerts',
  'Impact & Actions',
  'History & Analytics',
  'BLACKOUT',
  'Adaption AI',
]

function App() {
  const [activeTab, setActiveTab] = useState('Command Overview')
  const [menuOpen, setMenuOpen] = useState(false)

  const [networkOnline, setNetworkOnline] = useState(() =>
    typeof navigator !== 'undefined' ? navigator.onLine : true
  )
  const [healthStatus, setHealthStatus] = useState('checking')
  const [healthError, setHealthError] = useState(null)
  const healthAbortRef = useRef(null)

  const [timestep, setTimestep] = useState(8)
  const [simStatus, setSimStatus] = useState('Paused')

  const [dataMode, setDataMode] = useState('demo')
  const [liveSimStatus, setLiveSimStatus] = useState(null)
  const [liveGrid, setLiveGrid] = useState(null)
  const [liveAiExposure, setLiveAiExposure] = useState(null)
  const [liveBackendImpact, setLiveBackendImpact] = useState(null)
  const [liveAiImpact, setLiveAiImpact] = useState(null)
  const [impactLoading, setImpactLoading] = useState(false)
  const [impactError, setImpactError] = useState(null)
  const impactPendingRef = useRef(false)
  const [liveAlerts, setLiveAlerts] = useState([])
  const [alertsLoading, setAlertsLoading] = useState(false)
  const [alertsError, setAlertsError] = useState(null)
  const [ackPendingId, setAckPendingId] = useState(null)
  const [evaluatingAlerts, setEvaluatingAlerts] = useState(false)
  const [liveRecommendations, setLiveRecommendations] = useState([])
  const [recsLoading, setRecsLoading] = useState(false)
  const [recsError, setRecsError] = useState(null)
  const [recUpdatePendingId, setRecUpdatePendingId] = useState(null)
  const [liveUnits, setLiveUnits] = useState([])
  const [unitsError, setUnitsError] = useState(null)
  const [liveStations, setLiveStations] = useState([])
  const [stationsError, setStationsError] = useState(null)
  const [liveDispatchPlans, setLiveDispatchPlans] = useState([])
  const [dispatchLoading, setDispatchLoading] = useState(false)
  const [dispatchError, setDispatchError] = useState(null)
  const [dispatchActionPending, setDispatchActionPending] = useState(false)
  const [liveAllocationPlan, setLiveAllocationPlan] = useState(null)
  const [liveMetrics, setLiveMetrics] = useState(null)
  const [metricsError, setMetricsError] = useState(null)
  const opsRequestSeqRef = useRef(0)
  const mutationSeqRef = useRef(0)
  const activeSimIdRef = useRef(null)
  const [evaluations, setEvaluations] = useState([])
  const [evalLoading, setEvalLoading] = useState(false)
  const [evalError, setEvalError] = useState(null)
  const [liveLoading, setLiveLoading] = useState(false)
  const [liveError, setLiveError] = useState(null)
  const [simActionPending, setSimActionPending] = useState(false)
  const simActionPendingRef = useRef(false)

  const demoRiskMatrix = useMemo(() => buildRiskMatrix(), [])
  const demoSimData = useMemo(
    () => simulateGridAtTimestep(timestep, demoRiskMatrix),
    [timestep, demoRiskMatrix]
  )

  const isLiveMode = dataMode === 'live' && Boolean(liveSimStatus) && Boolean(liveGrid)
  const activeRiskMatrix = isLiveMode ? liveGrid.riskMatrix : demoRiskMatrix
  const activeSimData = isLiveMode ? liveGrid : demoSimData
  const activeTimestep = isLiveMode ? (liveSimStatus.current_step ?? 0) : timestep
  const activeSimStatusLabel = isLiveMode
    ? liveSimStatus.is_completed
      ? 'Complete'
      : liveSimStatus.is_running
        ? 'Running'
        : 'Paused'
    : simStatus

  const runHealthCheck = useCallback(async () => {
    if (healthAbortRef.current) {
      healthAbortRef.current.abort()
    }
    const controller = new AbortController()
    healthAbortRef.current = controller

    setHealthStatus('checking')
    setHealthError(null)

    const result = await checkBackendHealth(1500, controller.signal)
    if (controller.signal.aborted) return

    if (result.online) {
      setHealthStatus('online')
      setHealthError(null)
    } else {
      setHealthStatus('offline')
      setHealthError(result.error?.message || 'Backend unreachable')
    }
  }, [])

  useEffect(() => {
    const initTimer = setTimeout(() => {
      runHealthCheck()
    }, 0)

    const handleOnline = () => {
      setNetworkOnline(true)
      runHealthCheck()
    }
    const handleOffline = () => {
      if (healthAbortRef.current) {
        healthAbortRef.current.abort()
      }
      setNetworkOnline(false)
      setHealthStatus('offline')
      setHealthError('Browser network offline')
    }

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    return () => {
      clearTimeout(initTimer)
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
      if (healthAbortRef.current) {
        healthAbortRef.current.abort()
      }
    }
  }, [runHealthCheck])

  const refreshLiveOperationalData = useCallback(async (simId) => {
    const reqId = ++opsRequestSeqRef.current
    setAlertsLoading(true)
    setRecsLoading(true)
    setDispatchLoading(true)
    setAlertsError(null)
    setRecsError(null)
    setDispatchError(null)
    setUnitsError(null)
    setStationsError(null)
    setMetricsError(null)

    const [alertsResult, recsResult, unitsResult, stationsResult, dispatchResult, metricsResult] =
      await Promise.allSettled([
        getSimulationAlerts(simId),
        getSimulationRecommendations(simId),
        getSimulationUnits(simId),
        getSimulationStations(simId),
        getSimulationDispatch(simId),
        getSimulationMetrics(simId),
      ])

    if (opsRequestSeqRef.current !== reqId || activeSimIdRef.current !== simId) {
      return
    }

    if (alertsResult.status === 'fulfilled') {
      setLiveAlerts(adaptBackendAlerts(alertsResult.value))
    } else {
      setLiveAlerts([])
      setAlertsError(alertsResult.reason?.message || 'Failed to load alerts')
    }
    setAlertsLoading(false)

    if (recsResult.status === 'fulfilled') {
      setLiveRecommendations(adaptBackendRecommendations(recsResult.value))
    } else {
      setLiveRecommendations([])
      setRecsError(recsResult.reason?.message || 'Failed to load recommendations')
    }
    setRecsLoading(false)

    if (unitsResult.status === 'fulfilled') {
      setLiveUnits(adaptBackendUnits(unitsResult.value))
    } else {
      setLiveUnits([])
      setUnitsError(unitsResult.reason?.message || 'Failed to load units')
    }
    if (stationsResult.status === 'fulfilled') {
      setLiveStations(adaptBackendStations(stationsResult.value))
    } else {
      setLiveStations([])
      setStationsError(stationsResult.reason?.message || 'Failed to load stations')
    }
    if (dispatchResult.status === 'fulfilled') {
      setLiveDispatchPlans(adaptBackendDispatchPlans(dispatchResult.value))
    } else {
      setLiveDispatchPlans([])
      setDispatchError(dispatchResult.reason?.message || 'Failed to load dispatch plans')
    }
    setDispatchLoading(false)

    if (metricsResult.status === 'fulfilled') {
      setLiveMetrics(metricsResult.value)
    } else {
      setLiveMetrics(null)
      setMetricsError(metricsResult.reason?.message || 'Failed to load metrics')
    }
  }, [])

  const refreshEvaluations = useCallback(async () => {
    setEvalLoading(true)
    setEvalError(null)
    try {
      const evalRes = await listEvaluations({ limit: 20 })
      if (Array.isArray(evalRes?.data)) {
        setEvaluations(evalRes.data)
      }
    } catch (err) {
      setEvalError(err?.message || 'Failed to load evaluations')
    } finally {
      setEvalLoading(false)
    }
  }, [])

  const handleStartLiveSim = useCallback(async () => {
    if (simActionPendingRef.current) return
    simActionPendingRef.current = true
    setSimActionPending(true)
    setLiveLoading(true)
    setLiveError(null)

    try {
      const simId = `SIM-${Date.now().toString(36).toUpperCase()}-${Math.random().toString(36).slice(2, 5).toUpperCase()}`
      const created = await createSimulation({ simulation_id: simId })
      const gridRes = await getSimulationGrid(simId)
      const adapted = adaptGridSnapshot(gridRes)
      const mergedMetrics = adaptFireMetrics(
        created.fire_metrics,
        adapted.state,
        adapted.spreadProb,
        adapted.containmentMask,
        adapted.meta?.cellSizeMeters ?? null
      )
      const effectiveSimId = created?.simulation_id || simId
      activeSimIdRef.current = effectiveSimId
      opsRequestSeqRef.current += 1
      mutationSeqRef.current += 1
      setLiveGrid({ ...adapted, metrics: mergedMetrics })
      setLiveSimStatus(created)
      setLiveAiExposure(adaptAiExposureAssessments(null, created.current_step ?? 0))
      setLiveAiImpact(adaptAiRegionalImpact(null, created.current_step ?? 0))
      setLiveBackendImpact(null)
      setImpactError(null)
      setUnitsError(null)
      setStationsError(null)
      setMetricsError(null)
      setLiveAlerts([])
      setLiveRecommendations([])
      setLiveUnits([])
      setLiveStations([])
      setLiveDispatchPlans([])
      setLiveAllocationPlan(null)
      setLiveMetrics(null)
      setDataMode('live')

      try {
        const impactRes = await getSimulationImpact(effectiveSimId)
        if (activeSimIdRef.current === effectiveSimId) {
          setLiveBackendImpact(adaptBackendImpactAssessment(impactRes))
        }
      } catch (impactErr) {
        if (activeSimIdRef.current === effectiveSimId) {
          setImpactError(impactErr?.message || 'Failed to fetch initial regional impact')
        }
      }
      if (activeSimIdRef.current === effectiveSimId) {
        await refreshLiveOperationalData(effectiveSimId)
        await refreshEvaluations()
      }
    } catch (err) {
      setLiveError(err?.message || 'Failed to create live backend simulation')
    } finally {
      setLiveLoading(false)
      simActionPendingRef.current = false
      setSimActionPending(false)
    }
  }, [refreshLiveOperationalData, refreshEvaluations])

  const handleSwitchToDemo = useCallback(() => {
    activeSimIdRef.current = null
    opsRequestSeqRef.current += 1
    mutationSeqRef.current += 1
    impactPendingRef.current = false
    setDataMode('demo')
    setLiveError(null)
    setImpactError(null)
    setAlertsError(null)
    setRecsError(null)
    setDispatchError(null)
    setUnitsError(null)
    setStationsError(null)
    setMetricsError(null)
    setEvalError(null)
    setAlertsLoading(false)
    setRecsLoading(false)
    setDispatchLoading(false)
    setImpactLoading(false)
    setEvaluatingAlerts(false)
    setAckPendingId(null)
    setRecUpdatePendingId(null)
    setDispatchActionPending(false)
  }, [])

  useEffect(() => {
    if (isLiveMode) return
    if (simStatus !== 'Running') return
    const timer = setTimeout(() => {
      if (timestep >= 24) {
        setSimStatus('Complete')
      } else {
        setTimestep((prev) => Math.min(24, prev + 1))
      }
    }, timestep >= 24 ? 0 : 950)
    return () => clearTimeout(timer)
  }, [isLiveMode, simStatus, timestep])

  const executeLiveStep = useCallback(async (simId, wasRunning) => {
    if (simActionPendingRef.current) return
    simActionPendingRef.current = true
    setSimActionPending(true)
    setLiveError(null)

    try {
      const stepRes = await stepSimulation(simId, {
        auto_respond: true,
        allow_auto_start: !wasRunning,
      })
      if (!wasRunning && !stepRes.is_completed) {
        await pauseSimulation(simId)
      }
      if (activeSimIdRef.current !== simId) return
      setLiveGrid((prev) => (prev ? applyChangedCells(prev, stepRes) : prev))
      setLiveAiExposure(adaptAiExposureAssessments(stepRes.ai_assessments, stepRes.current_step ?? 0))
      setLiveAiImpact(adaptAiRegionalImpact(stepRes.ai_assessments, stepRes.current_step ?? 0))
      setLiveSimStatus((prev) =>
        prev
          ? {
              ...prev,
              current_step: stepRes.current_step,
              elapsed_minutes: stepRes.elapsed_minutes,
              is_running: wasRunning ? Boolean(stepRes.is_running) : false,
              is_completed: Boolean(stepRes.is_completed),
              status: stepRes.is_completed
                ? 'completed'
                : wasRunning && stepRes.is_running
                  ? 'running'
                  : 'paused',
              fire_metrics: stepRes.fire_metrics,
            }
          : prev
      )
      await refreshLiveOperationalData(simId)
    } catch (err) {
      if (activeSimIdRef.current !== simId) return
      setLiveError(
        err?.status === 404
          ? 'Simulation session not found on backend (404). Create a new live simulation or switch to Demo Mode.'
          : err?.message || 'Failed to advance simulation step'
      )
      setLiveSimStatus((prev) =>
        prev ? { ...prev, is_running: false, status: 'paused' } : prev
      )
    } finally {
      simActionPendingRef.current = false
      setSimActionPending(false)
    }
  }, [refreshLiveOperationalData])

  useEffect(() => {
    if (!isLiveMode || !liveSimStatus?.is_running || liveSimStatus?.is_completed) return
    const timer = setTimeout(() => {
      executeLiveStep(liveSimStatus.simulation_id, true)
    }, 1200)
    return () => clearTimeout(timer)
  }, [isLiveMode, liveSimStatus, executeLiveStep])

  const handleTogglePlay = async () => {
    if (!isLiveMode) {
      if (simStatus === 'Running') {
        setSimStatus('Paused')
      } else {
        if (timestep >= 24) setTimestep(0)
        setSimStatus('Running')
      }
      return
    }

    if (simActionPendingRef.current || liveSimStatus.is_completed) return
    simActionPendingRef.current = true
    setSimActionPending(true)
    setLiveError(null)
    try {
      const updated = liveSimStatus.is_running
        ? await pauseSimulation(liveSimStatus.simulation_id)
        : await startSimulation(liveSimStatus.simulation_id)
      setLiveSimStatus(updated)
    } catch (err) {
      setLiveError(
        err?.status === 404
          ? 'Simulation session not found on backend (404). Create a new live simulation or switch to Demo Mode.'
          : err?.message || 'Failed to update simulation state'
      )
    } finally {
      simActionPendingRef.current = false
      setSimActionPending(false)
    }
  }

  const handleStepForward = async () => {
    if (!isLiveMode) {
      setSimStatus('Paused')
      setTimestep((prev) => Math.min(24, prev + 1))
      return
    }
    if (liveSimStatus.is_completed) return
    await executeLiveStep(liveSimStatus.simulation_id, Boolean(liveSimStatus.is_running))
  }

  const handleResetSim = async () => {
    if (!isLiveMode) {
      setSimStatus('Paused')
      setTimestep(0)
      return
    }
    if (simActionPendingRef.current) return
    simActionPendingRef.current = true
    setSimActionPending(true)
    setLiveError(null)
    try {
      const simId = liveSimStatus.simulation_id
      opsRequestSeqRef.current += 1
      mutationSeqRef.current += 1
      const resetStatus = await resetSimulation(simId)
      const gridRes = await getSimulationGrid(simId)
      if (activeSimIdRef.current !== simId) return
      const adapted = adaptGridSnapshot(gridRes)
      const mergedMetrics = adaptFireMetrics(
        resetStatus.fire_metrics,
        adapted.state,
        adapted.spreadProb,
        adapted.containmentMask,
        adapted.meta?.cellSizeMeters ?? null
      )
      setLiveGrid({ ...adapted, metrics: mergedMetrics })
      setLiveSimStatus(resetStatus)
      setLiveAiExposure(adaptAiExposureAssessments(null, resetStatus.current_step ?? 0))
      setLiveAiImpact(adaptAiRegionalImpact(null, resetStatus.current_step ?? 0))
      setLiveBackendImpact(null)
      setImpactError(null)
      setUnitsError(null)
      setStationsError(null)
      setMetricsError(null)
      setLiveAlerts([])
      setLiveRecommendations([])
      setLiveUnits([])
      setLiveStations([])
      setLiveDispatchPlans([])
      setLiveAllocationPlan(null)
      setLiveMetrics(null)

      try {
        const impactRes = await getSimulationImpact(simId)
        if (activeSimIdRef.current === simId) {
          setLiveBackendImpact(adaptBackendImpactAssessment(impactRes))
        }
      } catch (impactErr) {
        if (activeSimIdRef.current === simId) {
          setImpactError(impactErr?.message || 'Failed to refresh regional impact after reset')
        }
      }
      if (activeSimIdRef.current === simId) {
        await refreshLiveOperationalData(simId)
      }
    } catch (err) {
      setLiveError(
        err?.status === 404
          ? 'Simulation session not found on backend (404). Create a new live simulation or switch to Demo Mode.'
          : err?.message || 'Failed to reset simulation'
      )
    } finally {
      simActionPendingRef.current = false
      setSimActionPending(false)
    }
  }

  const handleReassessImpact = useCallback(async () => {
    if (!isLiveMode || !liveSimStatus?.simulation_id || impactPendingRef.current) return
    const simId = liveSimStatus.simulation_id
    const opSeq = mutationSeqRef.current
    const isCurrent = () =>
      activeSimIdRef.current === simId && mutationSeqRef.current === opSeq
    impactPendingRef.current = true
    setImpactLoading(true)
    setImpactError(null)
    try {
      const impactRes = await assessSimulationImpact(simId)
      if (!isCurrent()) return
      setLiveBackendImpact(adaptBackendImpactAssessment(impactRes))
      await refreshLiveOperationalData(simId)
    } catch (err) {
      if (!isCurrent()) return
      setImpactError(err?.message || 'Failed to run regional impact assessment')
    } finally {
      if (isCurrent()) {
        setImpactLoading(false)
        impactPendingRef.current = false
      }
    }
  }, [isLiveMode, liveSimStatus, refreshLiveOperationalData])

  const handleCreateDispatchPlan = useCallback(
    async ({
      personnel_required,
      incident_severity,
      incident_row,
      incident_col,
      selectedAlert,
    }) => {
      if (!isLiveMode || !liveSimStatus?.simulation_id || dispatchActionPending) return
      const resolved = resolveDispatchCoordinates({
        explicitRow: incident_row,
        explicitCol: incident_col,
        selectedAlert,
        liveGrid,
      })
      if (!resolved.valid) {
        setDispatchError(resolved.error)
        return
      }
      const simId = liveSimStatus.simulation_id
      const opSeq = mutationSeqRef.current
      const isCurrent = () =>
        activeSimIdRef.current === simId && mutationSeqRef.current === opSeq
      setDispatchActionPending(true)
      setDispatchError(null)
      try {
        const res = await createSimulationDispatch(simId, {
          incident_id: `INC-${simId}`,
          incident_row: resolved.row,
          incident_col: resolved.col,
          personnel_required,
          incident_severity,
        })
        if (!isCurrent()) return
        const created = adaptBackendDispatchPlan(res?.data || res)
        if (created) {
          setLiveDispatchPlans((prev) => [created, ...prev])
        }
      } catch (err) {
        if (!isCurrent()) return
        setDispatchError(err?.message || 'Failed to create dispatch plan')
      } finally {
        if (isCurrent()) {
          setDispatchActionPending(false)
        }
      }
    },
    [isLiveMode, liveSimStatus, dispatchActionPending, liveGrid]
  )

  const handleApproveDispatchPlan = useCallback(
    async (dispatchId, decision) => {
      if (!isLiveMode || !liveSimStatus?.simulation_id || dispatchActionPending) return
      const simId = liveSimStatus.simulation_id
      const opSeq = mutationSeqRef.current
      const isCurrent = () =>
        activeSimIdRef.current === simId && mutationSeqRef.current === opSeq
      setDispatchActionPending(true)
      setDispatchError(null)
      try {
        const res = await approveSimulationDispatch(simId, dispatchId, {
          approved_by: 'authorized_operator',
          decision,
        })
        if (!isCurrent()) return
        const updated = adaptBackendDispatchPlan(res?.data || res)
        if (updated) {
          setLiveDispatchPlans((prev) =>
            prev.map((p) => (p.dispatch_id === updated.dispatch_id ? updated : p))
          )
        }
        await refreshLiveOperationalData(simId)
      } catch (err) {
        if (!isCurrent()) return
        setDispatchError(err?.message || 'Failed to update dispatch approval')
      } finally {
        if (isCurrent()) {
          setDispatchActionPending(false)
        }
      }
    },
    [isLiveMode, liveSimStatus, dispatchActionPending, refreshLiveOperationalData]
  )

  const handleAllocateResources = useCallback(
    async (strategy = 'optimised') => {
      if (!isLiveMode || !liveSimStatus?.simulation_id || dispatchActionPending) return
      const simId = liveSimStatus.simulation_id
      const opSeq = mutationSeqRef.current
      const isCurrent = () =>
        activeSimIdRef.current === simId && mutationSeqRef.current === opSeq
      setDispatchActionPending(true)
      setDispatchError(null)
      try {
        const res = await allocateSimulationResources(simId, { strategy })
        if (!isCurrent()) return
        setLiveAllocationPlan({ ...(res?.data || res), strategy })
        await refreshLiveOperationalData(simId)
      } catch (err) {
        if (!isCurrent()) return
        setDispatchError(err?.message || 'Failed to allocate resources')
      } finally {
        if (isCurrent()) {
          setDispatchActionPending(false)
        }
      }
    },
    [isLiveMode, liveSimStatus, dispatchActionPending, refreshLiveOperationalData]
  )

  const handleRunEvaluation = useCallback(
    async (params = { steps: 24, seed: 42 }) => {
      if (evalLoading) return
      setEvalLoading(true)
      setEvalError(null)
      try {
        const res = await runEvaluation(params)
        if (res?.data) {
          setEvaluations((prev) => [res.data, ...prev])
        }
      } catch (err) {
        setEvalError(err?.message || 'Failed to run evaluation')
      } finally {
        setEvalLoading(false)
      }
    },
    [evalLoading]
  )

  const handleEvaluateAlerts = useCallback(async () => {
    if (!isLiveMode || !liveSimStatus?.simulation_id || evaluatingAlerts) return
    const simId = liveSimStatus.simulation_id
    const opSeq = mutationSeqRef.current
    const isCurrent = () =>
      activeSimIdRef.current === simId && mutationSeqRef.current === opSeq
    setEvaluatingAlerts(true)
    setAlertsError(null)
    try {
      await evaluateSimulationAlerts(simId)
      if (!isCurrent()) return
      const alertsRes = await getSimulationAlerts(simId)
      if (!isCurrent()) return
      setLiveAlerts(adaptBackendAlerts(alertsRes))
    } catch (err) {
      if (!isCurrent()) return
      setAlertsError(err?.message || 'Failed to evaluate alerts')
    } finally {
      if (isCurrent()) {
        setEvaluatingAlerts(false)
      }
    }
  }, [isLiveMode, liveSimStatus, evaluatingAlerts])

  const handleAcknowledgeAlert = useCallback(
    async (alertId) => {
      if (!isLiveMode || !liveSimStatus?.simulation_id || ackPendingId) return
      const simId = liveSimStatus.simulation_id
      const opSeq = mutationSeqRef.current
      const isCurrent = () =>
        activeSimIdRef.current === simId && mutationSeqRef.current === opSeq
      setAckPendingId(alertId)
      setAlertsError(null)
      try {
        const res = await acknowledgeAlert(simId, alertId, {
          acknowledged_by: 'incident_commander',
        })
        if (!isCurrent()) return
        const updated = adaptBackendAlert(res?.data || res)
        if (updated) {
          setLiveAlerts((prev) =>
            prev.map((a) => (a.alert_id === updated.alert_id ? updated : a))
          )
        }
      } catch (err) {
        if (!isCurrent()) return
        setAlertsError(err?.message || 'Failed to acknowledge alert')
      } finally {
        if (isCurrent()) {
          setAckPendingId(null)
        }
      }
    },
    [isLiveMode, liveSimStatus, ackPendingId]
  )

  const handleUpdateRecommendationStatus = useCallback(
    async (actionId, status) => {
      if (!isLiveMode || !liveSimStatus?.simulation_id || recUpdatePendingId) return
      const simId = liveSimStatus.simulation_id
      const opSeq = mutationSeqRef.current
      const isCurrent = () =>
        activeSimIdRef.current === simId && mutationSeqRef.current === opSeq
      setRecUpdatePendingId(actionId)
      setRecsError(null)
      try {
        const res = await updateRecommendationStatus(simId, actionId, {
          status,
          updated_by: 'authorized_operator',
        })
        if (!isCurrent()) return
        const updated = adaptBackendRecommendation(res?.data || res)
        if (updated) {
          setLiveRecommendations((prev) =>
            prev.map((r) => (r.recommendation_id === updated.recommendation_id ? updated : r))
          )
        }
      } catch (err) {
        if (!isCurrent()) return
        setRecsError(err?.message || 'Failed to update recommendation status')
      } finally {
        if (isCurrent()) {
          setRecUpdatePendingId(null)
        }
      }
    },
    [isLiveMode, liveSimStatus, recUpdatePendingId]
  )

  const handleSetTimestep = (step) => {
    if (isLiveMode) return
    setSimStatus('Paused')
    setTimestep(step)
  }

  const provenanceLabel = !networkOnline
    ? 'Network offline · Demo mode'
    : healthStatus === 'checking'
      ? 'Checking backend… · Demo mode'
      : isLiveMode
        ? `Live backend · Synthetic demo (${liveSimStatus.simulation_id})`
        : healthStatus === 'online'
          ? 'Backend connected · Illustrative simulation'
          : 'Demonstration data · Backend offline'

  return (
    <div className="fl-shell">
      <header className="fl-header">
        <div className="fl-topbar">
          <div className="fl-header-left">
            <button
              className="fl-menu-toggle"
              onClick={() => setMenuOpen(!menuOpen)}
              aria-label="Toggle navigation"
              aria-expanded={menuOpen}
            >
              Menu
            </button>

            <div className="fl-brand">
              <span className="fl-brand-name">FIRELINE</span>
              <span className="fl-brand-sub">Wildfire Intelligence &amp; Response Coordination</span>
            </div>
          </div>

          <div className="fl-header-right">
            <span className="fl-sim-badge coord">
              T+{String(activeTimestep).padStart(2, '0')} · {activeSimStatusLabel}
            </span>
            <span className="fl-status-sep" aria-hidden="true">|</span>
            <div className="fl-provenance" title={healthError || undefined}>
              <span className={`fl-dot ${healthStatus === 'online' && networkOnline ? 'online' : ''}`} />
              <span>{provenanceLabel}</span>
              {healthStatus === 'online' && networkOnline && !isLiveMode && (
                <button
                  type="button"
                  className="fl-retry-btn"
                  onClick={handleStartLiveSim}
                  disabled={liveLoading || simActionPending}
                >
                  {liveLoading ? 'Connecting…' : 'Connect Live Sim'}
                </button>
              )}
              {isLiveMode && (
                <button
                  type="button"
                  className="fl-retry-btn"
                  onClick={handleSwitchToDemo}
                >
                  Use Demo Mode
                </button>
              )}
              {healthStatus === 'offline' && networkOnline && (
                <button
                  type="button"
                  className="fl-retry-btn"
                  onClick={runHealthCheck}
                  aria-label="Retry backend connection"
                >
                  Retry
                </button>
              )}
            </div>
          </div>
        </div>

        <nav className={`fl-nav ${menuOpen ? 'open' : ''}`} aria-label="Primary navigation">
          {TABS.map((tab) => (
            <button
              key={tab}
              type="button"
              className={`fl-nav-tab ${activeTab === tab ? 'active' : ''}`}
              aria-current={activeTab === tab ? 'page' : undefined}
              onClick={() => {
                setActiveTab(tab)
                setMenuOpen(false)
              }}
            >
              {tab}
            </button>
          ))}
        </nav>
      </header>

      <main>
        <ErrorBoundary key={activeTab}>
          {activeTab === 'Command Overview' && (
            <CommandOverview
              riskMatrix={activeRiskMatrix}
              simData={activeSimData}
              timestep={activeTimestep}
              simStatus={activeSimStatusLabel}
              isLiveMode={isLiveMode}
              liveMeta={liveGrid?.meta || null}
              liveSimStatus={liveSimStatus}
              liveUnits={liveUnits}
              liveBackendImpact={liveBackendImpact}
              liveError={liveError}
              simActionPending={simActionPending}
              onStartLiveSim={handleStartLiveSim}
              onSwitchToDemo={handleSwitchToDemo}
              onTogglePlay={handleTogglePlay}
              onStepForward={handleStepForward}
              onResetSim={handleResetSim}
              onSetTimestep={handleSetTimestep}
              onOpenMap={() => setActiveTab('Tactical Map')}
            />
          )}

          {activeTab === 'Tactical Map' && (
            <TacticalMapView
              riskMatrix={activeRiskMatrix}
              simData={activeSimData}
              timestep={activeTimestep}
              simStatus={activeSimStatusLabel}
              isLiveMode={isLiveMode}
              liveMeta={liveGrid?.meta || null}
              liveError={liveError}
              simActionPending={simActionPending}
              liveUnits={liveUnits}
              liveStations={liveStations}
              onTogglePlay={handleTogglePlay}
              onStepForward={handleStepForward}
              onResetSim={handleResetSim}
              onSetTimestep={handleSetTimestep}
            />
          )}

          {activeTab === 'Dispatch & Alerts' && (
            <DispatchAlertsView
              riskMatrix={activeRiskMatrix}
              simData={activeSimData}
              backendConnected={healthStatus === 'online' && networkOnline}
              isLiveMode={isLiveMode}
              liveMeta={liveGrid?.meta || null}
              liveStep={activeTimestep}
              liveAiExposure={liveAiExposure}
              liveAlerts={liveAlerts}
              alertsLoading={alertsLoading}
              alertsError={alertsError}
              ackPendingId={ackPendingId}
              onAcknowledgeAlert={handleAcknowledgeAlert}
              onEvaluateAlerts={handleEvaluateAlerts}
              evaluatingAlerts={evaluatingAlerts}
              liveUnits={liveUnits}
              unitsError={unitsError}
              liveStations={liveStations}
              stationsError={stationsError}
              liveDispatchPlans={liveDispatchPlans}
              dispatchLoading={dispatchLoading}
              dispatchError={dispatchError}
              dispatchActionPending={dispatchActionPending}
              liveAllocationPlan={liveAllocationPlan}
              onCreateDispatchPlan={handleCreateDispatchPlan}
              onApproveDispatchPlan={handleApproveDispatchPlan}
              onAllocateResources={handleAllocateResources}
            />
          )}

          {activeTab === 'Impact & Actions' && (
            <ImpactRecommendationsView
              riskMatrix={activeRiskMatrix}
              simData={activeSimData}
              backendConnected={healthStatus === 'online' && networkOnline}
              isLiveMode={isLiveMode}
              liveMeta={liveGrid?.meta || null}
              liveStep={activeTimestep}
              liveBackendImpact={liveBackendImpact}
              liveAiImpact={liveAiImpact}
              impactLoading={impactLoading}
              impactError={impactError}
              onReassessImpact={handleReassessImpact}
              liveRecommendations={liveRecommendations}
              recsLoading={recsLoading}
              recsError={recsError}
              recUpdatePendingId={recUpdatePendingId}
              onUpdateRecommendationStatus={handleUpdateRecommendationStatus}
            />
          )}

          {activeTab === 'History & Analytics' && (
            <HistoryAnalyticsView
              isLiveMode={isLiveMode}
              backendConnected={healthStatus === 'online' && networkOnline}
              liveMetrics={liveMetrics}
              metricsError={metricsError}
              evaluations={evaluations}
              evalLoading={evalLoading}
              evalError={evalError}
              onRunEvaluation={handleRunEvaluation}
              onRefreshEvaluations={refreshEvaluations}
            />
          )}

          {activeTab === 'BLACKOUT' && (
            <BlackoutView
              backendConnected={healthStatus === 'online' && networkOnline}
            />
          )}

          {activeTab === 'Adaption AI' && (
            <AdaptionStatusView
              backendConnected={healthStatus === 'online' && networkOnline}
            />
          )}
        </ErrorBoundary>
      </main>
    </div>
  )
}

export default App
