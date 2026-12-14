<script setup lang="ts">
const { state, choice, plan, api, act, refresh, take } = useMontage()
const text = ref(''), searching = ref(false), results = ref<any[] | null>(null)

const songs = computed(() => [{ value: '', label: 'Pick for me', uses: null },
  ...state.value.songs.map((s: any) => ({ value: s.id, label: songTitle(s.name), uses: s.uses }))])
const picked = computed({
  get: () => choice.song ?? '',
  set: (id: string) => { choice.song = id || null; choice.drop = null; plan() },
})

function search() {
  const t = text.value.trim()
  if (!t) return
  act(async () => {
    if (/^https?:\/\//.test(t)) { await api('/music/download', { json: { url: t } }); text.value = ''; return refresh() }
    searching.value = true
    try { results.value = await api('/music/search', { json: { text: t } }) } finally { searching.value = false }
  })
}
const remove = (song: { value: string, label: string }) => act(async () => {
  if (!confirm(`Remove ${song.label} from your songs? Finished videos made with it are kept.`)) return
  await api('/music/' + song.value, { method: 'DELETE' })
  if (choice.song === song.value) picked.value = ''
  await refresh()
})
const add = (url: string) => act(async () => { await api('/music/download', { json: { url } }); results.value = null; await refresh() })
</script>

<template>
  <form class="flex flex-wrap gap-2.5" @submit.prevent="search">
    <template v-if="state.links">
      <UInput v-model="text" icon="i-lucide-search" size="lg" class="flex-[1_1_220px]" aria-label="Song name or link" placeholder="Search, or paste a YouTube or SoundCloud link" />
      <UButton type="submit" size="lg" color="neutral" variant="solid" :loading="searching">{{ searching ? 'Searching' : 'Find song' }}</UButton>
    </template>
    <FilePick label="Use a file" accept="audio/*,.opus,.webm" @pick="take" />
  </form>
  <ul v-if="results" class="mt-3">
    <li v-for="r in results" :key="r.url" class="flex items-center justify-between gap-3 border-t border-default py-2">
      <span class="min-w-0 wrap-anywhere">{{ r.title }} <span class="font-mono text-xs text-dimmed">{{ [r.by, r.seconds && clock(r.seconds)].filter(Boolean).join(', ') }}</span></span>
      <UButton :aria-label="`Add ${r.title}`" icon="i-lucide-plus" size="sm" @click="add(r.url)">Add</UButton>
    </li>
    <li v-if="!results.length" class="border-t border-default py-2">Nothing found. Try the artist and title.</li>
  </ul>
  <URadioGroup v-model="picked" :items="songs" aria-label="Your songs" class="mt-4" :ui="{ item: 'border-t border-default py-2.5', wrapper: 'flex-1', description: 'text-xs' }">
    <template #label="{ item }">
      <span class="flex items-center justify-between gap-3">
        {{ item.label }}
        <!-- interactive content inside a label does not pick the radio -->
        <UButton v-if="item.value" variant="ghost" size="xs" icon="i-lucide-trash-2" :aria-label="`Remove ${item.label}`" class="-my-1 shrink-0 hover:text-error" @click.prevent="remove(item)" />
      </span>
    </template>
    <template #description="{ item }">
      {{ item.uses == null ? '' : item.uses ? `used ${item.uses === 1 ? 'once' : `${item.uses} times`}` : 'not used yet' }}
    </template>
  </URadioGroup>
</template>
