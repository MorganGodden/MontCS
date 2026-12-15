<script setup lang="ts">
import { Preview } from '~/utils/preview'

const { draft, choice, time, span, playState, clip, preview, volume } = useMontage()
const tall = useTemplateRef<any>('tall'), wide = useTemplateRef<any>('wide')
const showZones = ref(false)
// every format the export makes is shown, side by side
const shows = (format: string) => choice.formats.includes(format)
const both = computed(() => shows('vertical') && shows('landscape'))

onMounted(() => {
  const p: Preview = new Preview({ vertical: tall.value.canvas, landscape: wide.value.canvas }, {
    url: engineUrl,
    volume: volume.value,
    onTime(t: number) {
      time.value = t
      if (p.start !== span.value[0] || p.end !== span.value[1]) span.value = [p.start, p.end]
    },
    onState(now: typeof playState.value) { playState.value = now },
  })
  p.show(choice.formats)
  preview.value = p
})
watch(() => choice.formats, formats => preview.value?.show(formats))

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
  <section aria-label="Preview" class="stage md:sticky md:top-8" :class="{ both, zones: shows('vertical') }">
    <div class="flex flex-wrap items-start justify-center gap-4">
      <PreviewScreen v-show="shows('vertical')" ref="tall" format="vertical" :card :zones="showZones" class="vertical" />
      <PreviewScreen v-show="shows('landscape')" ref="wide" format="landscape" :card class="landscape" />
    </div>
    <PlayControls class="mt-4" />
    <USwitch v-if="shows('vertical')" v-model="showZones" size="sm" label="Show what TikTok covers" class="mt-3 text-muted" />
  </section>
</template>

<style scoped>
/* How large the pictures are. 100cqw x 100cqh is the scrolling part of the page, above the timeline (app.vue). They
   take its height, less its padding (2 x 2rem) and the controls under them, and leave at least 22rem beside them for
   the column on the right (with the 3rem gap). The vertical one is as tall as that allows. */
.stage {
  --tall: calc(100cqh - 8rem);
  --room: calc(min(100cqw, 100rem) - 4rem - 3rem - 22rem);
}
.stage.zones { --tall: calc(100cqh - 10rem); }  /* and the TikTok switch */
.vertical { width: min(var(--tall) * 9 / 16, var(--room)); }
.landscape { width: min(var(--tall) * 16 / 9, var(--room), 48rem); }
/* Both: the vertical one as tall as before if that leaves the landscape one 12rem, the landscape one in the rest. */
.both { --narrow: min(var(--tall) * 9 / 16, var(--room) - 13rem); }
.both .vertical { width: var(--narrow); }
.both .landscape { width: min(var(--room) - var(--narrow) - 1rem, var(--tall) * 16 / 9, 48rem); }
@media (width < 48rem) {  /* one column, the pictures under the steps */
  .vertical, .both .vertical { width: min(100%, 18.75rem); }
  .landscape, .both .landscape { width: 100%; }
}
</style>
