<script setup lang="ts">
import { invoke } from '@tauri-apps/api/core'
import { listen } from '@tauri-apps/api/event'
import { getCurrentWindow } from '@tauri-apps/api/window'

const { state, draft, songInfo, choice, openStep, connect, offerUpdate, refresh, take, api, act, lengthName } = useMontage()
// The shell also opens this page in small windows of their own: one asks, after CS2 closes, whether to record
// highlights (label "prompt"), one takes the license key while this PC is not signed in ("sign-in").
const label = (() => { try { return getCurrentWindow().label } catch { return 'main' } })()
const shell = '__TAURI_INTERNALS__' in window  // not in a plain browser: there the key is entered on this page
const over = ref(false)  // files are being dragged over the page

const look = computed(() => {
  const s = state.value, d = draft.value
  const off = choice.off.filter((e: string) => d && (e in s.moves || s.styles[d.style].includes(e))).length
  return d ? d.style[0].toUpperCase() + d.style.slice(1) + (off ? `, ${plural(off, 'effect')} off` : '') : ''
})
// The panels the recipe sentence and the Exports button open, one at a time.
const panels = computed(() => {
  const s = state.value, d = draft.value
  if (!s) return {} as Record<string, { title: string, now: string }>
  const free = s.clips.filter((c: any) => !c.used && !c.failed).length
  return {
    music: { title: 'Song', now: d ? songTitle(s.songs.find((x: any) => x.id === d.song)?.name ?? '') + (choice.song ? '' : ' · picked for you') : 'None yet' },
    clips: { title: 'Clips', now: d?.shots.length ? `${d.shots.length} in this video, ${free - d.shots.length} spare` : plural(free, 'clip') },
    look: { title: 'Look', now: look.value },
    length: { title: 'Length', now: d ? (d.minimum === s.minimum ? 'Over a minute' : `At least ${lengthName(d.minimum).toLowerCase()}`) + (choice.seconds == null ? ', your default' : ', this video only') : '' },
    finished: { title: 'Exports', now: plural(s.videos.length, 'video') },
    settings: { title: 'Settings', now: 'How long videos are, and MontCS waiting in the background' },
  } as Record<string, { title: string, now: string }>
})
const panel = computed(() => openStep.value ? panels.value[openStep.value] : undefined)
const open = computed({ get: () => !!panel.value, set: (v: boolean) => { if (!v) openStep.value = undefined } })
const word = '-my-1.5 inline-block rounded-sm py-1.5 font-medium text-highlighted underline decoration-dashed decoration-1 decoration-white/35 underline-offset-[.22em] transition-colors hover:decoration-primary hover:decoration-solid focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary'

const signOut = () => act(async () => {
  if (!confirm('Sign out of MontCS on this PC? Your clips and videos stay here, and this PC\'s place on your license is freed. Enter your key to sign in again.')) return
  await api('/license', { method: 'DELETE' })
  await refresh()
})

const hasFiles = (e: DragEvent) => e.dataTransfer!.types.includes('Files')
function dragOver(e: DragEvent) { if (hasFiles(e)) { e.preventDefault(); over.value = true } }
function dragLeave(e: DragEvent) { if (!e.relatedTarget) over.value = false }
function dropFiles(e: DragEvent) { if (hasFiles(e)) { e.preventDefault(); over.value = false; take([...e.dataTransfer!.files]) } }

// Not signed in, or not any more (signed out, or the key stopped working): the shell's sign-in window takes this one's place.
const signIn = () => { if (shell && state.value?.licensed === false && !document.hidden) invoke('sign_in').catch(() => {}) }
watch(() => state.value?.licensed, signIn)

let timer: ReturnType<typeof setInterval>
// While the window is hidden (MontCS in the background) the engine is not asked every second; once shown, at once.
const tick = () => { if (!document.hidden) refresh() }
const visible = () => { tick(); signIn() }  // asked once each time it is shown, not every second: that would keep taking the focus
onMounted(async () => {
  if (label !== 'main') return
  if (shell) await listen('signed-in', () => refresh())
  for (const [name, fn] of [['dragover', dragOver], ['dragleave', dragLeave], ['drop', dropFiles]] as const) addEventListener(name, fn as any)
  await connect()
  refresh(); timer = setInterval(tick, 1000)
  document.addEventListener('visibilitychange', visible)
  offerUpdate()
  ;(window as any).montage = useMontage()  // for the browser console
})
onUnmounted(() => { clearInterval(timer); document.removeEventListener('visibilitychange', visible) })
</script>

