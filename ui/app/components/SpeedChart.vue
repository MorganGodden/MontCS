<script setup lang="ts">
// The setup window's speed curve (DESIGN.md, The setup window): how fast the sample clip plays with one speed, from its
// cut in to its cut out across the whole width, on a speed scale that stays put, so changing the speed shows how the
// shape changes. The line moves to the new curve in 450ms (at once with reduced motion). The kills are marked, and
// the beats along the bottom; a playhead follows the example beside it, and pointing at the curve reads it. It is as
// wide as the window: the line is drawn in a fixed frame of W by H, stretched across, and its strokes do not stretch.
import { curve, realTime, resample, type Curve, type Timing } from '~/utils/speed'
const props = defineProps<{ timings: Record<string, Timing>, speed: string, name: string, progress: number | null }>()

const W = 1000, H = 72, LO = Math.log2(0.42), HI = Math.log2(7)
const y = (v: number) => 3 + (H - 6) * (1 - (Math.log2(v) - LO) / (HI - LO))
const clock = (t: number) => `0:${t.toFixed(1).padStart(4, '0')}`
const curves = computed<Record<string, Curve & { line: ReturnType<typeof resample> }>>(() => Object.fromEntries(
  [...Object.entries(props.timings).map(([k, p]) => [k, curve(p)] as const), ['none', realTime()] as const].map(([k, c]) => [k, { ...c, line: resample(c) }])))
const now = computed(() => curves.value[props.speed] ?? curves.value.snap!)

// the line as drawn, part way through a change included
const from = shallowRef<{ ys: number[], kills: number[] } | null>(null)
const part = ref(1)
let frame = 0
const drawn = () => {
  const to = now.value.line, f = from.value, p = part.value
  if (!f || p >= 1) return to
  return { ys: to.ys.map((v, i) => Math.exp(Math.log(f.ys[i]!) + (Math.log(v) - Math.log(f.ys[i]!)) * p)), kills: to.kills.map((k, i) => f.kills[i]! + (k - f.kills[i]!) * p) }
}
const shown = shallowRef(now.value.line)
watch(() => props.speed, (_, before) => {
  from.value = shown.value
  cancelAnimationFrame(frame)
  if (before === undefined || matchMedia('(prefers-reduced-motion: reduce)').matches) { part.value = 1; shown.value = now.value.line; return }
  const t0 = performance.now()
  const step = (t: number) => {
    const x = Math.min(Math.max((t - t0) / 450, 0), 1)
    part.value = x < 0.5 ? 4 * x * x * x : 1 - (2 - 2 * x) ** 3 / 2  // ease in and out
    shown.value = drawn()
    if (x < 1) frame = requestAnimationFrame(step)
  }
  part.value = 0
  frame = requestAnimationFrame(step)
})
watch(curves, () => { shown.value = now.value.line })
onUnmounted(() => cancelAnimationFrame(frame))
const moving = computed(() => part.value < 1)

const path = computed(() => { const ys = shown.value.ys, last = ys.length - 1; return ys.map((v, i) => `${i ? 'L' : 'M'}${(i / last * W).toFixed(1)} ${y(v).toFixed(1)}`).join('') })
const grid = [0.5, 2, 4].map(v => `M0 ${y(v).toFixed(1)}H${W}`).join('')
const ticks = [[4, '4×'], [2, '2×'], [1, '1×'], [0.5, '.5×']] as const
const kills = computed(() => shown.value.kills.map(k => `M${(k * W).toFixed(1)} 0V${H}`).join(''))
const beats = computed(() => {
  let d = ''
  for (let t = 0; t <= now.value.length + 1e-9; t += 0.5) d += `M${Math.min(t / now.value.length * W, W - 0.5).toFixed(1)} ${H - (Math.round(t * 2) % 4 ? 4 : 8)}V${H}`
  return d
})
// the fastest moment between the kills, numbered beside the top of its burst
const peak = computed(() => {
  const c = now.value, between = c.points.filter(p => p[0] > c.kills[0]! && p[0] < c.kills.at(-1)!)
  const top = between.reduce((a, p) => p[1] > a[1] ? p : a, between[0] ?? [0, 1])
  const end = between.filter(p => Math.abs(p[0] - top[0]) < 0.6 && p[1] > top[1] - 0.01).at(-1) ?? top
  return top[1] > 1.05 ? { text: `${top[1].toFixed(1)}×`, x: end[0] / c.length * 100, y: Math.max(y(top[1]) - 8, -2) } : null
})
const said = computed(() => {
  const vs = now.value.points.map(p => p[1]), fast = Math.max(...vs), slow = Math.min(...vs)
  return props.speed === 'none' ? 'Real time, 1×, all the way. The first kill is on a beat, the other two are not.'
    : `${slow.toFixed(2).replace(/0$/, '')}× on each kill, up to ${fast.toFixed(1)}×. The clip plays in ${now.value.length.toFixed(1)} seconds, every kill on a beat.`
})

const hover = ref<number | null>(null)
function point(e: MouseEvent) {
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect(), t = (e.clientX - r.left) / r.width * now.value.length
  hover.value = t >= 0 && t <= now.value.length ? t : null
}
const reading = computed(() => {
  if (hover.value == null || moving.value) return null
  const c = now.value, i = Math.max(c.points.findIndex(p => p[0] >= hover.value!), 0), [t, v] = c.points[i]!
  const x = t / c.length  // of the width
  return { x: x * W, at: x * 100, y: y(v), text: `${clock(t)} · ${v.toFixed(1)}×`, flip: x > 0.8 }
})
// without an example to follow, the playhead keeps the clip's own time
const playhead = computed(() => props.progress == null ? null : props.progress * 100)
</script>

