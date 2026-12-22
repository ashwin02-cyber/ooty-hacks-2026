import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import ImpactRecommendationsView from '../components/impact/ImpactRecommendationsView'

vi.mock('../components/WildfireMapCanvas', () => ({
  default: ({ impactOverlays }) => (
    <div
      data-testid="wildfire-map-mock"
      data-actual={impactOverlays?.actualRegions?.length ?? 0}
      data-threatened={impactOverlays?.threatenedRegions?.length ?? 0}
      data-predicted={impactOverlays?.predictedRegions?.length ?? 0}
    />
  ),
}))

describe('ImpactRecommendationsView', () => {
  it('separates actual, threatened, and predicted regions and marks unavailable exposure explicitly', () => {
    render(<ImpactRecommendationsView riskMatrix={new Uint8Array(4096)} simData={{}} />)

    expect(screen.getByText('DEMONSTRATION DATA')).toBeInTheDocument()
    expect(screen.getByText('Actual affected regions')).toBeInTheDocument()
    expect(screen.getByText('Currently threatened regions')).toBeInTheDocument()
    expect(screen.getByText('Predicted future exposure')).toBeInTheDocument()
    expect(screen.getAllByText('Incomplete — unavailable').length).toBeGreaterThanOrEqual(1)
  })

  it('updates Explainable Decision Panel when a different recommendation is selected', async () => {
    const user = userEvent.setup()
    render(<ImpactRecommendationsView riskMatrix={new Uint8Array(4096)} simData={{}} />)

    expect(
      screen.getByText(/Prevents entrapment of Crew FF-014/i)
    ).toBeInTheDocument()

    const recButtons = screen.getAllByRole('button', {
      name: /Escalate 6 Reserve Personnel from Theppakadu Outpost/i,
    })
    await user.click(recButtons[0])

    expect(
      screen.getByText(/Closes personnel gap on Sector Bravo/i)
    ).toBeInTheDocument()
  })

  it('does not leak demo impact overlays or recommendations into Live Mode', () => {
    render(
      <ImpactRecommendationsView
        riskMatrix={new Uint8Array(4096)}
        simData={{}}
        isLiveMode={true}
        backendConnected={true}
        liveMeta={{ hasGeographicOrigin: true }}
        liveRecommendations={[]}
      />
    )

    const map = screen.getByTestId('wildfire-map-mock')
    expect(map).toHaveAttribute('data-actual', '0')
    expect(map).toHaveAttribute('data-threatened', '0')
    expect(map).toHaveAttribute('data-predicted', '0')
    expect(screen.queryByText(/Upper Mudumalai Canopy Crest/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Escalate 6 Reserve Personnel/i)).not.toBeInTheDocument()
  })

  it('renders valid live backend geographic region bounds and skips invalid/inverted bounds', () => {
    render(
      <ImpactRecommendationsView
        riskMatrix={new Uint8Array(4096)}
        simData={{}}
        isLiveMode={true}
        backendConnected={true}
        liveMeta={{ hasGeographicOrigin: true }}
        liveBackendImpact={{
          assessment_id: 'IMP-GEO-1',
          step: 1,
          overall_severity: 'HIGH',
          summary: {},
          currently_affected_regions: [
            {
              region_id: 'ZONE-VALID',
              name: 'Valid Geo Zone',
              bounds: { row_start: 4, row_end: 22, col_start: 10, col_end: 34 },
            },
            {
              region_id: 'ZONE-INVERTED',
              name: 'Inverted Zone',
              bounds: { row_start: 30, row_end: 10, col_start: 5, col_end: 8 },
            },
          ],
          potentially_vulnerable_regions: [
            {
              region_id: 'ZONE-OOB',
              name: 'Out of Bounds Zone',
              bounds: { row_start: 0, row_end: 64, col_start: 0, col_end: 10 },
            },
          ],
          predicted_affected_regions: [
            {
              region_id: 'ZONE-PRED',
              name: 'Predicted Geo Zone',
              bounds: { row_start: 10, row_end: 15, col_start: 12, col_end: 18 },
            },
          ],
          all_regions: [],
        }}
        liveRecommendations={[]}
      />
    )

    const map = screen.getByTestId('wildfire-map-mock')
    expect(map).toHaveAttribute('data-actual', '1')
    expect(map).toHaveAttribute('data-threatened', '0')
    expect(map).toHaveAttribute('data-predicted', '1')
  })

  it('filters recommendation history by status', async () => {
    const user = userEvent.setup()
    render(<ImpactRecommendationsView riskMatrix={new Uint8Array(4096)} simData={{}} />)

    const select = screen.getByLabelText('Filter recommendation history by status')
    await user.selectOptions(select, 'rejected')
    expect(screen.getByText('No recommendations match the selected status.')).toBeInTheDocument()
  })
})
