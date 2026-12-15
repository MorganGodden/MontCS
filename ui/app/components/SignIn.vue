<script setup lang="ts">
// Entering the license key. The shell shows this in a small window of its own (label "sign-in") while this PC is not
// signed in; in a plain browser, where there is no shell, the main page shows it.
import { invoke } from '@tauri-apps/api/core'

const props = defineProps<{ alone?: boolean }>()  // alone: the whole page of its own window
const emit = defineEmits<{ done: [] }>()
const { api } = useMontage()
const key = ref(''), busy = ref(false), error = ref(''), ready = ref(!props.alone)
const why = ref('')  // what the server said when it stopped taking this PC's key, if it did

onMounted(async () => {
  try {
    if (props.alone) setEngine(await invoke('engine'))
    ready.value = true
    const now = await api('/license')
    if (now.licensed) emit('done')  // signed in meanwhile
    why.value = now.why
  } catch (e: any) { error.value = e.message ?? String(e) }
})

async function activate() {
  busy.value = true; error.value = ''
  try {
    await api('/license', { json: { key: key.value } })
    key.value = ''
    emit('done')
  } catch (e: any) { error.value = e.message } finally { busy.value = false }
}
</script>

<template>
  <main :class="alone ? 'flex h-dvh flex-col justify-center gap-5 p-7' : 'grid gap-4'">
    <div v-if="alone">
      <h1 class="mb-1.5 flex items-center gap-2.5 text-xl leading-tight font-semibold tracking-tight text-highlighted">
        <i class="size-2 shrink-0 rounded-full bg-primary" aria-hidden="true" />Sign in to MontCS
      </h1>
      <p class="text-sm leading-relaxed text-pretty text-muted">
        Enter your license key. It is on the page you bought MontCS on. Videos are planned on the MontCS server, so this needs an internet connection.
      </p>
    </div>
    <p v-if="why" class="text-sm leading-snug text-pretty text-warning">{{ why }}</p>
    <form class="grid gap-2.5" @submit.prevent="activate">
      <UInput
        v-model="key" size="lg" class="w-full" :ui="{ base: 'font-mono' }" aria-label="License key" :autofocus="alone"
        placeholder="MONTCS-XXXXX-XXXXX-XXXXX-XXXXX" autocomplete="off" spellcheck="false" :aria-invalid="!!error" aria-describedby="sign-in-error"
      />
      <div class="flex items-center gap-3">
        <UButton type="submit" size="lg" color="primary" variant="solid" class="font-semibold text-black" :loading="busy || !ready" :disabled="!key.trim() || !ready">
          Sign in
        </UButton>
        <span v-if="!ready && !error" class="text-xs text-muted">Starting MontCS</span>
      </div>
      <p id="sign-in-error" class="min-h-10 text-sm leading-snug text-error" role="alert">{{ error }}</p>
    </form>
  </main>
</template>
