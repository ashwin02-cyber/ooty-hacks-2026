import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { checkBackendHealth } from './api/client'
import './App.css'
import { buildRiskMatrix, simulateGridAtTimestep } from './data/demoWildfireData'
import CommandOverview from './components/CommandOverview'
import TacticalMapView from './components/TacticalMapView'
import HistoryAnalyticsView from './components/HistoryAnalyticsView'
import ErrorBoundary from './components/ErrorBoundary'

const TABS = ['Command Overview', 'Tactical Map', 'History & Analytics']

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

  const riskMatrix = useMemo(() => buildRiskMatrix(), [])
  const simData = useMemo(
    () => simulateGridAtTimestep(timestep, riskMatrix),
    [timestep, riskMatrix]
  )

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

  useEffect(() => {
    if (simStatus !== 'Running') return
    const timer = setTimeout(() => {
      if (timestep >= 24) {
        setSimStatus('Complete')
      } else {
        setTimestep((prev) => Math.min(24, prev + 1))
      }
    }, timestep >= 24 ? 0 : 950)
    return () => clearTimeout(timer)
  }, [simStatus, timestep])

  const handleTogglePlay = () => {
    if (simStatus === 'Running') {
      setSimStatus('Paused')
    } else {
      if (timestep >= 24) setTimestep(0)
      setSimStatus('Running')
    }
  }

  const handleStepForward = () => {
    setSimStatus('Paused')
    setTimestep((prev) => Math.min(24, prev + 1))
  }

  const handleResetSim = () => {
    setSimStatus('Paused')
    setTimestep(0)
  }

  const handleSetTimestep = (step) => {
    setSimStatus('Paused')
    setTimestep(step)
  }

  const provenanceLabel = !networkOnline
    ? 'Network offline · Demo mode'
    : healthStatus === 'checking'
      ? 'Checking backend… · Demo mode'
      : healthStatus === 'online'
        ? 'Backend connected · Illustrative simulation'
        : 'Demonstration data · Backend offline'

  return (
    <div className="fl-shell">
      <header className="fl-header">
        <div className="fl-header-left">
          <button
            className="fl-menu-toggle"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label="Toggle navigation"
          >
            Menu
          </button>

          <div className="fl-brand">
            <span className="fl-brand-name">FIRELINE</span>
            <span className="fl-brand-sub">Wildfire Intelligence &amp; Response Coordination</span>
          </div>

          <nav className={`fl-nav ${menuOpen ? 'open' : ''}`}>
            {TABS.map((tab) => (
              <button
                key={tab}
                className={`fl-nav-tab ${activeTab === tab ? 'active' : ''}`}
                onClick={() => {
                  setActiveTab(tab)
                  setMenuOpen(false)
                }}
              >
                {tab}
              </button>
            ))}
          </nav>
        </div>

        <div className="fl-header-right">
          <span className="coord">T+{String(timestep).padStart(2, '0')} · {simStatus}</span>
          <span className="fl-status-sep">|</span>
          <div className="fl-provenance" title={healthError || undefined}>
            <span className={`fl-dot ${healthStatus === 'online' && networkOnline ? 'online' : ''}`} />
            <span>{provenanceLabel}</span>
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
      </header>

      <main>
        <ErrorBoundary key={activeTab}>
          {activeTab === 'Command Overview' && (
            <CommandOverview
              riskMatrix={riskMatrix}
              simData={simData}
              timestep={timestep}
              simStatus={simStatus}
              onTogglePlay={handleTogglePlay}
              onStepForward={handleStepForward}
              onResetSim={handleResetSim}
              onSetTimestep={handleSetTimestep}
              onOpenMap={() => setActiveTab('Tactical Map')}
            />
          )}

          {activeTab === 'Tactical Map' && (
            <TacticalMapView
              riskMatrix={riskMatrix}
              simData={simData}
              timestep={timestep}
              simStatus={simStatus}
              onTogglePlay={handleTogglePlay}
              onStepForward={handleStepForward}
              onResetSim={handleResetSim}
              onSetTimestep={handleSetTimestep}
            />
          )}

          {activeTab === 'History & Analytics' && <HistoryAnalyticsView />}
        </ErrorBoundary>
      </main>
    </div>
  )
}

export default App
