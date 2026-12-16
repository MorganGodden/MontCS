<script setup lang="ts">
import { invoke } from '@tauri-apps/api/core'
import { listen } from '@tauri-apps/api/event'
import { getCurrentWindow } from '@tauri-apps/api/window'

const { state, openStep, connect, offerUpdate, refresh, take, takeDefaults } = useMontage()
// The shell also opens this page in windows of their own: one asks, after CS2 closes, whether to record highlights
// (label "prompt"), one takes the license key while this PC is not signed in ("sign-in"), and one sets the defaults
// for the first time, or again from Settings ("setup").
const label = (() => { try { return getCurrentWindow().label } catch { return 'main' } })()
const shell = '__TAURI_INTERNALS__' in window  // not in a plain browser: there the key is entered in the column
const over = ref(false)  // files are being dragged over the page

// The slideovers the masthead opens, one at a time: for managing things, never for changing the video.
const panels = computed(() => {
  const s = state.value
  if (!s) return {} as Record<string, { title: string, now: string }>
  return {
    library: { title: 'Library', now: `${plural(s.songs.length, 'song')}, ${plural(s.matches.length, 'match', 'matches')}` },
    looks: { title: 'Looks', now: 'A look sets the speed, the effects, the cuts, the gun cam, the colour and the sound.' },
    finished: { title: 'Exports', now: plural(s.videos.length, 'video') },
    settings: { title: 'Settings', now: 'How long videos are, MontCS in the background, and your account' },
  } as Record<string, { title: string, now: string }>
})
const panel = computed(() => openStep.value ? panels.value[openStep.value] : undefined)
const open = computed({ get: () => !!panel.value, set: (v: boolean) => { if (!v) openStep.value = undefined } })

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
  if (shell) await listen('setup-done', () => takeDefaults())
  for (const [name, fn] of [['dragover', dragOver], ['dragleave', dragLeave], ['drop', dropFiles]] as const) addEventListener(name, fn as any)
  await connect()
  await loadLooks().catch(() => {})  // before the first plan, which asks for the default look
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
    <SetupWindow v-else-if="label === 'setup'" />
    <!-- The editor (DESIGN.md, Layout): the masthead; the stage and the column; the timeline, docked. -->
    <div v-else class="flex h-dvh flex-col" :class="{ 'outline-2 -outline-offset-8 outline-dashed outline-primary': over }">
      <MastHead />
      <div class="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)_440px] grid-rows-[minmax(0,1fr)] max-[1100px]:grid-cols-[minmax(0,1fr)_360px] max-[860px]:grid-cols-[minmax(0,1fr)_312px]">
        <StagePreview />
        <StoryColumn />
      </div>
      <TimelineStrip />
      <USlideover
        v-model:open="open" :title="panel?.title" :description="panel?.now"
        :ui="{ content: 'sm:max-w-[560px] bg-elevated', title: 'font-serif text-[30px] font-normal text-highlighted', description: 'text-[13px] text-muted' }"
      >
        <template #body>
          <LibraryPanel v-if="openStep === 'library'" />
          <LooksPanel v-else-if="openStep === 'looks'" />
          <FinishedVideos v-else-if="openStep === 'finished'" />
          <StepSettings v-else-if="openStep === 'settings'" />
        </template>
      </USlideover>
    </div>
  </UApp>
</template>
