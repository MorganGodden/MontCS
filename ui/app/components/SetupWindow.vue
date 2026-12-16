<script setup lang="ts">
// The setup window (DESIGN.md, The setup window): the whole page of the medium window the shell opens once this PC is
// signed in, until the person finishes or skips it, and again from Settings. It sets the defaults for every video:
// a look (one of MontCS's, or their own), then on top of one of MontCS's the speed, the effects, the transitions made
// from clips and the gun cam on the drop. Every option plays its example beside it. Nothing is kept until Finish.
import { invoke } from '@tauri-apps/api/core'
import type { Look } from '~/utils/looks'

const { state, api } = useMontage()
const looks = useLooks()
useHead({ title: 'Set up MontCS' })

type Step = 'welcome' | 'look' | 'speed' | 'effects' | 'transitions' | 'guncam' | 'done'
const NAMES: Record<Step, string> = { welcome: 'Welcome', look: 'Look', speed: 'Speed', effects: 'Effects', transitions: 'Transitions', guncam: 'Gun cam', done: 'Finish' }
const NUM = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve']
const cap = (s: string) => s[0]!.toUpperCase() + s.slice(1)

const at = ref<Step>('welcome')
const pick = ref<string>('velocity')  // velocity, cinematic, or own
const own = ref<Look | null>(null)  // the look of their own being made
let ownId: string | null = null  // when it is one they made before
const speed = ref('auto')  // auto (the look's own), a timing, or none
const off = ref<string[]>([])  // effects and transitions switched off
let formats = ['vertical']
const showing = ref<string | null>(null)  // the option whose example plays
const focus = ref<string | null>(null)  // the look editor's setting whose example plays
const progress = ref<number | null>(null)
const failed = ref('')

onMounted(async () => {
  try {
    setEngine(await invoke('engine'))
    state.value = await api('/state')
  } catch (e: any) { failed.value = e.message ?? String(e) }
  // from the defaults as they are: a second time from Settings starts where the first left off
  const id = looks.defaultId.value
  if (looks.mine.value[id]) { pick.value = 'own'; own.value = JSON.parse(JSON.stringify(looks.mine.value[id])); ownId = id }
  else pick.value = looks.builtIn.value[id] ? id : 'velocity'
  const kept = JSON.parse(localStorage.getItem('look') || '{}')
  off.value = (kept.off ?? []).filter((x: string) => x !== 'speed')
  speed.value = kept.off?.includes('speed') ? 'none' : kept.timing ?? 'auto'
  formats = kept.formats ?? formats
})

const ready = computed(() => Boolean(state.value?.looks && state.value?.timings))
const isOwn = computed(() => pick.value === 'own')
const look = computed<Look | undefined>(() => isOwn.value ? own.value ?? undefined : looks.builtIn.value[pick.value])
// Their own look sets the speed, the effects and the gun cam itself: only the transitions made from clips are left.
const steps = computed<Step[]>(() => isOwn.value ? ['welcome', 'look', 'transitions', 'done'] : ['welcome', 'look', 'speed', 'effects', 'transitions', 'guncam', 'done'])
const numbered = computed(() => steps.value.filter(s => s !== 'welcome' && s !== 'done'))
const index = computed(() => steps.value.indexOf(at.value))
const go = (step: Step) => { at.value = step; showing.value = null; focus.value = null; progress.value = null }
const next = computed(() => steps.value[index.value + 1])
const back = computed(() => steps.value[index.value - 1])
watch(steps, s => { if (!s.includes(at.value)) go('look') })

// --- Look
function pickLook(id: string) {
  pick.value = id
  if (id === 'own' && !own.value) own.value = { ...JSON.parse(JSON.stringify(looks.builtIn.value.velocity)), name: 'My look' }
  focus.value = null
}
function startFrom(id: string) { own.value = { ...JSON.parse(JSON.stringify(looks.builtIn.value[id])), name: own.value?.name || 'My look' }; focus.value = null }
const LOOKS: [string, string, string][] = [
  ['velocity', 'Velocity', 'Fast and punchy: bursts, zoom, shake, flashes.'],
  ['cinematic', 'Cinematic', 'Calm: soft speed, plain cuts, softer colour.'],
  ['own', 'Your own', 'Start from one of these and change anything.'],
]
// a look of their own may not take one of MontCS's names
const nameTaken = computed(() => Boolean(isOwn.value && own.value && looks.taken(own.value.name)))
const nameMissing = computed(() => Boolean(isOwn.value && own.value && !own.value.name.trim()))

