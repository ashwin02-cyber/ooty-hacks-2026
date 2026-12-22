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
      name: /Escalate 6 Reserve Personnel from Mudumalai East Demo Outpost/i,
    })
    await user.click(recButtons[0])

    expect(
      screen.getByText(/Closes personnel gap on Sector Bravo/i)
    ).toBeInTheDocument()
  })

  it('filters recommendation history by status', async () => {
    const user = userEvent.setup()
    render(<ImpactRecommendationsView riskMatrix={new Uint8Array(4096)} simData={{}} />)

    const select = screen.getByLabelText('Filter recommendation history by status')
    await user.selectOptions(select, 'rejected')
    expect(screen.getByText('No recommendations match the selected status.')).toBeInTheDocument()
  })
})
