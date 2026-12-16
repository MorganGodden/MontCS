// Looks (DESIGN.md, Looks): MontCS's two, from the engine (edit.py LOOKS), and the person's own, kept by useLooks.
// A look is what the look editor sets, in the units the server plans with (look_preset there): zoom is a share of the
// picture, shake pixels, flash, tone, blur (the shutter), sharpen, corners and shots 0 to 1, contrast, saturation and
// gamma a factor. The editor shows them as people read them: percentages, pixels, names.
export type Look = {
  name: string, speed: string, zoom: number, shake: number, flash: number, cuts: string[], drop: string, uses: number,
  guncam: string, contrast: number, saturation: number, gamma: number, tone: number, blur: number, sharpen: number,
  corners: number, shots: number,
}
export type LookKey = Exclude<keyof Look, 'name'>

export const BUILT_IN = ['velocity', 'cinematic'] as const
/** MontCS's own looks' names are theirs alone: no look of one's own may take one, in any case or spacing. */
export const RESERVED_SAYS = 'Velocity and Cinematic are MontCS\'s own looks. Give yours another name.'
const plainName = (name: string) => name.trim().replace(/\s+/g, ' ').toLowerCase()
export function isReserved(name: string, builtIn: Record<string, Look> = {}) {
  const theirs = Object.values(builtIn).map(l => plainName(l.name))
  return (theirs.length ? theirs : ['velocity', 'cinematic']).includes(plainName(name))
}
export const SPEEDS: [string, string][] = [['snap', 'Snap'], ['glide', 'Glide'], ['impact', 'Impact'], ['rush', 'Rush'], ['none', 'No speed changes']]
export const CUTS: [string, string][] = [['cut', 'Hard cut'], ['dissolve', 'Dissolve'], ['white', 'White flash'], ['slide', 'Slide'], ['rise', 'Slide up'], ['zoom', 'Zoom'], ['blur', 'Blur']]
export const CAMERAS: [string, string][] = [['pov', 'Off: first person'], ['switch', 'From the last kill'], ['replay', 'Replay after'], ['whole', 'The whole clip']]

/** One setting of a look in the editor. A range is shown as `scale` times the value, in steps of `step`. */
export type Control = {
  id: LookKey, label: string, kind: 'range' | 'select' | 'chips' | 'pair',
  min?: number, max?: number, step?: number, scale?: number, around?: number, unit?: string, options?: [any, string][],
}
const pct = (id: LookKey, label: string, max = 100): Control => ({ id, label, kind: 'range', min: 0, max, step: 1, scale: 100, unit: '%' })
/** The editor's groups: every setting of a look, in the order of the table of the two looks. */
export const GROUPS: [string, Control[]][] = [
  ['Time', [{ id: 'speed', label: 'Speed', kind: 'select', options: SPEEDS }]],
  ['On the kill', [
    { id: 'zoom', label: 'Zoom', kind: 'range', min: 0, max: 15, step: 0.5, scale: 100, unit: '%' },
    { id: 'shake', label: 'Shake', kind: 'range', min: 0, max: 20, step: 1, scale: 1, unit: ' px' },
    pct('flash', 'White flash', 50)]],
  ['Cuts', [
    { id: 'cuts', label: 'Between clips', kind: 'chips', options: CUTS },
    { id: 'drop', label: 'Into the drop', kind: 'select', options: CUTS },
    { id: 'uses', label: 'Made from clips', kind: 'pair', options: [[1, 'Once a video'], [2, 'Twice']] }]],
  ['Gun cam', [{ id: 'guncam', label: 'On the drop', kind: 'select', options: CAMERAS }]],
  ['Picture', [
    { id: 'contrast', label: 'Contrast', kind: 'range', min: 80, max: 130, step: 1, scale: 100, around: 100, unit: '%' },
    { id: 'saturation', label: 'Saturation', kind: 'range', min: 50, max: 150, step: 1, scale: 100, around: 100, unit: '%' },
    pct('tone', 'Cool and warm'), pct('blur', 'Motion blur'), pct('sharpen', 'Sharpening'), pct('corners', 'Dark corners')]],
  ['Sound', [pct('shots', 'Gunshots')]],
]
export const CONTROLS = GROUPS.flatMap(g => g[1])

/** A setting as it reads: "9%", "Off", "+8%", "Snap", "slide, zoom". */
export function says(c: Control, look: Look): string {
  const v = look[c.id]
  if (c.kind === 'range') {
    const shown = Math.round((v as number) * c.scale! * 10) / 10
    if (c.around != null) return shown === c.around ? '0%' : `${shown > c.around ? '+' : '−'}${Math.round(Math.abs(shown - c.around))}%`
    return shown === 0 ? 'Off' : `${shown}${c.unit}`
  }
  if (c.kind === 'chips') return (v as string[]).map(x => c.options!.find(o => o[0] === x)![1]).join(', ')
  return c.options!.find(o => o[0] === v)?.[1] ?? String(v)
}

/** The effects a look has to switch off (edit.py EFFECTS): what More settings and the setup's Effects step list. */
export function effectsOf(l: Look): string[] {
  const has: Record<string, boolean> = {
    speed: l.speed !== 'none', shutter: l.blur > 0, zoom: l.zoom > 0, shake: l.shake > 0, flash: l.flash > 0, transitions: true,
    color: l.contrast !== 1 || l.saturation !== 1 || l.gamma !== 1 || l.tone > 0, sharpen: l.sharpen > 0, vignette: l.corners > 0,
    shots: l.shots > 0, killfeed: true, guncam: l.guncam !== 'pov',
  }
  return Object.keys(has).filter(k => has[k])
}

/** A look in one line, for lists. */
export function summary(l: Look): string {
  const speed = l.speed === 'none' ? 'Real time' : `${SPEEDS.find(s => s[0] === l.speed)![1]} speed`
  const plain = l.cuts.every(c => c === 'cut' || c === 'dissolve')
  return [speed, l.zoom >= 0.07 ? 'strong zoom' : l.zoom > 0 ? 'slight zoom' : 'no zoom', l.shake && 'shake', l.flash && 'white flashes',
    plain ? (l.cuts.length === 1 && l.cuts[0] === 'cut' ? 'hard cuts' : 'plain cuts') : 'lively cuts',
    { pov: 'no gun cam', switch: 'gun cam from the kill', replay: 'a gun cam replay', whole: 'gun cam on the drop' }[l.guncam]].filter(Boolean).join(' · ')
}

/** A look's colour and corners drawn over an example that has neither (ExampleVideo): close, not exact. */
export function lookFilter(l: Look) {
  return {
    filter: `contrast(${l.contrast}) saturate(${l.saturation}) brightness(${l.gamma})`,
    tone: Math.min(l.tone, 1) * 0.5, corners: Math.min(l.corners, 1) * 0.85,
  }
}
