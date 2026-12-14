export const plural = (n: number, one: string, many = one + 's') => `${n} ${n === 1 ? one : many}`
export const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
export const minutes = (s: number) => s < 90 ? 'about a minute' : `about ${Math.round(s / 60)} minutes`
export const mapName = (map: string) => { const m = map.replace(/^[a-z]+_/, ''); return m[0]!.toUpperCase() + m.slice(1) }
export const kills = (c: any) => c.kills === 1 ? (c.tags.includes('wallbang') ? 'Wallbang' : 'Smoke') : `${c.kills} kills`
export const shortDate = (d: string | Date) => new Date(d).toLocaleDateString([], { day: 'numeric', month: 'short' })
let engine = { url: '', token: '' }
/** Where the engine the shell started answers, and the token it wants on every request. */
export const setEngine = (found: typeof engine) => { engine = found }
export const engineUrl = (path: string) => `${engine.url}${path}${path.includes('?') ? '&' : '?'}t=${engine.token}`
export const fileUrl = (name: string) => engineUrl(`/files/out/${encodeURIComponent(name)}`)
/** A song name without the "[Official Video]" and "(Official Audio)" bits uploads carry. */
export const songTitle = (name: string) => name.replace(/\s*[[(][^\])]*\b(official|video|audio|lyrics?|visuali[sz]er|hd|4k)\b[^\])]*[\])]/gi, '').trim() || name
