<script setup lang="ts">
import { Preview } from '~/utils/preview'

const { draft, choice, time, span, playState, clip, act, preview } = useMontage()
const canvas = useTemplateRef('canvas')
const showZones = ref(false), volume = ref(0.8)
const vertical = computed(() => choice.formats[0] !== 'landscape')
const has = computed(() => Boolean(draft.value?.shots.length))
const total = computed(() => has.value ? span.value[1] - span.value[0] : 0)

onMounted(() => {
  const p: Preview = new Preview(canvas.value, {
    url: engineUrl,
    onTime(t: number) {
      time.value = t
      if (p.start !== span.value[0] || p.end !== span.value[1]) span.value = [p.start, p.end]
    },
    onState(now: typeof playState.value) { playState.value = now },
  })
  preview.value = p
})
watch(volume, v => preview.value?.setVolume(v))
const toggle = () => preview.value!.playing ? preview.value!.pause() : act(() => preview.value!.play())

/** What shows over the picture: nothing once the clip under the playhead has its preview files. */
const card = computed(() => {
  const shot = draft.value?.shots.findLast((s: any) => s.times[0] <= span.value[0] + time.value) ?? draft.value?.shots[0]
  if (!shot) return { title: 'Your preview shows here', lines: [] }
  if (preview.value && !preview.value.works) return { title: 'No preview in this browser', lines: ['It needs WebGL and WebCodecs, which are not available here. Exporting still works.'] }
  const c = clip(shot.id)
  if (!c || c.ready) return null
  return { title: kills(c), lines: [c.weapons.join(', '), `${mapName(c.map)}, round ${c.round}`], small: c.recorded ? 'Preparing the preview' : 'Not recorded yet' }
})
</script>

<template>
  <section aria-label="Preview" class="md:sticky md:top-8">
    <!-- As wide as the column, or as the height above the timeline allows (less the controls under it): the picture
         always fits whole and keeps its shape. -->
    <div
      class="relative mx-auto overflow-hidden bg-black ring-1 ring-white/10 shadow-2xl shadow-black/60"
      :class="vertical ? 'aspect-9/16 w-[min(100%,calc((100cqh-11rem)*9/16))] rounded-[1.75rem] max-md:max-w-75' : 'aspect-video w-[min(100%,calc((100cqh-11rem)*16/9))] rounded-lg'"
    >
      <canvas v-show="has" ref="canvas" width="540" height="960" class="block size-full" />
      <div v-if="card" class="absolute inset-0 grid place-content-center gap-1.5 bg-[radial-gradient(ellipse_at_center,var(--ui-bg-elevated),var(--ui-bg))] p-8 text-center">
        <strong class="text-2xl leading-tight font-semibold tracking-tight">{{ card.title }}</strong>
        <span v-for="line in card.lines" :key="line" class="text-sm text-muted">{{ line }}</span>
        <span v-if="card.small" class="mt-2 font-mono text-[11px] tracking-widest text-dimmed uppercase">{{ card.small }}</span>
      </div>
      <div v-if="vertical && showZones" aria-hidden="true">
        <i class="absolute inset-x-0 top-0 h-[6.8%] bg-red-500/40" />
        <i class="absolute right-0 top-[42%] bottom-[19%] w-[12%] bg-red-500/40" />
        <i class="absolute inset-x-0 bottom-0 h-[19%] bg-red-500/40" />
      </div>
    </div>
    <div class="mx-auto mt-4 flex max-w-95 items-center gap-3">
      <UButton
        :disabled="!has" color="neutral" variant="solid" size="lg" class="size-11 justify-center rounded-full"
        :icon="{ loading: 'i-lucide-loader-circle', playing: 'i-lucide-pause', paused: 'i-lucide-play' }[playState]"
        :ui="{ leadingIcon: playState === 'loading' ? 'animate-spin' : '' }"
        :aria-label="{ loading: 'Loading', playing: 'Pause', paused: 'Play' }[playState]" @click="toggle"
      />
      <span class="font-mono text-sm tabular-nums"><span class="text-highlighted">{{ clock(has ? time : 0) }}</span><span class="text-dimmed"> / {{ clock(total) }}</span></span>
      <label class="ml-auto flex items-center gap-2 text-muted">
        <UIcon :name="volume ? 'i-lucide-volume-2' : 'i-lucide-volume-x'" class="size-4" />
        <USlider v-model="volume" :min="0" :max="1" :step="0.05" size="xs" color="neutral" class="w-20" aria-label="Volume" />
      </label>
    </div>
    <USwitch v-if="vertical" v-model="showZones" size="sm" label="Show what TikTok covers" class="mx-auto mt-3 max-w-95 text-muted" />
  </section>
</template>
