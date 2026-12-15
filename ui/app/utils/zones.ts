/** What each platform's buttons and captions cover on a vertical video, as boxes in per cent of the picture
 * (DESIGN.md, Parts). A platform whose numbers are not known yet has none, and the View menu says it comes later. */
export type Zone = { top?: number, right?: number, bottom?: number, left?: number, width?: number, height?: number, label?: string }
export const SAFE_ZONES: { id: string, name: string, zones: Zone[] | null }[] = [
  { id: 'tiktok', name: 'TikTok', zones: [
    { top: 0, left: 0, right: 0, height: 6.8 },
    { top: 42, right: 0, bottom: 19, width: 12 },
    { bottom: 0, left: 0, right: 0, height: 19, label: 'TikTok covers this' },
  ] },
  { id: 'shorts', name: 'YouTube Shorts', zones: null },
]
