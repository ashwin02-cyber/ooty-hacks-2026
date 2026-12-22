import { useMemo, useState } from 'react'
import { GRID_SIZE, cellToLatLng } from '../../data/demoWildfireData'
import {
  DEMO_DISPATCH_SUMMARY,
  DEMO_FIREFIGHTER_ALERTS,
  DEMO_STATIONS,
} from '../../data/demoDispatchData'
import WildfireMapCanvas from '../WildfireMapCanvas'
import SchematicGridCanvas from '../SchematicGridCanvas'
import ProvenanceBanner from '../ProvenanceBanner'
import AlertCentrePanel from './AlertCentrePanel'
import MultiStationDispatchPanel from './MultiStationDispatchPanel'
import PersonnelAssignmentTable from './PersonnelAssignmentTable'
import FirefighterExposurePanel from './FirefighterExposurePanel'

const SAFETY_MAP_LAYERS = {
  gridLines: false,
  fireCells: true,
  riskZones: true,
  predictedSpread: true,
  responseUnits: false,
}

export default function DispatchAlertsView({
  riskMatrix,
  simData,
  backendConnected = false,
  isLiveMode = false,
  liveMeta = null,
  liveStep = 0,
  liveAiExposure = null,
  liveAlerts = [],
  alertsLoading = false,
  alertsError = null,
  ackPendingId = null,
  onAcknowledgeAlert,
  onEvaluateAlerts,
  evaluatingAlerts = false,
  liveUnits = [],
  liveStations = [],
  liveDispatchPlans = [],
  dispatchLoading = false,
  dispatchError = null,
  dispatchActionPending = false,
  liveAllocationPlan = null,
  onCreateDispatchPlan,
  onApproveDispatchPlan,
  onAllocateResources,
}) {
  const activeAlerts = isLiveMode ? liveAlerts : DEMO_FIREFIGHTER_ALERTS
  const activeStations = isLiveMode ? liveStations : DEMO_STATIONS
  const [selectedAlertId, setSelectedAlertId] = useState(
    isLiveMode ? null : DEMO_FIREFIGHTER_ALERTS[0]?.alert_id || null
  )
  const [focusTarget, setFocusTarget] = useState(null)
  const [showAlertsLayer, setShowAlertsLayer] = useState(true)
  const [showStationsLayer, setShowStationsLayer] = useState(true)

  const useSchematic = isLiveMode && !liveMeta?.hasGeographicOrigin

  const effectiveSelectedAlert = useMemo(() => {
    if (selectedAlertId) {
      const match = activeAlerts.find((a) => a.alert_id === selectedAlertId)
      if (match) return match
    }
    return activeAlerts[0] || null
  }, [activeAlerts, selectedAlertId])

  const effectiveSelectedAlertId = effectiveSelectedAlert?.alert_id || null

  let defaultIncidentCoord = { row: null, col: null, source: null }
  if (isLiveMode) {
    if (
      effectiveSelectedAlert &&
      typeof effectiveSelectedAlert.row === 'number' &&
      Number.isInteger(effectiveSelectedAlert.row) &&
      effectiveSelectedAlert.row >= 0 &&
      effectiveSelectedAlert.row < GRID_SIZE &&
      typeof effectiveSelectedAlert.col === 'number' &&
      Number.isInteger(effectiveSelectedAlert.col) &&
      effectiveSelectedAlert.col >= 0 &&
      effectiveSelectedAlert.col < GRID_SIZE
    ) {
      defaultIncidentCoord = {
        row: effectiveSelectedAlert.row,
        col: effectiveSelectedAlert.col,
        source: `selected alert ${effectiveSelectedAlert.alert_id}`,
      }
    } else if (simData?.state && typeof simData.state.length === 'number') {
      for (let i = 0; i < simData.state.length; i++) {
        if (simData.state[i] === 1) {
          defaultIncidentCoord = {
            row: Math.floor(i / GRID_SIZE),
            col: i % GRID_SIZE,
            source: 'active burning cell',
          }
          break
        }
      }
    }
  }

  const safetyOverlays = useMemo(
    () => ({
      alerts: showAlertsLayer
        ? activeAlerts.filter(
            (a) =>
              typeof a.row === 'number' &&
              Number.isFinite(a.row) &&
              typeof a.col === 'number' &&
              Number.isFinite(a.col)
          )
        : [],
      stations: showStationsLayer
        ? activeStations.filter(
            (s) =>
              typeof s.row === 'number' &&
              Number.isFinite(s.row) &&
              typeof s.col === 'number' &&
              Number.isFinite(s.col)
          )
        : [],
      selectedAlertId: effectiveSelectedAlertId,
    }),
    [showAlertsLayer, showStationsLayer, activeAlerts, activeStations, effectiveSelectedAlertId]
  )

  const handleSelectAlert = (alert) => {
    setSelectedAlertId(alert.alert_id)
    if (
      !useSchematic &&
      typeof alert.row === 'number' &&
      Number.isFinite(alert.row) &&
      typeof alert.col === 'number' &&
      Number.isFinite(alert.col)
    ) {
      setFocusTarget(cellToLatLng(alert.row, alert.col))
    }
  }

  const handleSelectAssignment = (assignment) => {
    if (
      !useSchematic &&
      typeof assignment.row === 'number' &&
      Number.isFinite(assignment.row) &&
      typeof assignment.col === 'number' &&
      Number.isFinite(assignment.col)
    ) {
      setFocusTarget(cellToLatLng(assignment.row, assignment.col))
    }
  }

  const hasUnavailableDistance = activeAlerts.some(
    (a) => a.distance_to_fire_meters === null
  )

  return (
    <div className="overview-split">
      <div className="map-column">
        <div className="map-stage">
          <div className="leaflet-full">
            {useSchematic ? (
              <SchematicGridCanvas
                riskMatrix={riskMatrix}
                simData={simData}
                layers={SAFETY_MAP_LAYERS}
                units={liveUnits}
                stations={liveStations}
              />
            ) : (
              <WildfireMapCanvas
                riskMatrix={riskMatrix}
                simData={simData}
                layers={SAFETY_MAP_LAYERS}
                focusTarget={focusTarget}
                zoom={13}
                safetyOverlays={safetyOverlays}
              />
            )}
          </div>

          <div className="map-overlay-legend">
            {useSchematic ? (
              <span className="coord" style={{ color: '#e69d45' }}>
                Schematic 64×64 · No CRS/origin
              </span>
            ) : (
              <>
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={showAlertsLayer}
                    onChange={(e) => setShowAlertsLayer(e.target.checked)}
                  />
                  <span className="swatch" style={{ background: '#c4372d', borderRadius: '50%' }} />
                  Safety alerts ({activeAlerts.length})
                </label>
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={showStationsLayer}
                    onChange={(e) => setShowStationsLayer(e.target.checked)}
                  />
                  <span className="swatch" style={{ background: '#27734f', borderRadius: '50%' }} />
                  Stations ({activeStations.length})
                </label>
              </>
            )}
          </div>
        </div>
      </div>

      <aside className="incident-sheet">
        <header className="incident-header-band">
          <div className="incident-title-line">
            <h1>Firefighter Safety &amp; Dispatch</h1>
            <span className="incident-risk-label">
              {isLiveMode ? 'Live Exposure' : 'Multi-Station'}
            </span>
          </div>
          <ProvenanceBanner
            isDemonstration={!isLiveMode}
            backendConnected={backendConnected}
            incompleteNotice={
              isLiveMode
                ? 'Displaying live backend AI exposure, alerts, stations, units, and multi-station dispatch.'
                : hasUnavailableDistance
                  ? 'Some perimeter distances are unavailable and marked explicitly.'
                  : null
            }
          />
        </header>

        {isLiveMode && (
          <FirefighterExposurePanel
            exposureData={liveAiExposure}
            currentStep={liveStep}
          />
        )}

        <AlertCentrePanel
          alerts={activeAlerts}
          selectedAlertId={effectiveSelectedAlertId}
          onSelectAlert={handleSelectAlert}
          isDemonstration={!isLiveMode}
          onAcknowledgeAlert={isLiveMode ? onAcknowledgeAlert : undefined}
          onEvaluateAlerts={isLiveMode ? onEvaluateAlerts : undefined}
          evaluating={isLiveMode ? evaluatingAlerts : false}
          ackPendingId={isLiveMode ? ackPendingId : null}
          loading={isLiveMode ? alertsLoading : false}
          error={isLiveMode ? alertsError : null}
        />

        <MultiStationDispatchPanel
          dispatch={isLiveMode ? null : DEMO_DISPATCH_SUMMARY}
          isDemonstration={!isLiveMode}
          stations={liveStations}
          dispatchPlans={liveDispatchPlans}
          defaultIncidentRow={defaultIncidentCoord.row}
          defaultIncidentCol={defaultIncidentCoord.col}
          coordinateSource={defaultIncidentCoord.source}
          loading={isLiveMode ? dispatchLoading : false}
          error={isLiveMode ? dispatchError : null}
          actionPending={dispatchActionPending}
          onCreateDispatchPlan={isLiveMode ? onCreateDispatchPlan : undefined}
          onApproveDispatchPlan={isLiveMode ? onApproveDispatchPlan : undefined}
        />

        <PersonnelAssignmentTable
          assignments={isLiveMode ? liveUnits : DEMO_DISPATCH_SUMMARY.assignments}
          totalAssignedPersonnel={isLiveMode ? null : DEMO_DISPATCH_SUMMARY.personnel_assigned}
          stationCount={isLiveMode ? liveStations.length : DEMO_DISPATCH_SUMMARY.supporting_stations.length}
          isDemonstration={!isLiveMode}
          onSelectAssignment={!isLiveMode ? handleSelectAssignment : undefined}
          onAllocateResources={isLiveMode ? onAllocateResources : undefined}
          allocationPlan={isLiveMode ? liveAllocationPlan : null}
          allocating={dispatchActionPending}
        />
      </aside>
    </div>
  )
}
