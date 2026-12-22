export default function ProvenanceBanner({
  isDemonstration = true,
  backendConnected = false,
  incompleteNotice = null,
}) {
  return (
    <div className="fl-provenance-banner" role="status">
      <div className="fl-provenance-banner-main">
        <span className={`fl-provenance-tag ${isDemonstration ? 'demo' : 'live'}`}>
          {isDemonstration ? 'DEMONSTRATION DATA' : 'LIVE BACKEND'}
        </span>
        <span className="fl-provenance-text">
          {isDemonstration
            ? backendConnected
              ? 'Backend /health is online, but provisional dispatch/impact endpoints are not yet confirmed. Showing clearly labelled demonstration fixtures.'
              : 'Backend simulation API offline. Showing clearly labelled demonstration fixtures (non-live).'
            : 'Displaying live backend-confirmed telemetry and AI/ML assessments.'}
        </span>
      </div>
      {incompleteNotice && (
        <span className="fl-incomplete-note">{incompleteNotice}</span>
      )}
    </div>
  )
}
