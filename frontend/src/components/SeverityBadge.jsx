const SEVERITY_STYLES = {
  CRITICAL: {
    color: '#c4372d',
    background: 'rgba(196, 55, 45, 0.12)',
    border: 'rgba(196, 55, 45, 0.45)',
  },
  HIGH: {
    color: '#b86e18',
    background: 'rgba(184, 110, 24, 0.12)',
    border: 'rgba(184, 110, 24, 0.45)',
  },
  MODERATE: {
    color: '#7b6f2b',
    background: 'rgba(123, 111, 43, 0.12)',
    border: 'rgba(123, 111, 43, 0.4)',
  },
  LOW: {
    color: '#27734f',
    background: 'rgba(39, 115, 79, 0.12)',
    border: 'rgba(39, 115, 79, 0.4)',
  },
}

export default function SeverityBadge({ severity }) {
  const normalized = typeof severity === 'string' ? severity.toUpperCase() : 'LOW'
  const style = SEVERITY_STYLES[normalized] || SEVERITY_STYLES.LOW

  return (
    <span
      className="fl-severity-badge"
      style={{
        color: style.color,
        backgroundColor: style.background,
        borderColor: style.border,
      }}
    >
      {normalized}
    </span>
  )
}
