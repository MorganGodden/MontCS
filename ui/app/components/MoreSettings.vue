<script setup lang="ts">
// More settings (DESIGN.md, The sentence, layer 3): everything else about the video, on one page of the column.
const { state, draft, choice, plan, keepLook, lookId } = useMontage()
const emit = defineEmits<{ done: [] }>()
const TIMINGS = [
  { value: 'snap', label: 'Snap', desc: 'Fights in real time, a short burst through the dead time between kills.' },
  { value: 'glide', label: 'Glide', desc: 'Long, soft speed changes that never get very fast.' },
  { value: 'impact', label: 'Impact', desc: 'Real time, with a sudden hold in slow motion on every kill.' },
  { value: 'rush', label: 'Rush', desc: 'Faster overall, with the hardest bursts and brakes.' },
]
const FORMATS = [{ value: 'vertical', label: 'Vertical', desc: '1080×1920' }, { value: 'landscape', label: 'Landscape', desc: '1920×1080' }]
const changeLook = () => { keepLook(); plan() }

const timing = computed(() => draft.value?.preset.timing ?? choice.timing)
const setTiming = (v: string) => { choice.timing = v; changeLook() }
/** An effect or a move is on unless it is switched off. */
const on = (name: string) => !choice.off.includes(name)
function toggle(name: string) {
  choice.off = on(name) ? [...choice.off, name] : choice.off.filter((e: string) => e !== name)
  changeLook()
}
// the preview shows each format, side by side; a video needs at least one
function toggleFormat(f: string) {
  const v = choice.formats.includes(f) ? choice.formats.filter((x: string) => x !== f) : [...choice.formats, f]
  if (v.length) { choice.formats = FORMATS.map(x => x.value).filter(x => v.includes(x)); changeLook() }
}
// the effects this video's look has to switch off
const looks = useLooks()
const effects = computed(() => {
  const look = looks.get(lookId())
  return look ? effectsOf(look).filter(e => e in state.value.effects).map((e: string) => ({ value: e, label: state.value.effects[e] })) : []
})
const moves = computed(() => Object.entries(state.value.moves).map(([value, label]) => ({ value, label: label as string })))
const legend = 'pb-2 font-mono text-[11px] tracking-[.14em] text-muted uppercase'
const row = 'grid cursor-pointer grid-cols-[18px_minmax(0,1fr)] gap-x-2.5 py-1.5'
const box = 'mt-0.5 size-[15px] accent-(--color-gold-400)'
</script>

<template>
  <h2 class="font-serif text-[38px] leading-[1.08] text-highlighted">More settings</h2>
  <p class="mt-1.5 mb-5.5 text-muted">For this video and the next ones, until you change them.</p>
  <fieldset v-if="!choice.off.includes('speed')" class="m-0 mb-5.5 min-w-0 border-0 border-t border-default p-0 pt-3.5">
    <legend :class="legend" class="float-left w-full">Speed</legend>
    <label v-for="t in TIMINGS" :key="t.value" :class="row" class="clear-left">
      <input type="radio" name="speed" :class="box" :checked="timing === t.value" @change="setTiming(t.value)">
      <span class="text-highlighted">{{ t.label }}</span>
      <span class="col-start-2 text-[13px] leading-snug text-muted">{{ t.desc }}</span>
    </label>
  </fieldset>
  <fieldset class="m-0 mb-5.5 min-w-0 border-0 border-t border-default p-0 pt-3.5">
    <legend :class="legend" class="float-left w-full">Effects</legend>
    <div class="clear-left grid grid-cols-2 gap-x-3">
      <label v-for="e in effects" :key="e.value" :class="row">
        <input type="checkbox" :class="box" :checked="on(e.value)" @change="toggle(e.value)">
        <span class="text-highlighted">{{ e.label }}</span>
      </label>
    </div>
  </fieldset>
  <fieldset v-if="!choice.off.includes('transitions')" class="m-0 mb-5.5 min-w-0 border-0 border-t border-default p-0 pt-3.5">
    <legend :class="legend" class="float-left w-full">Transitions made from your clips</legend>
    <p class="clear-left mb-1.5 text-[13px] text-muted">Used where two clips allow it. The other cuts get an ordinary transition.</p>
    <div class="grid grid-cols-2 gap-x-3">
      <label v-for="m in moves" :key="m.value" :class="row">
        <input type="checkbox" :class="box" :checked="on(m.value)" @change="toggle(m.value)">
        <span class="text-highlighted">{{ m.label }}</span>
      </label>
    </div>
  </fieldset>
  <fieldset class="m-0 mb-5.5 min-w-0 border-0 border-t border-default p-0 pt-3.5">
    <legend :class="legend" class="float-left w-full">Formats</legend>
    <label v-for="f in FORMATS" :key="f.value" :class="row" class="clear-left">
      <input type="checkbox" :class="box" :checked="choice.formats.includes(f.value)" @change="toggleFormat(f.value)">
      <span class="text-highlighted">{{ f.label }} <span class="font-mono text-xs text-dimmed">{{ f.desc }}</span></span>
    </label>
  </fieldset>
  <p v-if="choice.off.includes('speed')" class="mb-5 text-[13px] text-muted">Without speed changes, only the first kill of each clip lands on the beat.</p>
  <UButton variant="outline" size="lg" class="h-11 px-5 text-highlighted ring-(--color-outline)" @click="emit('done')">Done</UButton>
</template>
