// The example loops the setup window and the look editor play (ExampleVideo), by name: data/examples/<name>.mp4.
// Each is a few seconds of one sample match, 16:9, rendered by MontCS itself with one thing changed, so it shows what
// an export does. The README lists them all (EXAMPLES below), for whoever makes them.
import { CUTS, type Look, type LookKey } from '~/utils/looks'

const EFFECTS = ['shutter', 'zoom', 'shake', 'flash', 'color', 'sharpen', 'vignette', 'shots', 'killfeed']
const MOVES = ['scope', 'portal', 'dive', 'radar', 'flick', 'gun', 'burn']
export const EXAMPLES = [
  'look-velocity', 'look-cinematic',
  ...['snap', 'glide', 'impact', 'rush', 'none'].map(t => `speed-${t}`),
  ...EFFECTS.flatMap(e => [`effect-${e}-on`, `effect-${e}-off`]),
  'transitions-on', 'transitions-off', ...MOVES.map(m => `move-${m}`),
  ...['switch', 'replay', 'whole', 'pov'].map(s => `guncam-${s}`),
  ...CUTS.map(([c]) => `cut-${c}`),
]

/** The settings of a look the look editor draws over its example (lookFilter), on one without them. */
export const DRAWN: LookKey[] = ['contrast', 'saturation', 'gamma', 'tone', 'corners']

/** The example for one setting of a look, in the look editor. */
export function exampleFor(id: string, look: Look): string {
  switch (id) {
    case 'speed': return `speed-${look.speed}`
    case 'zoom': case 'shake': case 'flash': case 'sharpen': case 'shots': return `effect-${id}-on`
    case 'blur': return 'effect-shutter-on'
    case 'cuts': return `cut-${look.cuts.at(-1)}`
    case 'drop': return `cut-${look.drop}`
    case 'uses': return 'transitions-on'
    case 'guncam': return `guncam-${look.guncam}`
    case 'corners': return 'effect-vignette-off'
    default: return 'effect-color-off'  // contrast, saturation, tone: drawn over it
  }
}