// --- Speed
const speedName = (id: string) => SPEEDS.find(s => s[0] === id)?.[1] ?? id
const timing = computed(() => speed.value === 'auto' ? look.value?.speed ?? 'snap' : speed.value)
const SPEED_CHOICES = computed<[string, string, string][]>(() => [
  ['auto', 'Automatic', `The look's own: ${speedName(look.value?.speed ?? 'snap')} in ${look.value?.name ?? ''}.`],
  ['snap', 'Snap', 'Real time in fights, a burst between kills.'],
  ['glide', 'Glide', 'Long, soft changes. Never very fast.'],
  ['impact', 'Impact', 'A sudden hold in slow motion on every kill.'],
  ['rush', 'Rush', 'Faster overall, with the hardest bursts.'],
  ['none', 'No speed changes', 'Real time. Only the first kill is on a beat.'],
])
const speedLabel = computed(() => speed.value === 'auto' ? `Automatic: ${speedName(timing.value)}` : speedName(speed.value))

// --- Effects: what the look has to switch off, but the speed, transitions and gun cam, which have steps of their own
const EFFECT_GROUPS: [string, string[]][] = [['On the kill', ['zoom', 'shake', 'flash', 'shots']], ['The picture', ['shutter', 'color', 'sharpen', 'vignette']], ['Vertical videos', ['killfeed']]]
const has = computed(() => look.value ? effectsOf(look.value) : [])
const groups = computed(() => EFFECT_GROUPS.map(([legend, ids]) => [legend, ids.filter(e => has.value.includes(e) && state.value?.effects[e])] as const).filter(g => g[1].length))
const lacks = computed(() => ['shake', 'flash', 'zoom'].filter(e => !has.value.includes(e)).map(e => state.value?.effects[e]?.toLowerCase() ?? e))
const isOn = (id: string) => !off.value.includes(id)
const flip = (id: string) => { off.value = isOn(id) ? [...off.value, id] : off.value.filter(x => x !== id); showing.value = id }
const effect = computed(() => showing.value && groups.value.some(g => g[1].includes(showing.value!)) ? showing.value : groups.value[0]?.[1][0] ?? 'zoom')

// --- Transitions
const moves = computed<[string, string][]>(() => Object.entries(state.value?.moves ?? {}))
const transitionsOn = computed(() => isOn('transitions'))

// --- Gun cam
const dropCam = computed(() => look.value?.guncam === 'pov' ? 'switch' : look.value?.guncam ?? 'switch')
const CAM_SAYS: Record<string, string> = {
  switch: 'The clip on the song’s biggest moment switches to a camera behind your gun, from just before its last kill.',
  replay: 'The clip on the song’s biggest moment plays its last kill again from a camera behind your gun, after a white flash.',
  whole: 'The clip on the song’s biggest moment is filmed from a camera behind your gun.',
}

// --- The example beside each step, and its one-line caption
const figure = computed(() => {
  const l = look.value
  switch (at.value) {
    case 'welcome': return { name: 'look-velocity', caption: 'A sample match, as MontCS cuts it.' }
    case 'look': {
      if (!isOwn.value || !l) return { name: `look-${pick.value}`, caption: `${l?.name ?? ''}, on the sample match.` }
      const c = CONTROLS.find(x => x.id === focus.value)
      const called = nameTaken.value || nameMissing.value ? 'your look' : l.name  // not under a name it cannot have
      return c ? { name: exampleFor(c.id, l), caption: `${c.label}: ${says(c, l).toLowerCase()}, in ${called}.`, look: DRAWN.includes(c.id) ? l : undefined, sound: c.id === 'shots' }
        : { name: 'effect-color-off', caption: `${cap(called)}, on the sample match.`, look: l }
    }
    case 'speed': return { name: `speed-${timing.value}`, caption: `${speedLabel.value}, on three kills with the AK-47.` }
    case 'effects': {
      const e = effect.value, name = state.value?.effects[e] ?? e
      return { name: `effect-${e}-${isOn(e) ? 'on' : 'off'}`, caption: `${isOn(e) ? 'With' : 'Without'} ${name[0]!.toLowerCase()}${name.slice(1)}.`, sound: e === 'shots' }
    }
    case 'transitions': {
      const m = showing.value && showing.value !== 'transitions' ? showing.value : null
      if (!transitionsOn.value) return { name: 'transitions-off', caption: 'A hard cut, from Mirage into Inferno.' }
      if (!m) return { name: 'transitions-on', caption: 'Transitions made from your clips, and ordinary ones between.' }
      return isOn(m) ? { name: `move-${m}`, caption: `${state.value?.moves[m]}, from Mirage into Inferno.` }
        : { name: 'transitions-on', caption: 'An ordinary transition, from Mirage into Inferno.' }
    }
    case 'guncam': return isOn('guncam') ? { name: `guncam-${dropCam.value}`, caption: 'The drop, with the gun cam.' } : { name: 'guncam-pov', caption: 'The drop, in first person.' }
    default: return isOwn.value && l ? { name: 'effect-color-off', caption: 'The sample match, cut your way.', look: l }
      : { name: `look-${pick.value}`, caption: 'The sample match, cut your way.' }
  }
})

