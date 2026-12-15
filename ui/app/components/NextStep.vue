<script setup lang="ts">
import { invoke } from '@tauri-apps/api/core'
import { relaunch } from '@tauri-apps/plugin-process'

const { state, draft, problem, stopped, copying, changed, clip, start, exportVideo, undo } = useMontage()

/** The one thing to do next, worked out from what the app reports. */
const next = computed(() => {
  const s = state.value, d = draft.value
  const job = s?.jobs.find((j: any) => j.state === 'running'), waiting = s?.jobs.filter((j: any) => j.state === 'waiting').length
  let title, detail = '', part: number | null = null, short = false, busy = false, go: [string, () => void, string?] | null = null
  if (stopped.value) [title, detail, go] = ['MontCS stopped working', stopped.value, ['Restart', relaunch, 'i-lucide-rotate-ccw']]
  else if (!s) [title, detail, busy] = ['Starting MontCS', '', true]
  else if (!s.licensed) {
    // The shell shows its sign-in window instead of this one, so this is seen only for a moment, or in a plain browser.
    title = 'Sign in to MontCS'
    // a reason from the server (cancelled, refunded, signed out elsewhere) is worth showing; the plain request is not
    const why = problem.value.includes('license') && !problem.value.startsWith('Enter your license key') ? ` ${problem.value}` : ''
    detail = `Enter your license key. It is on the page you bought MontCS on.${why}`
    if ('__TAURI_INTERNALS__' in window) go = ['Sign in', () => invoke('sign_in'), 'i-lucide-key-round']
  }
  else if (job) {
    title = job.label
    detail = job.text || 'Working'
    part = job.fraction; busy = part == null
    if (part != null) detail += `, ${Math.round(part * 100)}%`
    detail += '.'
    if (job.text.startsWith('Recording')) detail += ' Leave the CS2 window alone.'
    if (waiting) detail += ` ${plural(waiting, 'more job')} after this.`
  } else if (!s.songs.length) {
    title = 'Add a song to start'
    detail = `${s.links ? 'Search for one or paste a link below' : 'Add an audio file below'}. Your clips are cut to its beat, and everything after this is automatic.`
  } else if (!s.matches.length) {
    title = 'Get your matches'
    detail = 'This downloads your recent matchmaking games from Steam, picks your best clips and records them. CS2 opens by itself, so close it first.'
    go = ['Start', () => start(true), 'i-lucide-download']
  } else if (problem.value || !d) {
    title = d && d.seconds < d.minimum ? 'Not enough clips for a video yet' : 'This video needs a change'
    detail = problem.value + (title.startsWith('Not') ? ' Play some more matches, then check again. New clips are recorded in CS2 automatically.' : '')
    part = Math.min((d?.seconds ?? 0) / (d?.minimum ?? s.minimum), 1); short = true
    go = ['Check for new matches', () => start(true), 'i-lucide-refresh-cw']
  } else if (d.missing) {
    title = `Your next video needs ${plural(d.missing, 'recording')}`
    detail = `CS2 opens, plays back your clips and closes again. It takes ${minutes(d.record_seconds)}. Close CS2 first and leave its window alone.`
    go = ['Record clips', () => start(false), 'i-lucide-circle-dot']
  } else if (!d.shots.every((x: any) => clip(x.id)?.ready)) {
    title = 'Preparing the preview'; busy = true
  } else {
    const again = d.shots.filter((x: any) => clip(x.id).reused).length, all = again === d.shots.length
    title = all ? `You can make another ${clock(d.seconds)} version` : `Your ${clock(d.seconds)} video is ready`
    detail = all ? 'All of these clips are already in finished videos, but none of those are published. Try another song or look, or get new matches under Clips.'
      : 'Play the preview. Change the song or the look below, or rearrange clips in the timeline. It all shows up right away.'
        + (again ? ` ${again} of the ${d.shots.length} clips are also in finished videos you haven't published.` : '')
    go = ['Export video', exportVideo, 'i-lucide-arrow-up-right']
  }
  return { title, detail, part, short, busy, go, job, undo: !job && s && changed.value }
})

const notes = computed(() => {
  const jobs = state.value?.jobs ?? [], last = jobs.filter((j: any) => ['done', 'failed'].includes(j.state)).at(-1)
  const items: [string, boolean][] = [...copying.values()].map(text => [text, false])
  for (const j of jobs) if (j.state === 'failed' && j.id > jobs.at(-1).id - 3) items.push([`${j.label} did not work. ${j.text}`, true])
  if (last?.state === 'done' && last.text) items.push([last.text, false])
  return items
})

useHead({ title: () => next.value.job?.fraction != null ? `${Math.round(next.value.job.fraction * 100)}% CS2 montage` : 'CS2 montage' })
</script>

<template>
  <div aria-live="polite" class="min-h-44">
    <h2 class="mb-3 text-[2.5rem] leading-[1.05] font-semibold tracking-[-0.035em] text-balance text-highlighted max-md:text-3xl">{{ next.title }}</h2>
    <p class="mb-5 max-w-[58ch] text-base leading-relaxed text-pretty text-muted">{{ next.detail }}</p>
    <UProgress
      v-if="next.part != null || next.busy"
      :model-value="next.busy ? null : next.part! * 100"
      :color="next.short ? 'warning' : 'primary'"
      size="sm"
      class="mb-5 max-w-140"
    />
    <div class="flex flex-wrap items-center gap-2.5">
      <UButton
        v-if="next.go" color="primary" variant="solid" size="xl" :trailing-icon="next.go[2]"
        class="h-12 px-6 font-semibold text-black transition-transform active:scale-[.98]" @click="next.go[1]"
      >
        {{ next.go[0] }}
      </UButton>
      <UButton v-if="next.undo" variant="ghost" size="xl" icon="i-lucide-undo-2" class="h-12" @click="undo">Undo my changes</UButton>
    </div>
  </div>
  <ul class="mt-4 space-y-1 text-sm">
    <li v-for="([text, failed], i) in notes" :key="i" class="flex gap-2 wrap-anywhere" :class="failed ? 'text-error' : 'text-muted'">
      <UIcon :name="failed ? 'i-lucide-circle-alert' : 'i-lucide-check'" class="mt-0.5 size-4 shrink-0" />{{ text }}
    </li>
  </ul>
</template>
