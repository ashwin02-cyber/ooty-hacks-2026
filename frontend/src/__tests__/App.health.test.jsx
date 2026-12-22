import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { ApiError, checkBackendHealth } from '../api/client'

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

describe('App backend health & network handling', () => {
  beforeEach(() => {
    Object.defineProperty(window.navigator, 'onLine', {
      configurable: true,
      value: true,
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.clearAllMocks()
  })

  it('renders initial checking state immediately without blocking dashboard', async () => {
    let resolveHealth
    checkBackendHealth.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveHealth = resolve
        })
    )

    render(<App />)
    expect(screen.getByText(/Checking backend… · Demo mode/i)).toBeInTheDocument()
    expect(screen.getByText('Mudumalai-Region Forest Demonstration Scenario')).toBeInTheDocument()

    await waitFor(() => {
      expect(resolveHealth).toBeTypeOf('function')
    })
    await act(async () => {
      resolveHealth({ online: true, error: null })
    })
  })

  it('transitions to connected state when /health returns online', async () => {
    checkBackendHealth.mockResolvedValue({ online: true, error: null })

    render(<App />)
    await waitFor(() => {
      expect(screen.getByText('Backend connected · Illustrative simulation')).toBeInTheDocument()
    })
    expect(screen.queryByRole('button', { name: 'Retry backend connection' })).not.toBeInTheDocument()
  })

  it('transitions to offline demo state with Retry button when /health fails', async () => {
    checkBackendHealth.mockResolvedValue({
      online: false,
      error: new ApiError('Backend service unreachable', { code: 'NETWORK_ERROR' }),
    })

    render(<App />)
    await waitFor(() => {
      expect(screen.getByText('Demonstration data · Backend offline')).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: 'Retry backend connection' })).toBeInTheDocument()
  })

  it('handles browser offline and online events', async () => {
    checkBackendHealth.mockResolvedValue({
      online: false,
      error: new ApiError('Backend service unreachable', { code: 'NETWORK_ERROR' }),
    })

    render(<App />)
    await waitFor(() => {
      expect(screen.getByText('Demonstration data · Backend offline')).toBeInTheDocument()
    })

    act(() => {
      window.dispatchEvent(new Event('offline'))
    })
    expect(screen.getByText('Network offline · Demo mode')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Retry backend connection' })).not.toBeInTheDocument()

    checkBackendHealth.mockResolvedValue({ online: true, error: null })
    act(() => {
      window.dispatchEvent(new Event('online'))
    })
    await waitFor(() => {
      expect(screen.getByText('Backend connected · Illustrative simulation')).toBeInTheDocument()
    })
  })

  it('retries health check cleanly without duplicate active requests', async () => {
    const user = userEvent.setup()
    const signals = []
    checkBackendHealth.mockImplementation(async (_timeout, signal) => {
      signals.push(signal)
      return {
        online: false,
        error: new ApiError('Backend service unreachable', { code: 'NETWORK_ERROR' }),
      }
    })

    render(<App />)
    const retryBtn = await screen.findByRole('button', { name: 'Retry backend connection' })
    expect(checkBackendHealth).toHaveBeenCalledTimes(1)

    checkBackendHealth.mockImplementationOnce(async (_timeout, signal) => {
      signals.push(signal)
      return { online: true, error: null }
    })

    await user.click(retryBtn)
    await waitFor(() => {
      expect(screen.getByText('Backend connected · Illustrative simulation')).toBeInTheDocument()
    })
    expect(checkBackendHealth).toHaveBeenCalledTimes(2)
    expect(signals[0].aborted).toBe(true)
    expect(signals[1].aborted).toBe(false)
  })

  it('cleans up event listeners and aborts pending health requests on unmount', async () => {
    const addSpy = vi.spyOn(window, 'addEventListener')
    const removeSpy = vi.spyOn(window, 'removeEventListener')
    let capturedSignal = null

    checkBackendHealth.mockImplementation((_timeout, signal) => {
      capturedSignal = signal
      return new Promise(() => {})
    })

    const { unmount } = render(<App />)
    await waitFor(() => {
      expect(capturedSignal).not.toBeNull()
    })
    expect(capturedSignal.aborted).toBe(false)

    unmount()
    expect(capturedSignal.aborted).toBe(true)
    expect(addSpy).toHaveBeenCalledWith('online', expect.any(Function))
    expect(addSpy).toHaveBeenCalledWith('offline', expect.any(Function))
    expect(removeSpy).toHaveBeenCalledWith('online', expect.any(Function))
    expect(removeSpy).toHaveBeenCalledWith('offline', expect.any(Function))
  })
})
