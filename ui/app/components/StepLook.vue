<script setup lang="ts">
const { state, draft, choice, plan, keepLook } = useMontage()
const STYLES = [
  { value: 'velocity', label: 'Velocity', description: 'Punchy colour, flashes, shake and hard transitions.' },
  { value: 'cinematic', label: 'Cinematic', description: 'Clean cuts, softer colour, no shake.' },
]
const TIMINGS = [
  { value: 'snap', label: 'Snap', description: 'Fights in real time, a short burst through the dead time between kills.' },
  { value: 'glide', label: 'Glide', description: 'Long, soft speed changes that never get very fast.' },
  { value: 'impact', label: 'Impact', description: 'Real time, with a sudden hold in slow motion on every kill.' },
  { value: 'rush', label: 'Rush', description: 'Faster overall, with the hardest bursts and brakes.' },
]
const FORMATS = [{ value: 'vertical', label: 'Vertical, 1080x1920' }, { value: 'landscape', label: 'Landscape, 1920x1080' }]
const changeLook = () => { keepLook(); plan() }

const style = computed({ get: () => draft.value?.style, set: (v: string) => { choice.style = v; changeLook() } })
const timing = computed({ get: () => draft.value?.preset.timing, set: (v: string) => { choice.timing = v; changeLook() } })
const formats = computed({
  get: () => choice.formats,
  // the preview shows each of them, one above the other; a video needs at least one
  set: (v: string[]) => { if (v.length) { choice.formats = FORMATS.map(f => f.value).filter(f => v.includes(f)); changeLook() } },
})

/** A checkbox per effect, ticked unless it is switched off. */
function toggles(names: () => string[]) {
  return computed({
    get: () => names().filter(n => !choice.off.includes(n)),
    set: (on: string[]) => { choice.off = [...choice.off.filter((e: string) => !names().includes(e)), ...names().filter(n => !on.includes(n))]; changeLook() },
  })
}
const effectNames = () => state.value.styles[choice.style ?? draft.value?.style ?? 'velocity']
const moveNames = () => Object.keys(state.value.moves)
const effects = toggles(effectNames), moves = toggles(moveNames)
const label = (e: string) => ({ value: e, label: state.value.effects[e] ?? state.value.moves[e] })
const cards = { fieldset: 'grid grid-cols-[repeat(auto-fit,minmax(min(220px,100%),1fr))] gap-2.5', item: 'transition-colors hover:bg-elevated', label: 'font-semibold', description: 'text-sm' }
</script>

<template>
  <URadioGroup v-model="style" :items="STYLES" variant="card" aria-label="Style" :ui="cards" />
  <div v-if="!choice.off.includes('speed')">
    <h3 class="mt-6 mb-2.5 font-mono text-[11px] font-medium tracking-[.15em] text-muted uppercase">Speed</h3>
    <URadioGroup v-model="timing" :items="TIMINGS" variant="card" aria-label="Speed" :ui="{ ...cards, fieldset: 'grid grid-cols-[repeat(auto-fit,minmax(min(300px,100%),1fr))] gap-2.5' }" />
  </div>
  <h3 class="mt-6 mb-2.5 font-mono text-[11px] font-medium tracking-[.15em] text-muted uppercase">Effects</h3>
  <UCheckboxGroup v-model="effects" :items="effectNames().map(label)" orientation="horizontal" :ui="{ fieldset: 'flex-wrap gap-x-5 gap-y-2' }" />
  <div v-if="!choice.off.includes('transitions')">
    <h3 class="mt-6 mb-2.5 font-mono text-[11px] font-medium tracking-[.15em] text-muted uppercase">Transitions made from your clips</h3>
    <p class="mb-3 text-sm text-muted">Used where two clips allow it. The other cuts get an ordinary transition.</p>
    <UCheckboxGroup v-model="moves" :items="moveNames().map(label)" orientation="horizontal" :ui="{ fieldset: 'flex-wrap gap-x-5 gap-y-2' }" />
  </div>
  <p v-if="choice.off.includes('speed')" class="mt-3 text-sm text-muted">Without speed changes, only the first kill of each clip lands on the beat.</p>
  <UCollapsible class="mt-5">
    <UButton variant="link" class="px-0" trailing-icon="i-lucide-chevron-down">More options</UButton>
    <template #content>
      <h3 class="mt-6 mb-2.5 font-mono text-[11px] font-medium tracking-[.15em] text-muted uppercase">Format</h3>
      <UCheckboxGroup v-model="formats" :items="FORMATS" orientation="horizontal" :ui="{ fieldset: 'flex-wrap gap-x-5 gap-y-2' }" />
    </template>
  </UCollapsible>
</template>
