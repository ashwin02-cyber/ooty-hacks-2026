import { useCallback, useEffect, useState } from 'react'
import { getAdaptionStatus } from '../../api/adaption'
import ProvenanceBanner from '../ProvenanceBanner'

export default function AdaptionStatusView({ backendConnected = false }) {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const loadStatus = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getAdaptionStatus()
      setStatus(res?.data || res)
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

  return (
    <div className="analytics-wrap">
      <div className="analytics-page">
        <header className="analytics-head">
          <div>
            <h1>Adaption AI Integration</h1>
            <p>
              Mandatory Ooty Hacks 2026 platform integration status — honest reporting with offline
              cache support (no fabricated API calls or credit usage)
            </p>
          </div>
          <button type="button" className="fl-btn" onClick={loadStatus} disabled={loading}>
            {loading ? 'Checking…' : 'Refresh Status'}
          </button>
        </header>

        <ProvenanceBanner
          isDemonstration={!status?.offline_fallback_available && status?.adaptation_status === 'not_executed'}
          backendConnected={backendConnected}
          incompleteNotice="No Adaption API calls are fabricated. Real execution requires `pip install adaption` and `ADAPTION_API_KEY` set locally."
        />

        {error && (
          <div className="fl-error-banner" role="alert" style={{ marginTop: 12 }}>
            {error}
          </div>
        )}

        {status && (
          <section className="sheet-section" style={{ marginTop: 14 }}>
            <div className="sheet-section-head">
              <h2>Platform &amp; SDK status</h2>
              <span className="coord">{status.connection_status}</span>
            </div>
            <dl className="kv-grid">
              <dt>SDK installed (`{status.sdk_package}`)</dt>
              <dd className="coord">{status.sdk_installed ? 'Yes' : 'No'}</dd>
              <dt>ADAPTION_API_KEY configured</dt>
              <dd className="coord">{status.api_key_configured ? 'Set (value hidden)' : 'Not set'}</dd>
              <dt>Adaptive Data status</dt>
              <dd className="coord">{status.adaptation_status}</dd>
              <dt>AutoScientist status</dt>
              <dd className="coord">{status.autoscientist_status}</dd>
              <dt>Dataset ID</dt>
              <dd className="coord">{status.dataset_id || 'None yet'}</dd>
              <dt>Upload status</dt>
              <dd className="coord">{status.upload_status || 'Not uploaded'}</dd>
              <dt>Uploaded at</dt>
              <dd className="coord">{status.uploaded_at || '—'}</dd>
              <dt>Prepared rows / type</dt>
              <dd className="coord">
                {status.rows != null
                  ? `${status.rows} rows · ${status.training_type || 'instruction_dataset'}`
                  : '—'}
              </dd>
              <dt>Estimated credits (not charged)</dt>
              <dd className="coord">
                {status.estimated_credits_consumed != null
                  ? `${status.estimated_credits_consumed} credits (estimate_flag: ${String(status.estimate_flag)})`
                  : '—'}
              </dd>
              <dt>Estimated duration</dt>
              <dd className="coord">
                {status.estimated_minutes != null
                  ? `${status.estimated_minutes} min`
                  : '—'}
              </dd>
              <dt>Last operation ID</dt>
              <dd className="coord">{status.last_operation_id || 'None yet'}</dd>
              <dt>Offline cached artifacts</dt>
              <dd className="coord">{status.offline_fallback_available ? 'Available' : 'Not cached yet'}</dd>
              <dt>Credit balance note</dt>
              <dd>{status.credit_balance_note}</dd>
              <dt>Documentation</dt>
              <dd>
                <a href={status.docs_url} target="_blank" rel="noreferrer">
                  {status.docs_url}
                </a>
              </dd>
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
        )}
      </div>
    </div>
  )
}
