<script setup lang="ts">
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
</script>

<template>
  <p class="mb-4 max-w-[60ch] text-sm leading-relaxed text-muted">Only moments with 2 or more kills close together count, plus single wallbang and smoke kills. Once you tick a finished video as published, its clips are not used again.</p>
  <div class="flex flex-wrap items-center gap-2.5">
    <UButton :disabled="busy" icon="i-lucide-refresh-cw" @click="start(true)">Check for new matches</UButton>
    <FilePick label="Add demo files" accept=".dem" multiple @pick="take" />
  </div>
  <ul class="mt-4">
    <li v-for="m in matches" :key="m.id" class="flex items-center justify-between gap-3 border-t border-default py-2.5">
      <span class="flex min-w-0 items-baseline gap-3"><strong class="w-20 font-medium">{{ m.name }}</strong> <span class="w-14 shrink-0 font-mono text-xs text-dimmed">{{ shortDate(m.date) }}</span> <span class="font-mono text-xs text-muted tabular-nums">{{ m.text }}</span></span>
      <UButton variant="ghost" size="sm" icon="i-lucide-x" :aria-label="`Remove ${m.name} match`" class="hover:text-error" @click="remove(m)">Remove</UButton>
    </li>
  </ul>
</template>
