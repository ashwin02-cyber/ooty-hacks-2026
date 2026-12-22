export function formatDemoTimestamp(isoString) {
  if (!isoString || typeof isoString !== 'string') return 'Timestamp unavailable'
  const match = isoString.match(/T(\d{2}:\d{2})/)
  if (!match) return isoString
  return `${match[1]} IST`
}
