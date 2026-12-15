<script setup lang="ts">
// Running in the background: the shell keeps these (settings, set_settings in src-tauri/src/main.rs).
import { invoke } from '@tauri-apps/api/core'
import { exit } from '@tauri-apps/plugin-process'

type Settings = { background: boolean, ask: boolean, autostart: boolean | null }  // autostart: null when unknown
const { state, act } = useMontage()
const now = ref<Settings | null>(null)
onMounted(() => act(async () => { now.value = await invoke<Settings>('settings') }))
const change = (key: keyof Settings, on: boolean) => act(async () => { now.value = await invoke<Settings>('set_settings', { [key]: on }) })

const quit = () => act(async () => {
  // the engine finishes a running job first: a recording cut short would leave CS2's settings changed
  const job = state.value?.jobs.find((j: any) => j.state === 'running')
  if (job && !confirm(`MontCS is busy: ${job.label.toLowerCase()}. It finishes that first, then quits. Quit?`)) return
  await exit(0)
})
</script>

<template>
  <div v-if="now" class="space-y-6">
    <USwitch
      :model-value="now.ask" label="Ask to record my highlights when I close CS2"
      description="When you have played for 5 minutes or more. Not when MontCS opens CS2 itself to record."
      @update:model-value="change('ask', $event)"
    />
    <USwitch
      :model-value="now.background" label="Keep running when this window is closed"
      description="MontCS waits in the background, with an icon in the tray, so it can ask when you close CS2. Opening MontCS again brings this window back."
      @update:model-value="change('background', $event)"
    />
    <USwitch
      v-if="now.autostart != null" :model-value="now.autostart" label="Start MontCS when I log in"
      description="In the background, without this window."
      @update:model-value="change('autostart', $event)"
    />
    <div class="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-default pt-6">
      <UButton icon="i-lucide-power" @click="quit">Quit MontCS</UButton>
      <span class="text-sm text-muted">Or use the tray icon.</span>
    </div>
  </div>
</template>
