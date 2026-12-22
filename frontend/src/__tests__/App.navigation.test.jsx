import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { checkBackendHealth } from '../api/client'

vi.mock('../components/WildfireMapCanvas', () => ({
  default: () => <div data-testid="wildfire-map-mock" />,
}))

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    checkBackendHealth: vi.fn(),
  }
})

describe('App navigation across all 5 views', () => {
  beforeEach(() => {
    checkBackendHealth.mockResolvedValue({ online: false, error: null })
  })

  it('switches cleanly between Command Overview, Tactical Map, Dispatch & Alerts, Impact & Actions, and History & Analytics', async () => {
    const user = userEvent.setup()
    render(<App />)

    expect(screen.getByText('Mudumalai-Region Forest Demonstration Scenario')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Dispatch & Alerts' }))
    expect(screen.getByText('Firefighter Safety & Dispatch')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Impact & Actions' }))
    expect(screen.getByText('Regional Impact & Actions')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Tactical Map' }))
    expect(screen.getByText('Cell inspection')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'History & Analytics' }))
    expect(screen.getByText('History & Operational Analytics')).toBeInTheDocument()
  })
})
