<script setup lang="ts">
// The library (a slideover): your songs, and the matches your clips come from.
const { state, api, act, refresh, start, take } = useMontage()
const busy = computed(() => state.value.jobs.some((j: any) => j.state === 'running') || !state.value.songs.length)
const matches = computed(() => state.value.matches.map((m: any) => {
  const mine = state.value.clips.filter((c: any) => c.demo === m.id), left = mine.filter((c: any) => !c.used && !c.failed).length
  return { ...m, name: mapName(m.map), left, text: mine.length ? `${plural(left, 'clip')} left of ${mine.length}` : 'no clips' }
}))
const remove = (m: any) => act(async () => {
  if (!confirm(`Remove this ${m.name} match and its ${plural(m.left, 'clip')}?`)) return
  await api('/demos/' + m.id, { method: 'DELETE' }); await refresh()
})
const heading = 'mb-1.5 font-serif text-[26px] leading-tight text-highlighted'
</script>

<template>
  <section aria-labelledby="lib-songs">
    <h3 id="lib-songs" :class="heading">Songs</h3>
    <p class="mb-3 text-[13px] text-muted">MontCS picks one for each video, unless you pick one in the sentence.</p>
    <SongForm />
  </section>
  <section aria-labelledby="lib-matches" class="mt-9 border-t border-default pt-5">
    <h3 id="lib-matches" :class="heading">Matches</h3>
    <p class="mb-4 max-w-[60ch] text-[13px] leading-relaxed text-muted">Only moments with 2 or more kills close together count, plus single wallbang and smoke kills. Once you tick a finished video as published, its clips are not used again.</p>
    <div class="flex flex-wrap items-center gap-5">
      <UButton variant="outline" :disabled="busy" class="h-10 px-4 text-highlighted ring-(--color-outline)" @click="start(true)">Check for new matches</UButton>
      <FilePick label="Add demo files" accept=".dem" multiple @pick="take" />
    </div>
    <ul class="mt-4">
      <li v-for="m in matches" :key="m.id" class="flex items-center justify-between gap-3 border-t border-default py-2.5">
        <span class="flex min-w-0 items-baseline gap-3"><strong class="w-20 font-medium text-highlighted">{{ m.name }}</strong>
          <span class="w-14 shrink-0 font-mono text-xs text-dimmed">{{ shortDate(m.date) }}</span>
          <span class="font-mono text-xs text-muted tabular-nums">{{ m.text }}</span></span>
        <UButton :aria-label="`Remove ${m.name} match`" class="text-muted hover:text-error" @click="remove(m)">Remove</UButton>
      </li>
    </ul>
  </section>
</template>
