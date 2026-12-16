<script setup lang="ts">
// An example of a setting (DESIGN.md, The setup window): a short 16:9 loop from a sample match, made by MontCS's own
// renderer, so it shows what an export does (the live preview leaves out motion blur and sharpening). The loops are
// files in data/examples, named by utils/examples.ts; one that is not there shows a card that says so. It plays by
// itself, without sound, and with reduced motion it waits to be played. look: draws a look's colour and corners over
// it, for the look editor (close, not exact: the example itself has neither).
import type { Look } from '~/utils/looks'
const props = defineProps<{ name: string, label: string, look?: Look, sound?: boolean }>()
const emit = defineEmits<{ progress: [fraction: number | null] }>()
const video = useTemplateRef<HTMLVideoElement>('video')
const still = import.meta.client && matchMedia('(prefers-reduced-motion: reduce)').matches
const missing = ref(false), playing = ref(false), muted = ref(true)
const src = computed(() => engineUrl(`/files/examples/${encodeURIComponent(props.name)}.mp4`))
const shade = computed(() => props.look ? lookFilter(props.look) : null)

let frame = 0
function follow() {  // where the loop is, for a curve drawn beside it (SpeedChart)
  const v = video.value
  emit('progress', v && v.duration ? v.currentTime / v.duration : null)
  if (playing.value) frame = requestAnimationFrame(follow)
}
function play() { video.value?.play().catch(() => { playing.value = false }) }
function toggle() { if (playing.value) video.value?.pause(); else play() }
watch(src, () => { missing.value = false; playing.value = false; emit('progress', null) })
watch(playing, on => { cancelAnimationFrame(frame); if (on) frame = requestAnimationFrame(follow) })
onUnmounted(() => cancelAnimationFrame(frame))
</script>

<template>
  <div class="relative aspect-video w-full overflow-hidden rounded-[4px] bg-black">
    <video
      v-show="!missing" ref="video" :key="src" :src="src" :aria-label="label" :autoplay="!still" :muted="muted" loop playsinline preload="auto"
      class="size-full object-contain" :style="shade ? { filter: shade.filter } : undefined"
      @error="missing = true; emit('progress', null)" @play="playing = true" @pause="playing = false"
    />
    <!-- not on this PC: a card in its place, never other footage -->
    <div
      v-if="missing" role="img" :aria-label="`${label} The example is not on this PC yet.`"
      class="absolute inset-0 bg-[radial-gradient(90%_120%_at_50%_45%,#5a4d38,#352d22_55%,#1b1813)]" :style="shade ? { filter: shade.filter } : undefined"
    >
      <UIcon name="i-lucide-crosshair" class="absolute top-1/2 left-1/2 size-7 -translate-1/2 text-highlighted opacity-50" />
    </div>
    <template v-if="shade">
      <div aria-hidden="true" class="pointer-events-none absolute inset-0 bg-[linear-gradient(180deg,#ffb066,#3a6fd0)] mix-blend-soft-light" :style="{ opacity: shade.tone }" />
      <div aria-hidden="true" class="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_90%_at_50%_50%,transparent_40%,black_100%)]" :style="{ opacity: shade.corners }" />
    </template>
    <span aria-hidden="true" class="absolute top-2.5 left-2.5 rounded-[2px] bg-primary px-1.5 font-mono text-[10px] leading-4 font-medium tracking-[.1em] text-[#0d0d0c]">EXAMPLE</span>
    <p v-if="missing" class="absolute bottom-3 left-3 rounded-[2px] bg-[#0d0d0c]/80 px-2 py-0.5 text-xs text-muted">Not on this PC yet</p>
    <div v-else class="absolute right-2 bottom-2 flex gap-1">
      <UButton
        v-if="sound" color="neutral" variant="solid" size="xs" class="bg-[#0d0d0c]/80 text-highlighted hover:bg-[#0d0d0c]"
        :aria-pressed="!muted" @click="muted = !muted"
      >{{ muted ? 'Sound on' : 'Sound off' }}</UButton>
      <UTooltip :text="playing ? 'Pause' : 'Play'">
        <UButton
          color="neutral" variant="solid" size="xs" :icon="playing ? 'i-lucide-pause' : 'i-lucide-play'" :aria-label="playing ? 'Pause' : 'Play'"
          class="bg-[#0d0d0c]/80 text-highlighted hover:bg-[#0d0d0c]" @click="toggle"
        />
      </UTooltip>
    </div>
  </div>
</template>