<template>
  <section aria-labelledby="speed-lane" class="border-t border-default px-8 pt-2 pb-3 max-[860px]:px-6">
    <div class="flex h-6.5 items-center gap-4 whitespace-nowrap">
      <h3 id="speed-lane" class="font-mono text-[11px] font-medium tracking-[.14em] text-highlighted uppercase">Speed through the clip</h3>
      <span class="text-xs text-muted max-[900px]:hidden">Cut to cut. Point at it for the speed.</span>
      <span aria-hidden="true" class="ms-auto flex items-center gap-4 text-xs text-muted">
        <span class="inline-flex items-center gap-1.5"><svg width="18" height="6"><line x1="1" y1="3" x2="17" y2="3" stroke="#dcb866" stroke-width="2" stroke-linecap="round" /></svg>{{ name }}</span>
        <span class="inline-flex items-center gap-1.5"><svg width="18" height="6"><line x1="1" y1="3" x2="17" y2="3" stroke="#a8a399" stroke-width="1.5" stroke-dasharray="4 3" /></svg>Real time, 1×</span>
        <span class="inline-flex items-center gap-1.5"><svg width="6" height="12"><line x1="3" y1="0" x2="3" y2="12" stroke="#78746b" stroke-dasharray="2 2" /></svg>Kill</span>
        <span class="inline-flex items-center gap-1.5"><svg width="6" height="12"><line x1="3" y1="5" x2="3" y2="12" stroke="#8c887f" /></svg>Beat</span>
      </span>
    </div>
    <div class="grid grid-cols-[40px_minmax(0,1fr)] grid-rows-[72px_16px]">
      <div aria-hidden="true" class="relative">
        <span v-for="[v, label] in ticks" :key="label" class="absolute right-2 font-mono text-[10px] leading-3.5 text-muted" :style="{ top: `${y(v) - 7}px` }">{{ label }}</span>
      </div>
      <div class="relative cursor-crosshair" @mousemove="point" @mouseleave="hover = null">
        <svg
          role="img" :aria-label="`Speed through the clip with ${name}: ${said}`" :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none"
          :height="H" class="block w-full overflow-visible"
        >
          <path :d="grid" stroke="#2b2a26" fill="none" vector-effect="non-scaling-stroke" />
          <path :d="beats" stroke="#8c887f" fill="none" vector-effect="non-scaling-stroke" class="transition-opacity duration-200" :class="moving && 'opacity-0'" />
          <line x1="0" :x2="W" :y1="y(1)" :y2="y(1)" stroke="#a8a399" stroke-width="1.5" stroke-dasharray="6 4" vector-effect="non-scaling-stroke" />
          <path :d="kills" stroke="#78746b" stroke-dasharray="2 2" fill="none" vector-effect="non-scaling-stroke" />
          <path :d="path" fill="none" stroke="#dcb866" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke" />
          <line v-if="reading" :x1="reading.x" :x2="reading.x" y1="0" :y2="H" stroke="#f2eee6" vector-effect="non-scaling-stroke" />
        </svg>
        <span
          v-if="peak" aria-hidden="true" class="pointer-events-none absolute ms-2.25 font-mono text-[11px] text-highlighted transition-opacity duration-200"
          :class="moving && 'opacity-0'" :style="{ left: `${peak.x}%`, top: `${peak.y}px` }"
        >{{ peak.text }}</span>
        <span
          v-if="reading" aria-hidden="true" class="pointer-events-none absolute size-3 -translate-1/2 rounded-full border-2 border-(--ui-bg) bg-primary"
          :style="{ left: `${reading.at}%`, top: `${reading.y}px` }"
        />
        <div v-if="playhead != null" aria-hidden="true" class="pointer-events-none absolute -top-0.5 -bottom-0.5 w-px bg-(--ui-text-highlighted) opacity-70" :style="{ left: `${playhead}%` }" />
        <div v-else aria-hidden="true" class="pointer-events-none absolute inset-y-0 left-0 w-full">
          <div class="speed-sweep absolute -top-0.5 -bottom-0.5 w-px bg-(--ui-text-highlighted) opacity-70" :style="{ animationDuration: `${now.length}s` }" />
        </div>
        <span
          v-if="reading" aria-hidden="true" class="pointer-events-none absolute -top-6 rounded-[4px] border border-accented bg-elevated px-1.75 py-0.5 font-mono text-[11px] whitespace-nowrap text-highlighted"
          :class="reading.flip ? '-translate-x-full -ms-2' : 'ms-2'" :style="{ left: `${reading.at}%` }"
        >{{ reading.text }}</span>
      </div>
      <div />
      <div aria-hidden="true" class="relative font-mono text-[10px] text-muted">
        <span class="absolute top-0.5 left-0">0:00, the cut in</span>
        <span class="absolute top-0.5 right-0">{{ clock(now.length) }}, the cut out</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
@keyframes sweep { from { left: 0 } to { left: 100% } }
.speed-sweep { animation: sweep linear infinite; }
</style>
