import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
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

describe('App simulation controls', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    checkBackendHealth.mockResolvedValue({ online: false, error: null })
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
    vi.clearAllMocks()
  })

  it('starts at T+08 in Paused state', () => {
    render(<App />)
    expect(screen.getByText('T+08 · Paused')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Run' })).toBeInTheDocument()
  })

  it('runs, pauses, and resumes simulation progression', () => {
    render(<App />)

    fireEvent.click(screen.getByRole('button', { name: 'Run' }))
    expect(screen.getByText('T+08 · Running')).toBeInTheDocument()

    act(() => {
      vi.advanceTimersByTime(950)
    })
    expect(screen.getByText('T+09 · Running')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Pause' }))
    expect(screen.getByText('T+09 · Paused')).toBeInTheDocument()

    act(() => {
      vi.advanceTimersByTime(2500)
    })
    expect(screen.getByText('T+09 · Paused')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Run' }))
    expect(screen.getByText('T+09 · Running')).toBeInTheDocument()

    act(() => {
      vi.advanceTimersByTime(950)
    })
    expect(screen.getByText('T+10 · Running')).toBeInTheDocument()
  })

  it('steps exactly one timestep while paused and resets to T+00', () => {
    render(<App />)

    fireEvent.click(screen.getByRole('button', { name: 'Step' }))
    expect(screen.getByText('T+09 · Paused')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Reset' }))
    expect(screen.getByText('T+00 · Paused')).toBeInTheDocument()
  })

  it('completes automatically at T+24 and restarts from T+00 when Run is clicked', () => {
    render(<App />)

    const slider = screen.getByLabelText('Simulation timestep')
    fireEvent.change(slider, { target: { value: '23' } })
    expect(screen.getByText('T+23 · Paused')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Run' }))
    expect(screen.getByText('T+23 · Running')).toBeInTheDocument()

    act(() => {
      vi.advanceTimersByTime(950)
    })
    expect(screen.getByText('T+24 · Running')).toBeInTheDocument()

    act(() => {
      vi.advanceTimersByTime(0)
    })
    expect(screen.getByText('T+24 · Complete')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Step' })).toBeDisabled()

    fireEvent.click(screen.getByRole('button', { name: 'Run' }))
    expect(screen.getByText('T+00 · Running')).toBeInTheDocument()

    act(() => {
      vi.advanceTimersByTime(950)
    })
    expect(screen.getByText('T+01 · Running')).toBeInTheDocument()
  })
})
