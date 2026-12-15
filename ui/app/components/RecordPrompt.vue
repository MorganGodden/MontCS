<script setup lang="ts">
// The whole page of the small window the shell opens when the player closes CS2 (its label is "prompt").
import { invoke } from '@tauri-apps/api/core'

/** record: the main window comes forward and starts; never: no more of these (Settings turns them back on). */
const answer = (answer: 'record' | 'later' | 'never') => invoke('answer_prompt', { answer }).catch(() => {})
const key = (e: KeyboardEvent) => { if (e.key === 'Escape') answer('later') }
onMounted(() => addEventListener('keydown', key))
onUnmounted(() => removeEventListener('keydown', key))
</script>

<template>
  <main class="flex h-dvh flex-col justify-between gap-4 p-6">
    <div>
      <h1 class="mb-1.5 flex items-center gap-2.5 text-xl leading-tight font-semibold tracking-tight text-highlighted">
        <i class="size-2 shrink-0 rounded-full bg-primary" aria-hidden="true" />Make a video of your highlights?
      </h1>
      <p class="text-sm leading-relaxed text-pretty text-muted">
        MontCS gets the matches you just played from Steam, picks your best clips and records them. CS2 opens by itself for that.
      </p>
    </div>
    <div class="flex items-center gap-2">
      <UButton color="primary" variant="solid" size="lg" trailing-icon="i-lucide-circle-dot" class="font-semibold text-black" autofocus @click="answer('record')">
        Record highlights
      </UButton>
      <UButton variant="ghost" size="lg" @click="answer('later')">Not now</UButton>
      <UButton variant="link" color="neutral" size="sm" class="ml-auto text-dimmed" @click="answer('never')">Don't ask again</UButton>
    </div>
  </main>
</template>
