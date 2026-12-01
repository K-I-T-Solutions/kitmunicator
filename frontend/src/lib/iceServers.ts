/**
 * STUN/TURN-Server vom Backend. Die TURN-Zugangsdaten laufen ab, ein Tab
 * bleibt aber oft tagelang offen – deshalb vor jedem Anruf aufrufen.
 */
const FETCH_TIMEOUT_MS = 3000

let servers: RTCIceServer[] = []
let refreshAfter = 0

export async function loadIceServers(headers: Record<string, string>): Promise<RTCIceServer[]> {
  if (Date.now() < refreshAfter) return servers
  try {
    const res = await fetch('/api/telephony/ice-servers', {
      headers,
      signal: AbortSignal.timeout(FETCH_TIMEOUT_MS),
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const body = await res.json() as { ice_servers: RTCIceServer[]; ttl_seconds: number }
    servers = body.ice_servers
    // Zur Halbzeit erneuern: auch ein langes Gespräch startet mit genug Restlaufzeit
    refreshAfter = Date.now() + (body.ttl_seconds * 1000) / 2
  } catch (err) {
    // Anruf nicht blockieren – mit den bisherigen Servern weiter, nächstes Mal neu versuchen
    console.warn('[Phone] ICE-Server nicht abrufbar:', err)
  }
  return servers
}

/** Zum Testen von TURN: localStorage 'kitmunicator.forceRelay' = '1', dann neu laden */
export function iceTransportPolicy(): RTCIceTransportPolicy {
  try {
    return localStorage.getItem('kitmunicator.forceRelay') === '1' ? 'relay' : 'all'
  } catch {
    return 'all'
  }
}