// --- Finish: the choices as one sentence, each word a way back to its step
const effectsOn = computed(() => groups.value.flatMap(g => g[1]))
const sentence = computed(() => {
  const l = look.value, all = effectsOn.value, kept = all.filter(isOn), ms = moves.value.map(m => m[0]), keptMoves = ms.filter(isOn)
  const count = (n: number, of: number, what: string) => n === of ? `all ${NUM[of]} ${what}` : n ? `${NUM[n]} of ${NUM[of]} ${what}` : `no ${what}`
  const way = !transitionsOn.value ? 'only hard cuts' : count(keptMoves.length, ms.length, 'transitions')
  return [
    { text: 'They use ' }, { word: l?.name ?? '', step: 'look' as Step, what: 'the look' },
    ...isOwn.value ? [] : [
      { text: timing.value === 'none' ? ' in ' : ' at ' }, { word: timing.value === 'none' ? 'real time' : speedName(timing.value), step: 'speed' as Step, what: 'the speed' },
      { text: timing.value === 'none' ? ', with ' : ' speed, with ' }, { word: count(kept.length, all.length, 'effects'), step: 'effects' as Step, what: 'the effects' }, { text: ', ' }],
    ...isOwn.value ? [{ text: ', with ' }] : [],
    { word: way, step: 'transitions' as Step, what: 'the transitions' }, ...transitionsOn.value ? [{ text: ' made from your clips' }] : [],
    ...isOwn.value ? [] : [{ text: ', and the gun cam ' }, { word: isOn('guncam') ? 'on the drop' : 'off', step: 'guncam' as Step, what: 'the gun cam' }],
    { text: '.' },
  ]
})

/** Keeps the choices as the defaults (unless skipped) and hands over to the main window. */
async function finish(keep: boolean) {
  if (keep && (nameTaken.value || nameMissing.value)) return go('look')  // a name of its own first
  if (keep && look.value) {
    let id = pick.value
    if (isOwn.value) {
      if (ownId && looks.mine.value[ownId]) looks.save(ownId, own.value!)
      else id = ownId = looks.add(own.value!)
      id = ownId!
    }
    looks.setDefault(id)
    const switched = isOwn.value ? off.value.filter(x => x === 'transitions' || moves.value.some(m => m[0] === x)) : off.value
    localStorage.setItem('look', JSON.stringify({
      timing: isOwn.value || speed.value === 'auto' || speed.value === 'none' ? null : speed.value,
      off: [...switched, ...!isOwn.value && speed.value === 'none' ? ['speed'] : []], formats,
    }))
  }
  await invoke('setup_done').catch(() => {})
}

const kicker = 'font-mono text-[11px] tracking-[.14em] text-muted uppercase'
const radioRow = 'grid cursor-pointer grid-cols-[15px_minmax(0,1fr)] gap-x-2.5 rounded-md px-2 py-1 -mx-2 transition-colors hover:bg-accented'
const checkRow = 'flex h-8.5 cursor-pointer items-center gap-2.5 rounded-md px-2 -mx-1 transition-colors hover:bg-accented'
const box = 'size-[15px] shrink-0 accent-(--color-gold-400)'
</script>

