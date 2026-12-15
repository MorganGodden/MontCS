<script setup lang="ts">
// How long this video should be at least. The default is in Settings.
const { state, choice, openStep, length, lengthName, setLength } = useMontage()
const standard = computed(() => length.value ?? state.value.minimum)
// The default's own length is the default option, not listed again
const items = computed(() => [
  { value: 'default', label: `Your default: ${lengthName(standard.value).toLowerCase()}` },
  ...state.value.lengths.filter((s: number) => s !== standard.value).map((s: number) => ({ value: String(s), label: lengthName(s) })),
])
const picked = computed({
  get: () => choice.seconds == null || choice.seconds === standard.value ? 'default' : String(choice.seconds),
  set: (v: string) => setLength(v === 'default' ? null : Number(v)),
})
</script>

<template>
  <p class="mb-4 text-sm leading-relaxed text-muted">
    MontCS adds clips until the video is at least this long. A longer video needs more clips; it says so if yours are not enough.
    This changes this video only. Your default is in
    <button class="font-medium text-highlighted underline decoration-dashed decoration-white/35 underline-offset-[.22em] hover:decoration-primary hover:decoration-solid focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" @click="openStep = 'settings'">Settings</button>.
  </p>
  <URadioGroup
    v-model="picked" :items="items" variant="card" aria-label="Length"
    :ui="{ fieldset: 'grid grid-cols-[repeat(auto-fit,minmax(min(200px,100%),1fr))] gap-2.5', item: 'transition-colors hover:bg-elevated', label: 'font-semibold' }"
  />
</template>
