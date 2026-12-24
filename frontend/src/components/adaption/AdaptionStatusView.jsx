import { useCallback, useEffect, useState } from 'react'
import { getAdaptionStatus } from '../../api/adaption'
import ProvenanceBanner from '../ProvenanceBanner'

function formatBytesMb(bytes) {
  if (typeof bytes !== 'number' || !Number.isFinite(bytes) || bytes < 0) return '—'
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function artifactBasename(path) {
  if (!path || typeof path !== 'string') return '—'
  const parts = path.split(/[\\/]/)
  return parts[parts.length - 1] || path
}

function StatusPill({ tone, children }) {
  const styles = {
    green: {
      background: 'rgba(38, 112, 76, 0.14)',
      color: '#1b5a3c',
      border: '1px solid rgba(38, 112, 76, 0.45)',
    },
    blue: {
      background: 'rgba(37, 99, 168, 0.12)',
      color: '#1d4d82',
      border: '1px solid rgba(37, 99, 168, 0.42)',
    },
    amber: {
      background: 'rgba(184, 110, 24, 0.14)',
      color: '#8a510e',
      border: '1px solid rgba(184, 110, 24, 0.45)',
    },
    grey: {
      background: 'rgba(86, 96, 90, 0.10)',
      color: '#434d47',
      border: '1px solid rgba(86, 96, 90, 0.35)',
    },
  }
  return (
    <span className="fl-severity-badge" style={styles[tone] || styles.grey}>
      {children}
    </span>
  )
}

export default function AdaptionStatusView({ backendConnected = false }) {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [lastRefreshed, setLastRefreshed] = useState(null)

  const loadStatus = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getAdaptionStatus()
      setStatus(res?.data || res)
      setLastRefreshed(new Date().toLocaleTimeString())
    } catch (err) {
      setError(err?.message || 'Failed to retrieve Adaption AI integration status')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => {
      loadStatus()
    }, 0)
    return () => clearTimeout(timer)
  }, [loadStatus])

  const isAdaptiveCompleted =
    status?.adaptation_status === 'completed_cached' && Boolean(status?.last_operation_id)
  const isArtifactAvailable = Boolean(status?.artifact_exists && status?.exported_artifact)
  const isApiConnected = Boolean(status?.api_key_configured)
  const rowsProcessed = status?.exported_rows ?? status?.rows ?? null
  const isAutoScientistNotRun =
    !status?.autoscientist_status || status?.autoscientist_status === 'not_executed'

  return (
    <div className="analytics-wrap">
      <div className="analytics-page">
        <header className="analytics-head">
          <div>
            <h1>Adaption AI Integration</h1>
            <p>
              Independent status reporting for historical Adaptive Data execution, offline cache
              availability, current API connection, and AutoScientist — no fabricated calls.
            </p>
          </div>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
            {lastRefreshed && (
              <span className="coord" style={{ fontSize: 12, color: '#56605a' }}>
                Checked {lastRefreshed}
              </span>
            )}
            <button type="button" className="fl-btn" onClick={loadStatus} disabled={loading}>
              {loading ? 'Refreshing…' : 'Refresh Status'}
            </button>
          </div>
        </header>

        {error && (
          <div className="fl-error-banner" role="alert" style={{ marginTop: 12 }}>
            {error}
          </div>
        )}

        {status && isAdaptiveCompleted && (
          <section
            aria-label="Primary Adaption AI execution summary"
            style={{
              marginTop: 14,
              padding: '14px 18px',
              background: '#eef5f1',
              border: '1px solid rgba(38, 112, 76, 0.42)',
              borderLeft: '4px solid #26704c',
              borderRadius: 2,
              display: 'flex',
              flexDirection: 'column',
              gap: 8,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <StatusPill tone="green">ADAPTIVE DATA — COMPLETED</StatusPill>
              <StatusPill tone="green">REAL API EXECUTION VERIFIED</StatusPill>
              {rowsProcessed != null && (
                <StatusPill tone="blue">
                  {rowsProcessed} / {status.rows ?? rowsProcessed} ROWS PROCESSED
                </StatusPill>
              )}
              <StatusPill tone={isArtifactAvailable ? 'blue' : 'amber'}>
                {isArtifactAvailable
                  ? 'OFFLINE ARTIFACT AVAILABLE'
                  : 'OFFLINE ARTIFACT MISSING'}
              </StatusPill>
            </div>
            <p style={{ margin: 0, fontSize: 13, color: '#27352e' }}>
              A genuine Adaption AI Adaptive Data enrichment run completed and its output is
              {isArtifactAvailable
                ? ' cached locally for offline use without requiring an active API key.'
                : ' recorded in the manifest, though the CSV file is currently missing on disk.'}{' '}
              Note: Adaptive Data performs <strong>text enrichment</strong>, not model-weight
              fine-tuning.
            </p>
          </section>
        )}

        {status && !isAdaptiveCompleted && (
          <ProvenanceBanner
            isDemonstration={
              !status.offline_fallback_available && status.adaptation_status === 'not_executed'
            }
            backendConnected={backendConnected}
            incompleteNotice="No completed Adaptive Data run recorded in the local manifest yet."
          />
        )}

        {status && (
          <>
            <section className="sheet-section" style={{ marginTop: 14 }}>
              <div className="sheet-section-head">
                <h2>A. Historical Adaptive Data Execution</h2>
                <StatusPill tone={isAdaptiveCompleted ? 'green' : 'amber'}>
                  {isAdaptiveCompleted
                    ? 'COMPLETED'
                    : String(status.adaptation_status || 'not_executed')
                        .replace(/_/g, ' ')
                        .toUpperCase()}
                </StatusPill>
              </div>
              <dl className="kv-grid">
                <dt>Rows processed</dt>
                <dd className="coord">
                  {rowsProcessed != null
                    ? `${rowsProcessed} / ${status.rows ?? rowsProcessed} (${status.training_type || 'instruction_dataset'})`
                    : '—'}
                </dd>
                <dt>Source dataset ID</dt>
                <dd className="coord">{status.dataset_id || 'None yet'}</dd>
                <dt>Output dataset ID</dt>
                <dd className="coord">{status.output_dataset_id || '—'}</dd>
                <dt>Operation / run ID</dt>
                <dd className="coord">{status.last_operation_id || 'None yet'}</dd>
                <dt>Exported artifact</dt>
                <dd className="coord">
                  {status.exported_artifact
                    ? `${artifactBasename(status.exported_artifact)} · ${formatBytesMb(status.artifact_bytes)} (${
                        isArtifactAvailable ? 'AVAILABLE' : 'MISSING ON DISK'
                      })`
                    : 'Not exported yet'}
                </dd>
                <dt>Artifact path</dt>
                <dd className="coord" style={{ wordBreak: 'break-all' }}>
                  {status.exported_artifact || '—'}
                </dd>
                <dt>Cache availability</dt>
                <dd>
                  <StatusPill tone={isArtifactAvailable ? 'blue' : 'amber'}>
                    {isArtifactAvailable ? 'AVAILABLE OFFLINE' : 'UNAVAILABLE'}
                  </StatusPill>
                </dd>
                <dt>Last successful execution</dt>
                <dd className="coord">{status.finished_at || status.uploaded_at || '—'}</dd>
                <dt>Estimated credits (pre-flight quote)</dt>
                <dd className="coord">
                  {status.estimated_credits_consumed != null
                    ? `${status.estimated_credits_consumed} credits quoted · Actual charged credits not exposed by SDK`
                    : '—'}
                </dd>
                <dt>Estimated duration</dt>
                <dd className="coord">
                  {status.estimated_minutes != null ? `${status.estimated_minutes} min` : '—'}
                </dd>
                <dt>Run estimate flag</dt>
                <dd className="coord">
                  {status.estimate_flag === false
                    ? 'false (actual pipeline run launched)'
                    : status.estimate_flag === true
                      ? 'true (quote only, no run launched)'
                      : '—'}
                </dd>
                <dt>Enrichment scope</dt>
                <dd>Text enrichment (instruction completions) — not model-weight fine-tuning</dd>
              </dl>
              {status.cache_error && (
                <div className="fl-error-banner" role="alert" style={{ marginTop: 10 }}>
                  {status.cache_error}
                </div>
              )}
              <p className="fl-muted-inline" style={{ marginTop: 10, fontSize: 13 }}>
                {status.note}
              </p>
            </section>

            <section className="sheet-section" style={{ marginTop: 14 }}>
              <div className="sheet-section-head">
                <h2>B. Current API Connection</h2>
                <StatusPill tone={isApiConnected ? 'green' : 'amber'}>
                  {isApiConnected ? 'READY (KEY CONFIGURED)' : 'DISCONNECTED'}
                </StatusPill>
              </div>
              <dl className="kv-grid">
                <dt>Current API connection</dt>
                <dd>
                  {isApiConnected
                    ? 'API key configured locally (no new paid operation triggered by Refresh Status)'
                    : 'Disconnected — ADAPTION_API_KEY not configured in this backend process'}
                </dd>
                <dt>SDK installed ({status.sdk_package})</dt>
                <dd className="coord">{status.sdk_installed ? 'Yes' : 'No'}</dd>
                <dt>API key</dt>
                <dd className="coord">{isApiConnected ? 'Configured (value hidden)' : 'Not configured'}</dd>
                <dt>Offline impact</dt>
                <dd>
                  Core FIRELINE simulation, ML inference, and the cached Adaption artifact continue
                  normally while the API is disconnected.
                </dd>
                <dt>Credit balance note</dt>
                <dd>{status.credit_balance_note}</dd>
                <dt>Documentation</dt>
                <dd>
                  <a href={status.docs_url} target="_blank" rel="noreferrer">
                    {status.docs_url}
                  </a>
                </dd>
              </dl>
            </section>

            <section className="sheet-section" style={{ marginTop: 14 }}>
              <div className="sheet-section-head">
                <h2>C. AutoScientist</h2>
                <StatusPill tone={isAutoScientistNotRun ? 'grey' : 'green'}>
                  {isAutoScientistNotRun
                    ? 'NOT EXECUTED'
                    : String(status.autoscientist_status).toUpperCase()}
                </StatusPill>
              </div>
              <p className="fl-muted-inline" style={{ margin: 0, fontSize: 13 }}>
                {isAutoScientistNotRun
                  ? 'No AutoScientist model-training experiment has been launched. Local wildfire intensity ML training and incremental warm-start experiments are tracked separately under History & Analytics.'
                  : `AutoScientist status: ${status.autoscientist_status}`}
              </p>
            </section>
          </>
        )}
      </div>
    </div>
  )
}
