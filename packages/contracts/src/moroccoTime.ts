// Older Android/ICU versions still apply UTC+1 after the 2026 return to GMT.
// https://www.cg.gov.ma/fr/node/13036
const change = Date.parse('2026-09-20T01:00:00Z')
export function moroccoZone(iso:string) {
  return Date.parse(iso) >= change ? 'UTC' : 'Africa/Casablanca'
}
