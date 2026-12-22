import { useMemo, useState } from 'react'
import { cellToLatLng } from '../../data/demoWildfireData'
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
  unitsError = null,
  liveStations = [],
  stationsError = null,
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
  const [selectedAlertId, setSelectedAlertId] = useState(() =>
    isLiveMode ? null : DEMO_FIREFIGHTER_ALERTS[0]?.alert_id || null
  )
  const [focusTarget, setFocusTarget] = useState(null)
  const [showAlertsLayer, setShowAlertsLayer] = useState(true)
  const [showStationsLayer, setShowStationsLayer] = useState(true)

  const useSchematic = isLiveMode && !liveMeta?.hasGeographicOrigin

  const selectedAlert = useMemo(
    () => activeAlerts.find((a) => a.alert_id === selectedAlertId) || null,
    [activeAlerts, selectedAlertId]
  )

  const safetyOverlays = useMemo(
    () => ({
      alerts: showAlertsLayer ? (isLiveMode ? liveAlerts : DEMO_FIREFIGHTER_ALERTS) : [],
      stations: showStationsLayer ? (isLiveMode ? liveStations : DEMO_STATIONS) : [],
      selectedAlertId: selectedAlert?.alert_id || null,
    }),
    [showAlertsLayer, showStationsLayer, isLiveMode, liveAlerts, liveStations, selectedAlert]
  )

  const handleSelectAlert = (alert) => {
    setSelectedAlertId(alert.alert_id)
    if (
      !useSchematic &&
      Number.isInteger(alert?.row) &&
      Number.isInteger(alert?.col) &&
      alert.row >= 0 &&
      alert.row < 64 &&
      alert.col >= 0 &&
      alert.col < 64
    ) {
      setFocusTarget(cellToLatLng(alert.row, alert.col))
    }
  }

  const handleSelectAssignment = (assignment) => {
    if (
      Number.isInteger(assignment?.row) &&
      Number.isInteger(assignment?.col) &&
      assignment.row >= 0 &&
      assignment.row < 64 &&
      assignment.col >= 0 &&
      assignment.col < 64
    ) {
      setFocusTarget(cellToLatLng(assignment.row, assignment.col))
    }
  }

  const hasUnavailableDistance = DEMO_FIREFIGHTER_ALERTS.some(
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
                  Safety alerts ({isLiveMode ? liveAlerts.length : DEMO_FIREFIGHTER_ALERTS.length})
                </label>
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={showStationsLayer}
                    onChange={(e) => setShowStationsLayer(e.target.checked)}
                  />
                  <span className="swatch" style={{ background: '#27734f', borderRadius: '50%' }} />
                  Stations ({isLiveMode ? liveStations.length : DEMO_STATIONS.length})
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
          {isLiveMode && (unitsError || stationsError) && (
            <div className="fl-error-banner" role="alert" style={{ marginTop: 8 }}>
              {[unitsError, stationsError].filter(Boolean).join(' · ')}
            </div>
          )}
        </header>

        {isLiveMode && (
          <FirefighterExposurePanel
            exposureData={liveAiExposure}
            currentStep={liveStep}
          />
        )}

        <AlertCentrePanel
          alerts={activeAlerts}
          selectedAlertId={selectedAlertId}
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
          selectedAlert={isLiveMode ? selectedAlert : null}
          stations={liveStations}
          dispatchPlans={liveDispatchPlans}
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
