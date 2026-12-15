<script setup lang="ts">
// Finding and adding songs: in the column before the first video (gold, the step's own button), and in the library.
const props = defineProps<{ first?: boolean }>()  // first: the column's form before the first video
const { state, choice, plan, api, act, refresh, take } = useMontage()
const text = ref(''), searching = ref(false), results = ref<any[] | null>(null)

function search() {
  const t = text.value.trim()
  if (!t) return
  act(async () => {
    if (/^https?:\/\//.test(t)) { await api('/music/download', { json: { url: t } }); text.value = ''; return refresh() }
    searching.value = true
    try { results.value = await api('/music/search', { json: { text: t } }) } finally { searching.value = false }
  })
}
const add = (url: string) => act(async () => { await api('/music/download', { json: { url } }); results.value = null; await refresh() })
const remove = (song: any) => act(async () => {
  if (!confirm(`Remove ${songTitle(song.name)} from your songs? Finished videos made with it are kept.`)) return
  await api('/music/' + song.id, { method: 'DELETE' })
  if (choice.song === song.id) { choice.song = null; choice.drop = null; plan() }
  await refresh()
})
const placeholder = computed(() => state.value?.links ? 'Search, or paste a YouTube link' : 'Add an audio file')
</script>

<template>
  <form role="search" aria-label="Find a song" class="grid gap-2.5" @submit.prevent="search">
    <template v-if="state?.links">
      <label for="find-song" class="text-[13px] text-muted">Song name or link</label>
      <input
        id="find-song" v-model="text" type="search" :placeholder="placeholder" autocomplete="off"
        class="h-11 border-0 border-b border-primary bg-transparent px-0.5 font-serif text-2xl text-highlighted outline-none placeholder:text-dimmed max-[1100px]:text-xl"
      >
    </template>
    <div class="mt-2.5 flex items-center gap-5.5">
      <template v-if="state?.links">
        <GoldButton v-if="props.first" large type="submit" :aria-busy="searching">{{ searching ? 'Searching' : 'Find song' }}</GoldButton>
        <UButton v-else type="submit" variant="outline" class="h-10 px-4 text-highlighted ring-(--color-outline)" :loading="searching">Find song</UButton>
      </template>
      <FilePick label="Use a file" accept="audio/*,.opus,.webm" @pick="take" />
    </div>
  </form>
  <ul v-if="results" class="mt-3" aria-label="Songs found">
    <li v-for="r in results" :key="r.url" class="flex items-center justify-between gap-3 border-t border-default py-2">
      <span class="min-w-0 wrap-anywhere">{{ r.title }} <span class="font-mono text-xs text-dimmed">{{ [r.by, r.seconds && clock(r.seconds)].filter(Boolean).join(', ') }}</span></span>
      <UButton :aria-label="`Add ${r.title}`" class="text-highlighted" @click="add(r.url)">Add</UButton>
    </li>
    <li v-if="!results.length" class="border-t border-default py-2 text-muted">Nothing found. Try the artist and title.</li>
  </ul>
  <ul v-if="!props.first && state?.songs.length" class="mt-5" aria-label="Your songs">
    <li v-for="s in state.songs" :key="s.id" class="flex items-center justify-between gap-3 border-t border-default py-2.5">
      <span class="min-w-0"><span class="font-serif text-lg text-highlighted">{{ songTitle(s.name) }}</span>
        <span class="ms-2 text-[13px] text-muted">{{ s.uses ? `used ${s.uses === 1 ? 'once' : `${s.uses} times`}` : 'not used yet' }}</span></span>
      <UButton :aria-label="`Remove ${songTitle(s.name)}`" class="text-muted hover:text-error" @click="remove(s)">Remove</UButton>
    </li>
  </ul>
</template>