<template>
  <div class="flex h-dvh flex-col">
    <header class="flex h-14 shrink-0 items-center gap-4.5 border-b border-default ps-3.5 pe-7">
      <h1 class="-mt-1.5 -mb-3.5 leading-none"><TheSignature :width="120" /></h1>
      <span :class="kicker">Your defaults</span>
      <nav aria-label="Steps" class="ms-auto flex items-center gap-5">
        <button
          v-for="(s, i) in numbered" :key="s" type="button" :aria-current="at === s ? 'step' : undefined"
          class="flex h-14 items-center gap-1.75 border-b-2 text-[13px] transition-colors hover:text-highlighted"
          :class="at === s ? 'border-primary text-primary' : 'border-transparent text-muted'" @click="go(s)"
        ><span class="font-mono text-[11px]">0{{ i + 1 }}</span>{{ NAMES[s] }}</button>
      </nav>
    </header>

    <main class="grid min-h-0 flex-1 grid-cols-[392px_minmax(0,1fr)]" :class="at === 'speed' ? 'grid-rows-[minmax(0,1fr)_auto]' : 'grid-rows-[minmax(0,1fr)]'">
      <section
        :aria-labelledby="`step-${at}`" class="min-h-0 min-w-0 border-e border-default px-8 pt-5.5 pb-4"
        :class="at === 'look' && isOwn && 'overflow-y-auto [scrollbar-color:var(--ui-border-accented)_transparent] [scrollbar-width:thin]'"
        :tabindex="at === 'look' && isOwn ? 0 : undefined"
      >
        <p v-if="failed" role="alert" class="mb-3 text-sm text-error">{{ failed }}</p>

        <template v-if="at === 'welcome'">
          <h2 id="step-welcome" class="font-serif text-[40px] leading-[1.05] text-highlighted">Set how your videos look.</h2>
          <p class="mt-3 mb-4.5 text-[15px] leading-relaxed text-muted">{{ NUM[numbered.length]![0]!.toUpperCase() + NUM[numbered.length]!.slice(1) }} choices, each with an example that plays as you pick. They become the defaults for every video. Change any of them later under Looks and More settings.</p>
          <ol class="border-b border-default">
            <li v-for="(s, i) in numbered" :key="s" class="grid grid-cols-[44px_minmax(0,1fr)] items-baseline gap-3 border-t border-default py-1.75">
              <span aria-hidden="true" class="font-serif text-[26px] leading-none text-(--color-outline)">0{{ i + 1 }}</span>
              <span><strong class="font-serif text-[21px] font-normal text-highlighted">{{ NAMES[s] }}</strong> <span class="text-[13px] text-muted">{{ { look: 'MontCS’s, or your own.', speed: 'How time runs between kills.', effects: 'Zoom, shake, flashes, colour.', transitions: 'The ones made from your clips.', guncam: 'A second camera on the drop.' }[s as string] }}</span></span>
            </li>
          </ol>
        </template>

        <template v-else-if="at === 'look' && !isOwn">
          <h2 id="step-look" class="font-serif text-[30px] leading-[1.1] text-highlighted">Pick a look.</h2>
          <p class="mt-1.5 mb-3.5 text-muted">A look sets the speed, the effects, the cuts, the gun cam, the colour and the sound.</p>
          <fieldset class="m-0 min-w-0 border-0 p-0">
            <legend class="sr-only">Look</legend>
            <label v-for="[id, label, desc] in LOOKS" :key="id" :class="radioRow" @mouseenter="showing = id">
              <input type="radio" name="look" :checked="pick === id" :class="[box, 'mt-0.75']" @change="pickLook(id)">
              <span :class="pick === id ? 'font-medium text-highlighted' : ''">{{ label }} <MontcsTag v-if="id !== 'own'" class="ms-1" /></span>
              <span class="col-start-2 text-[13px] leading-snug text-muted">{{ desc }}</span>
            </label>
          </fieldset>
          <p class="mt-4 text-[13px] text-dimmed">Make more of your own later, under Looks at the top of the editor.</p>
        </template>

        <template v-else-if="at === 'look' && own">
          <h2 id="step-look" class="font-serif text-[30px] leading-[1.1] text-highlighted">Make your own look.</h2>
          <UButton class="h-6.5 text-[13px] text-muted hover:text-highlighted" @click="pickLook('velocity')">← Pick one of MontCS's instead</UButton>
          <div class="mt-2 mb-2 grid gap-0.5">
            <label for="setup-look-name" class="text-[13px] text-muted">Name</label>
            <input
              id="setup-look-name" v-model.trim="own.name" maxlength="40" autocomplete="off" spellcheck="false"
              :aria-invalid="nameTaken || nameMissing" aria-describedby="setup-look-name-says"
              class="h-9.5 border-0 border-b border-primary bg-transparent px-0.5 font-serif text-2xl text-highlighted outline-none"
            >
            <p id="setup-look-name-says" role="alert" class="text-[13px] text-error empty:hidden">{{ nameTaken ? RESERVED_SAYS : nameMissing ? 'Give your look a name.' : '' }}</p>
          </div>
          <p class="mb-1.5 text-[13px] text-muted">
            Start from <UButton class="h-6 p-0 text-[13px] text-muted underline underline-offset-4 hover:text-highlighted" @click="startFrom('velocity')">Velocity</UButton>
            or <UButton class="h-6 p-0 text-[13px] text-muted underline underline-offset-4 hover:text-highlighted" @click="startFrom('cinematic')">Cinematic</UButton>.
          </p>
          <LookEditor :look="own" :focus="focus" @change="own = $event" @focus="focus = $event" />
        </template>

        <template v-else-if="at === 'speed'">
          <h2 id="step-speed" class="font-serif text-[30px] leading-[1.1] text-highlighted">How time runs.</h2>
          <p class="mt-1.5 mb-2.5 text-muted">Every kill lands on a beat of the song.</p>
          <fieldset class="m-0 min-w-0 border-0 p-0">
            <legend class="sr-only">Speed</legend>
            <label v-for="[id, label, desc] in SPEED_CHOICES" :key="id" :class="radioRow">
              <input type="radio" name="speed" :checked="speed === id" :class="[box, 'mt-0.75']" @change="speed = id">
              <span :class="speed === id ? 'font-medium text-highlighted' : ''">{{ label }}</span>
              <span class="col-start-2 text-[13px] leading-snug text-muted">{{ desc }}</span>
            </label>
          </fieldset>
        </template>

        <template v-else-if="at === 'effects'">
          <h2 id="step-effects" class="font-serif text-[30px] leading-[1.1] text-highlighted">Pick your effects.</h2>
          <p class="mt-1.5 mb-3.5 text-muted">Point at one to see it. Untick what you don't want in your videos.</p>
          <fieldset v-for="[legend, ids] in groups" :key="legend" class="m-0 mb-3.5 min-w-0 border-0 border-t border-default p-0 pt-3">
            <legend :class="[kicker, 'float-left w-full pb-1.5']">{{ legend }}</legend>
            <div class="clear-left grid grid-cols-2 gap-x-2">
              <label v-for="id in ids" :key="id" :class="[checkRow, effect === id && 'bg-accented text-highlighted']" @mouseenter="showing = id">
                <input type="checkbox" :checked="isOn(id)" :class="box" @change="flip(id)" @focus="showing = id">{{ state?.effects[id] }}
              </label>
            </div>
          </fieldset>
          <p v-if="lacks.length" class="text-[13px] text-dimmed">{{ look?.name }} has no {{ lacks.join(' or ') }} to switch.</p>
        </template>

        <template v-else-if="at === 'transitions'">
          <h2 id="step-transitions" class="font-serif text-[30px] leading-[1.1] text-highlighted">Pick your transitions.</h2>
          <p class="mt-1.5 mb-3.5 text-muted">Made from what your clips show: a scope, a flick, the map. Used where two clips allow it.</p>
          <label :class="[radioRow, 'mb-3.5', showing === 'transitions' && 'bg-accented']" @mouseenter="showing = 'transitions'">
            <input type="checkbox" :checked="transitionsOn" :class="[box, 'mt-0.75']" @change="flip('transitions')" @focus="showing = 'transitions'">
            <span class="font-medium text-highlighted">Transitions between clips</span>
            <span class="col-start-2 text-[13px] leading-snug text-muted">Off: every clip starts with a hard cut.</span>
          </label>
          <fieldset :disabled="!transitionsOn" class="m-0 min-w-0 border-0 border-t border-default p-0 pt-3" :class="!transitionsOn && 'opacity-45'">
            <legend :class="[kicker, 'float-left w-full pb-1.5']">Made from your clips</legend>
            <div class="clear-left grid grid-cols-2 gap-x-2">
              <label v-for="[id, label] in moves" :key="id" :class="[checkRow, showing === id && 'bg-accented text-highlighted']" @mouseenter="transitionsOn && (showing = id)">
                <input type="checkbox" :checked="isOn(id)" :class="box" @change="flip(id)" @focus="showing = id">{{ label }}
              </label>
            </div>
          </fieldset>
          <p class="mt-3 text-[13px] text-dimmed">A video uses each at most {{ look?.uses === 1 ? 'once' : 'twice' }}, with ordinary transitions between.</p>
        </template>

        <template v-else-if="at === 'guncam'">
          <h2 id="step-guncam" class="font-serif text-[30px] leading-[1.1] text-highlighted">Film the drop with the gun cam?</h2>
          <p class="mt-1.5 mb-3.5 text-muted">The drop is the clip on the song's biggest moment.</p>
          <fieldset class="m-0 min-w-0 border-0 p-0">
            <legend class="sr-only">Gun cam on the drop</legend>
            <label :class="radioRow">
              <input type="radio" name="guncam" :checked="isOn('guncam')" :class="[box, 'mt-0.75']" @change="off = off.filter(x => x !== 'guncam')">
              <span :class="isOn('guncam') ? 'font-medium text-highlighted' : ''">On the drop</span>
              <span class="col-start-2 text-[13px] leading-snug text-muted">{{ CAM_SAYS[dropCam] }}</span>
            </label>
            <label :class="radioRow">
              <input type="radio" name="guncam" :checked="!isOn('guncam')" :class="[box, 'mt-0.75']" @change="off = [...off, 'guncam']">
              <span :class="!isOn('guncam') ? 'font-medium text-highlighted' : ''">First person only</span>
              <span class="col-start-2 text-[13px] leading-snug text-muted">Every clip stays in your own view. Nothing more to record.</span>
            </label>
          </fieldset>
          <div class="mt-4 grid gap-2 border-t border-default pt-3.5 text-[13px] leading-snug text-muted">
            <p>The gun cam is filmed with your next recording, in a CS2 run of its own: about 25 seconds, then about 7 seconds for each second of the clip.</p>
            <p>Whatever you pick, you can film any clip with the gun cam from the timeline.</p>
          </div>
        </template>

        <template v-else>
          <h2 id="step-done" class="font-serif text-[34px] leading-[1.1] text-highlighted">Your videos, from now on.</h2>
          <p class="mt-4 font-serif text-[25px] leading-[1.3]">
            <template v-for="(p, i) in sentence" :key="i">
              <button
                v-if="p.word" type="button" class="cursor-pointer underline decoration-(--color-underline) decoration-1 underline-offset-[.15em] transition-colors hover:decoration-primary"
                :aria-label="`${p.word}: ${p.what}. Change it`" @click="go(p.step!)"
              >{{ p.word }}</button><template v-else>{{ p.text }}</template>
            </template>
          </p>
          <p class="mt-4.5 text-[15px] leading-relaxed text-muted">Click a word to change it. After this, they are under Looks and More settings in the editor.</p>
          <p class="mt-3.5 text-[15px] leading-relaxed text-muted">Next, add a song, and MontCS does the rest.</p>
        </template>
      </section>

      <figure class="m-0 flex min-w-0 flex-col justify-center px-7 py-5">
        <ExampleVideo
          v-if="ready" :name="figure.name" :label="`Example: ${figure.caption}`" :look="(figure as any).look" :sound="(figure as any).sound"
          @progress="progress = $event"
        />
        <figcaption class="mt-3 flex min-w-0 items-baseline gap-3">
          <span :class="[kicker, 'shrink-0']">Fig. {{ index + 1 }}</span>
          <span class="font-serif text-lg italic text-default">{{ figure.caption }}</span>
        </figcaption>
      </figure>

      <div v-if="at === 'speed' && ready" class="col-span-2">
        <SpeedChart :timings="state.timings" :speed="timing" :name="speedLabel" :progress="progress" />
      </div>
    </main>

    <footer class="flex h-15 shrink-0 items-center gap-6.5 border-t border-default ps-8 pe-7">
      <template v-if="at === 'welcome'">
        <UButton class="text-dimmed hover:text-highlighted" @click="finish(false)">Skip, and change nothing</UButton>
        <GoldButton class="ms-auto" @click="go('look')">Start</GoldButton>
      </template>
      <template v-else>
        <UButton class="text-muted hover:text-highlighted" @click="go(back!)">← Back</UButton>
        <UButton v-if="at !== 'done'" class="text-dimmed hover:text-highlighted" @click="go('done')">Skip to the end</UButton>
        <GoldButton
          v-if="next" class="ms-auto" :disabled="at === 'look' && (nameTaken || nameMissing)"
          :title="at === 'look' && (nameTaken || nameMissing) ? 'Ready once your look has a name of its own' : undefined" @click="go(next)"
        >Next: {{ NAMES[next] }}</GoldButton>
        <GoldButton
          v-else class="ms-auto" :disabled="nameTaken || nameMissing" :title="nameTaken || nameMissing ? 'Ready once your look has a name of its own' : undefined"
          @click="finish(true)"
        >Open MontCS</GoldButton>
      </template>
    </footer>
  </div>
</template>
