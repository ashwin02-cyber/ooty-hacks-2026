import { useMemo, useState } from 'react'
import { cellToLatLng } from '../../data/demoWildfireData'
import { normalizeRegionBounds } from '../../api/adapters'
import {
  DEMO_IMPACT_ASSESSMENT,
  DEMO_RECOMMENDATIONS,
} from '../../data/demoImpactData'
import WildfireMapCanvas from '../WildfireMapCanvas'
import SchematicGridCanvas from '../SchematicGridCanvas'
import ProvenanceBanner from '../ProvenanceBanner'
import ImpactAssessmentPanel from './ImpactAssessmentPanel'
import LiveImpactPanel from './LiveImpactPanel'
import ActionRecommendationCentre from './ActionRecommendationCentre'
import ExplainableDecisionPanel from './ExplainableDecisionPanel'
import RecommendationHistoryTable from './RecommendationHistoryTable'

const IMPACT_MAP_LAYERS = {
  gridLines: false,
  fireCells: true,
  riskZones: true,
  predictedSpread: true,
  responseUnits: false,
}

export default function ImpactRecommendationsView({
  riskMatrix,
  simData,
  backendConnected = false,
  isLiveMode = false,
  liveMeta = null,
  liveStep = 0,
  liveBackendImpact = null,
  liveAiImpact = null,
  impactLoading = false,
  impactError = null,
  onReassessImpact,
  liveRecommendations = [],
  recsLoading = false,
  recsError = null,
  recUpdatePendingId = null,
  onUpdateRecommendationStatus,
}) {
  const activeRecommendations = isLiveMode ? liveRecommendations : DEMO_RECOMMENDATIONS
  const [selectedRecId, setSelectedRecId] = useState(() =>
    isLiveMode ? null : DEMO_RECOMMENDATIONS[0]?.recommendation_id || null
  )
  const [focusTarget, setFocusTarget] = useState(null)
  const [showActual, setShowActual] = useState(true)
  const [showThreatened, setShowThreatened] = useState(true)
  const [showPredicted, setShowPredicted] = useState(true)

  const useSchematic = isLiveMode && !liveMeta?.hasGeographicOrigin

  const selectedRecommendation = useMemo(
    () =>
      activeRecommendations.find((r) => r.recommendation_id === selectedRecId) ||
      activeRecommendations[0] ||
      null,
    [activeRecommendations, selectedRecId]
  )

  const normalizeRegions = (regions) =>
    Array.isArray(regions)
      ? regions
          .map((reg) => {
            const bounds = normalizeRegionBounds(reg?.bounds)
            if (!bounds) return null
            return {
              ...reg,
              region_name: reg.region_name || reg.name || reg.region_id,
              bounds,
            }
          })
          .filter(Boolean)
      : []

  const impactOverlays = useMemo(() => {
    if (isLiveMode) {
      if (!liveMeta?.hasGeographicOrigin || !liveBackendImpact) {
        return {
          actualRegions: [],
          threatenedRegions: [],
          predictedRegions: [],
        }
      }
      return {
        actualRegions: showActual
          ? normalizeRegions(liveBackendImpact.currently_affected_regions)
          : [],
        threatenedRegions: showThreatened
          ? normalizeRegions(liveBackendImpact.potentially_vulnerable_regions)
          : [],
        predictedRegions: showPredicted
          ? normalizeRegions(liveBackendImpact.predicted_affected_regions)
          : [],
      }
    }
    return {
      actualRegions: showActual ? DEMO_IMPACT_ASSESSMENT.actual_affected_regions : [],
      threatenedRegions: showThreatened ? DEMO_IMPACT_ASSESSMENT.threatened_regions : [],
      predictedRegions: showPredicted ? DEMO_IMPACT_ASSESSMENT.predicted_exposure_regions : [],
    }
  }, [isLiveMode, liveMeta, liveBackendImpact, showActual, showThreatened, showPredicted])

  const handleSelectRegion = (region) => {
    const bounds = normalizeRegionBounds(region?.bounds)
    if (useSchematic || !bounds) return
    const centerRow = Math.round((bounds.min_row + bounds.max_row) / 2)
    const centerCol = Math.round((bounds.min_col + bounds.max_col) / 2)
    setFocusTarget(cellToLatLng(centerRow, centerCol))
  }

  return (
    <div className="overview-split">
      <div className="map-column">
        <div className="map-stage">
          <div className="leaflet-full">
            {useSchematic ? (
              <SchematicGridCanvas
                riskMatrix={riskMatrix}
                simData={simData}
                layers={IMPACT_MAP_LAYERS}
              />
            ) : (
              <WildfireMapCanvas
                riskMatrix={riskMatrix}
                simData={simData}
                layers={IMPACT_MAP_LAYERS}
                focusTarget={focusTarget}
                zoom={13}
                units={isLiveMode ? [] : undefined}
                impactOverlays={impactOverlays}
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
                    checked={showActual}
                    onChange={(e) => setShowActual(e.target.checked)}
                  />
                  <span className="swatch" style={{ background: '#c4372d' }} />
                  Actual affected
                </label>
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={showThreatened}
                    onChange={(e) => setShowThreatened(e.target.checked)}
                  />
                  <span className="swatch" style={{ background: '#b86e18' }} />
                  Threatened
                </label>
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={showPredicted}
                    onChange={(e) => setShowPredicted(e.target.checked)}
                  />
                  <span className="swatch" style={{ background: '#7b6f2b' }} />
                  Predicted exposure
                </label>
              </>
            )}
          </div>
        </div>
      </div>

      <aside className="incident-sheet">
        <header className="incident-header-band">
          <div className="incident-title-line">
            <h1>Regional Impact &amp; Actions</h1>
            <span className="incident-risk-label">
              {isLiveMode ? 'Live Impact' : 'Advisory'}
            </span>
          </div>
          <ProvenanceBanner
            isDemonstration={!isLiveMode}
            backendConnected={backendConnected}
            incompleteNotice={
              isLiveMode
                ? 'Displaying live backend regional impact and explainable recommendations.'
                : !DEMO_IMPACT_ASSESSMENT.assessment_complete
                  ? 'Partial assessment: unavailable exposure fields are marked explicitly.'
                  : null
            }
          />
        </header>

        {isLiveMode ? (
          <LiveImpactPanel
            backendImpact={liveBackendImpact}
            aiImpact={liveAiImpact}
            currentStep={liveStep}
            loading={impactLoading}
            error={impactError}
            onReassessImpact={onReassessImpact}
          />
        ) : (
          <ImpactAssessmentPanel
            impact={DEMO_IMPACT_ASSESSMENT}
            onSelectRegion={handleSelectRegion}
          />
        )}

        <ActionRecommendationCentre
          recommendations={activeRecommendations}
          selectedRecId={selectedRecommendation?.recommendation_id || null}
          onSelectRecommendation={(rec) => setSelectedRecId(rec.recommendation_id)}
          isDemonstration={!isLiveMode}
          loading={isLiveMode ? recsLoading : false}
          error={isLiveMode ? recsError : null}
        />

        <ExplainableDecisionPanel
          recommendation={selectedRecommendation}
          isDemonstration={!isLiveMode}
          onUpdateStatus={isLiveMode ? onUpdateRecommendationStatus : undefined}
          updatingStatus={
            Boolean(recUpdatePendingId) &&
            recUpdatePendingId === selectedRecommendation?.recommendation_id
          }
        />

        <RecommendationHistoryTable
          recommendations={activeRecommendations}
          onSelectRecommendation={(rec) => setSelectedRecId(rec.recommendation_id)}
          isDemonstration={!isLiveMode}
        />
      </aside>
    </div>
  )
}