<template>
  <UApp :tooltip="{ delayDuration: 300 }">
    <RecordPrompt v-if="label === 'prompt'" />
    <SignIn v-else-if="label === 'sign-in'" alone @done="invoke('signed_in')" />
    <!-- The page scrolls above the timeline, which stays at the bottom of the window. The scrolling part is a size
         container, so the preview can fit itself into the height that is left (100cqh), and its column is as wide as
         the preview is then (StagePreview). -->
    <div v-else class="flex h-dvh flex-col" :class="{ 'outline-2 -outline-offset-8 outline-dashed outline-primary': over }">
      <main class="min-h-0 flex-1 overflow-y-auto [container-type:size]">
        <div class="mx-auto grid max-w-400 grid-cols-[minmax(0,1fr)] items-start gap-x-12 gap-y-8 p-4 md:grid-cols-[auto_minmax(0,1fr)] md:p-8">
          <StagePreview />
          <section class="max-md:order-first">
            <div class="mb-6 flex items-center justify-between gap-4">
              <h1 class="flex items-center gap-2 font-mono text-xs font-medium tracking-[.2em] text-muted uppercase">
                <i class="size-2 rounded-full bg-primary" aria-hidden="true" />CS2 montage
              </h1>
              <div class="flex items-center gap-2">
                <UButton v-if="state?.licensed" variant="ghost" size="sm" class="min-h-9 font-mono text-xs text-muted" @click="signOut">Sign out</UButton>
                <UTooltip text="Settings">
                  <UButton variant="ghost" size="sm" icon="i-lucide-settings" aria-label="Settings" aria-haspopup="dialog" class="min-h-9 text-muted" @click="openStep = 'settings'" />
                </UTooltip>
                <UButton v-if="state?.videos.length" variant="outline" size="sm" icon="i-lucide-film" aria-haspopup="dialog" class="min-h-9 font-mono text-xs" @click="openStep = 'finished'">
                  Exports <span class="rounded-sm bg-white/10 px-1.5 text-muted tabular-nums">{{ state.videos.length }}</span>
                </UButton>
              </div>
            </div>
            <NextStep />
            <div v-if="state && !state.licensed" class="mt-8 border-t border-default pt-6"><SignIn v-if="!shell" @done="refresh" /></div>
            <div v-else-if="state && !state.songs.length" class="mt-8 border-t border-default pt-6"><StepSong /></div>
            <p v-else-if="state" class="mt-8 max-w-[40ch] border-t border-default pt-6 text-xl leading-[1.6] tracking-tight text-pretty text-dimmed max-md:text-lg">
              <template v-if="draft?.shots.length">
                A <button :class="[word, 'tabular-nums']" aria-haspopup="dialog" :aria-label="`Length: ${clock(draft.seconds)}, ${panels.length!.now.toLowerCase()}. Change`" @click="openStep = 'length'">{{ clock(draft.seconds) }}</button>{{ ' ' }}
                <button :class="word" aria-haspopup="dialog" :aria-label="`Look: ${look}. Change`" @click="openStep = 'look'">{{ look.split(',')[0] }}</button> cut of{{ ' ' }}
                <button :class="word" aria-haspopup="dialog" :aria-label="`Clips: ${panels.clips!.now}. Change`" @click="openStep = 'clips'">{{ plural(draft.shots.length, 'clip') }}</button> set to{{ ' ' }}
                <button :class="word" aria-haspopup="dialog" :aria-label="`Song: ${panels.music!.now}. Change`" @click="openStep = 'music'">{{ songTitle(state.songs.find((x: any) => x.id === draft.song)?.name ?? '') }}</button>.
              </template>
              <template v-else>
                No video yet. Try another <button :class="word" aria-haspopup="dialog" @click="openStep = 'music'">song</button>,{{ ' ' }}
                your <button :class="word" aria-haspopup="dialog" @click="openStep = 'clips'">clips</button> or the{{ ' ' }}
                <button :class="word" aria-haspopup="dialog" @click="openStep = 'look'">look</button>.
              </template>
            </p>
            <USlideover v-model:open="open" :title="panel?.title" :description="panel?.now" :ui="{ content: 'sm:max-w-xl', title: 'text-lg font-semibold', description: 'font-mono text-xs' }">
              <template #body>
                <StepSong v-if="openStep === 'music'" />
                <StepClips v-else-if="openStep === 'clips'" />
                <StepLook v-else-if="openStep === 'look'" />
                <StepLength v-else-if="openStep === 'length'" />
                <FinishedVideos v-else-if="openStep === 'finished'" />
                <StepSettings v-else-if="openStep === 'settings'" />
              </template>
            </USlideover>
          </section>
        </div>
      </main>
      <footer v-if="draft?.shots.length && songInfo" class="shrink-0 border-t border-default bg-default px-4 pt-3 pb-4 md:px-8">
        <TimelineStrip class="mx-auto max-w-400" />
      </footer>
    </div>
  </UApp>
</template>
