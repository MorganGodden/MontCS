<script setup lang="ts">
const { state, openStep, preview, api, act, refresh, download } = useMontage()
const chosen = reactive<Record<string, string>>({})  // the file size picked in each row
const watching = ref<string | null>(null)
const player = useTemplateRef<HTMLVideoElement[]>('player')

const rows = computed(() => state.value.videos.flatMap((v: any) => ['vertical', 'landscape'].filter(kind => `${v.name}-${kind}.mp4` in v.files).map(kind => {
  const file = `${v.name}-${kind}.mp4`, megabytes = v.files[file] / 1e6, song = state.value.songs.find((s: any) => s.id === v.song)?.name
  const [, day, hour, minute, style] = v.name.match(/^(\S+) (\d+)\.(\d+)\S* (.+)$/) ?? []
  const sizes = [{ value: file, label: `Original (${Math.round(megabytes)} MB)`, size: null },
    ...state.value.sizes.filter((s: number) => s < megabytes).map((s: number) => ({ value: file.replace('.mp4', `-${s}MB.mp4`), label: `Up to ${s} MB`, size: s }))]
  // 50 MB unless the person picked another size; small files only have the original
  const pick = sizes.find(s => s.value === chosen[file]) ?? sizes.find(s => s.size === 50) ?? sizes[0]!
  // the button follows what the app reports, so it can't get stuck
  const job = state.value.jobs.findLast((j: any) => j.file === pick.value), working = job && ['waiting', 'running'].includes(job.state)
  return {
    v, file, sizes, pick, working,
    title: day ? `${shortDate(day + 'T12:00')}, ${hour}:${minute}` : v.name,
    about: [v.seconds && clock(v.seconds), kind, state.value.looks?.[style]?.name ?? v.look ?? style, song].filter(Boolean).join(', '),
    button: !working ? 'Download' : job.state === 'waiting' ? 'Waiting' : `Making it, ${Math.round((job.fraction ?? 0) * 100)}%`,
  }
})))

/** Only one finished video is loaded at a time, and none while the list is closed: each one holds a connection. */
function closePlayer() {
  for (const v of player.value ?? []) { v.pause(); v.removeAttribute('src'); v.load() }
  watching.value = null
}
function watchVideo(file: string) {
  const open = watching.value === file
  closePlayer()
  if (open) return
  preview.value?.pause(); watching.value = file
}
watch(openStep, step => { if (step !== 'finished') closePlayer() })

const setPublished = (name: string, published: boolean) => act(async () => {
  try { await api(`/videos/${encodeURIComponent(name)}/published`, { json: { published } }) } finally { await refresh() }
})
const remove = (v: any) => act(async () => {
  const both = ['vertical', 'landscape'].every(k => `${v.name}-${k}.mp4` in v.files)
  if (!confirm(`Delete this video for good?${both ? ' This removes both the vertical and the landscape version.' : ''}${v.published ? ' Its clips can then be used again.' : ''}`)) return
  closePlayer()
  await api('/videos/' + encodeURIComponent(v.name), { method: 'DELETE' }); await refresh()
})
</script>

<template>
  <ul class="max-h-120 overflow-y-auto">
    <li v-for="r in rows" :key="r.file" class="flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-default py-3 first:border-t-0">
      <span class="grid min-w-0 flex-[1_1_180px] gap-0.5">
        <strong class="font-mono text-sm font-medium tabular-nums text-highlighted">{{ r.title }}</strong>
        <span class="truncate text-sm text-muted" :title="r.about">{{ r.about }}</span>
      </span>
      <span v-if="!r.v.clips.length" class="w-26 ps-1 text-sm text-dimmed" title="Made before clips were tracked">—</span>
      <USwitch
        v-else :model-value="r.v.published" size="sm" label="Published" title="Published videos use up their clips"
        class="w-26 whitespace-nowrap" :ui="{ label: 'text-muted font-normal' }" @update:model-value="setPublished(r.v.name, $event === true)"
      />
      <USelect :model-value="r.pick.value" :items="r.sizes" @update:model-value="chosen[r.file] = $event" aria-label="File size" variant="soft" class="w-40" />
      <UButton v-if="r.working" disabled loading variant="ghost">{{ r.button }}</UButton>
      <UTooltip v-else text="Download">
        <UButton variant="ghost" icon="i-lucide-download" aria-label="Download" @click="download(r.pick.value, r.pick.size)" />
      </UTooltip>
      <UTooltip :text="watching === r.file ? 'Close' : 'Watch'">
        <UButton variant="ghost" :icon="watching === r.file ? 'i-lucide-x' : 'i-lucide-play'" :aria-label="watching === r.file ? 'Close' : 'Watch'" @click="watchVideo(r.file)" />
      </UTooltip>
      <UTooltip text="Delete">
        <UButton variant="ghost" icon="i-lucide-trash-2" aria-label="Delete" class="hover:text-error" @click="remove(r.v)" />
      </UTooltip>
      <video v-if="watching === r.file" ref="player" :src="fileUrl(r.file)" controls autoplay class="mx-auto my-1 max-h-105 max-w-full rounded-lg bg-black ring-1 ring-white/10" />
    </li>
  </ul>
</template>
