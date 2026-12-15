<script setup lang="ts">
const { state, draft, choice, selected, songInfo, preview, time, span, clip, cut, named, act, move, leaveOut, addSpare, setCut, setCam, setEmphasis, moveDrop, plan } = useMontage()
const wave = useTemplateRef('wave')
const spare = ref<string>()

const total = computed(() => span.value[1] - span.value[0])
/** A label that fits a thin box: 2×, WB (wallbang), SM (smoke). */
const short = (c: any) => c.kills === 1 ? (c.tags.includes('wallbang') ? 'WB' : 'SM') : `${c.kills}×`
const shots = computed(() => {
  const all = draft.value.shots, lengths = all.map((s: any) => s.times.at(-1) - s.times[0])
  const sum = lengths.reduce((a: number, b: number) => a + b)
  let before = 0
  return all.map((s: any, i: number) => {
    const c = clip(s.id), length = lengths[i], at = before / sum * 100  // where its box starts in the strip, %
    before += length
    return {
      s, c, i, length, at,
      marks: s.times.slice(1, -1).map((k: number) => (k - s.times[0]) / length * 100),
      title: `${s.parent ? 'Replay: ' : ''}${kills(c)}, ${c.weapons.join(', ')}, ${mapName(c.map)} round ${c.round}${s.camera ? `, ${state.value.shapes[s.camera.shape].toLowerCase()} ${state.value.angles[s.camera.angle].toLowerCase()}` : ''}${s.steps ? `. Starts with ${state.value.moves[s.transition[0]]}` : ''}`,
      mine: i > 0 && cut(all[i - 1], s) in choice.cuts,
    }
  })
})

const strip = useTemplateRef<HTMLElement>('strip')
const menu = ref(false)  // the selected clip's popover
const anchor = ref<HTMLElement>()
let toTransition = false  // opened from a seam: focus the transition picker
const boxes = () => [...strip.value!.querySelectorAll<HTMLElement>('[data-clip]')]

function pick(i: number) {
  const s = draft.value.shots[i]
  selected.value = s.id; preview.value!.seek(s.times[0] - preview.value!.start + 0.2)
  anchor.value = boxes()[i]; menu.value = true
}
function onKey(e: KeyboardEvent, i: number) {
  const step = ({ ArrowLeft: -1, ArrowRight: 1 } as any)[e.key]
  if (!step) return
  e.preventDefault()
  if (e.altKey) move(draft.value.shots[i].id, i + step)  // Alt+arrow moves the clip
  else boxes()[i + step]?.focus()
}
const toSeam = (i: number) => { toTransition = true; pick(i) }
function openFocus(e: Event) {
  if (!toTransition) return
  toTransition = false; e.preventDefault(); nextTick(() => document.getElementById('transition')?.focus())
}

// --- Dragging a clip to reorder. Pointer events, because native drag and drop never starts on a button in Firefox.
const drag = ref<{ id: string, from: number, x0: number, dx: number, slot: number, line: number, on: boolean } | null>(null)
let dragged = false  // swallows the click that ends a drag
function grab(e: PointerEvent, i: number) {
  // on touch a swipe scrolls the strip instead; the popover's arrows reorder there
  if (e.button !== 0 || e.pointerType === 'touch') return
  drag.value = { id: draft.value.shots[i].id, from: i, x0: e.clientX, dx: 0, slot: i, line: 0, on: false }
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
function pull(e: PointerEvent) {
  const d = drag.value
  if (!d || (!d.on && Math.abs(e.clientX - d.x0) < 5)) return
  if (!d.on) { d.on = true; menu.value = false }
  d.dx = e.clientX - d.x0
  // the new place is after every other clip whose middle is left of the pointer
  const box = strip.value!.getBoundingClientRect()
  const others = boxes().filter((_, j) => j !== d.from).map(c => c.getBoundingClientRect())
  d.slot = others.filter(r => r.left + r.width / 2 < e.clientX).length
  d.line = (d.slot ? others[d.slot - 1]!.right + 0.5 : others[0]!.left - 0.5) - box.left
}
function release() {
  const d = drag.value
  drag.value = null
  if (!d?.on) return
  dragged = true; setTimeout(() => { dragged = false })
  if (d.slot !== d.from) move(d.id, d.slot)
}
const clickClip = (i: number) => { if (!dragged) pick(i) }

// --- Scrubbing: drag along the ruler, or use the arrow keys on it
const ruler = useTemplateRef<HTMLElement>('ruler')
let resume = false
const ticks = computed(() => Array.from({ length: Math.floor(total.value) + 1 }, (_, t) => t))
const seekTo = (t: number) => preview.value?.seek(t)
function scrubStart(e: PointerEvent) {
  if (e.button !== 0) return
  resume = Boolean(preview.value?.playing); preview.value?.pause()
  ruler.value!.setPointerCapture(e.pointerId); scrub(e)
}
function scrub(e: PointerEvent) {
  if (!ruler.value!.hasPointerCapture(e.pointerId)) return
  const r = ruler.value!.getBoundingClientRect()
  seekTo(Math.min(Math.max((e.clientX - r.left) / r.width, 0), 1) * total.value)
}
function scrubEnd() { if (resume) act(() => preview.value!.play()); resume = false }
function scrubKey(e: KeyboardEvent) {
  const to = ({ ArrowLeft: time.value - (e.shiftKey ? 5 : 1), ArrowRight: time.value + (e.shiftKey ? 5 : 1), Home: 0, End: total.value } as any)[e.key]
  if (to != null) { e.preventDefault(); seekTo(to) }
}

// --- The selected clip
const at = computed(() => draft.value.shots.findIndex((s: any) => s.id === selected.value))
const about = computed(() => {
  const c = clip(selected.value), s = draft.value.shots[at.value]
  return c && {
    title: (s.parent ? 'Replay: ' : '') + kills(c),
    meta: [c.weapons.join(', '), `${mapName(c.map)} round ${c.round}`, ...c.tags,
      ...s.steps ? [`starts with ${state.value.moves[s.transition[0]]}`] : [], ...c.reused ? ['also in an unpublished video'] : []].join(', '),
  }
})
watch(about, a => { if (!a) menu.value = false })
/** How the selected clip is filmed. Its replay, if it has one, is the shot after it. */
const camera = computed(() => {
  const s = draft.value.shots[at.value]
  if (!s) return null
  const id = s.parent ?? s.id, filmed = draft.value.shots.find((x: any) => x.parent === id) ?? draft.value.shots.find((x: any) => x.id === id)
  const shape = filmed?.camera?.shape ?? 'pov', angle = filmed?.camera?.angle ?? 'rifle'
  const want = choice.cams[id]
  return {
    id, shape, angle,
    shapes: Object.entries(state.value.shapes).map(([value, label]) => ({ value, label })),
    angles: Object.entries(state.value.angles).map(([value, label]) => ({ value, label })),
    // the planned camera is there, but its recording is not yet
    waiting: shape !== 'pov' && !(filmed?.video ?? '').includes(angle),
    auto: !want && shape !== 'pov',
  }
})
/** Whether the selected clip shows its kill messages big. A replay goes with its clip. */
const emphasis = computed(() => {
  const s = draft.value.shots[at.value]
  if (!s) return null
  const id = s.parent ?? s.id
  return { id, on: Boolean(s.emphasis), auto: choice.emphasis[id] == null }
})
const into = computed(() => {
  if (at.value < 1) return null
  const s = draft.value.shots[at.value], key = cut(draft.value.shots[at.value - 1], s), wanted = choice.cuts[key]
  return {
    s, key, wanted,
    items: [{ value: 'auto', label: wanted ? 'Automatic' : `Automatic: ${named(s.kind)}` }, ...s.fits.map((kind: string) => ({ value: kind, label: named(kind) }))],
  }
})
const spares = computed(() => draft.value.spare.map(clip).sort((a: any, b: any) => a.reused - b.reused || b.score - a.score).map((c: any) => ({
  value: c.id, label: `${kills(c)}, ${c.weapons.join(', ')}, ${mapName(c.map)} round ${c.round}${c.recorded ? '' : ' (not recorded)'}${c.reused ? ' (in an unpublished video)' : ''}`,
})))
function addPicked(id: string) { addSpare(id, at.value); nextTick(() => { spare.value = undefined }) }


// --- The song, with the drop on it
const nearestBar = (t: number) => songInfo.value.bars.reduce((a: number, b: number) => Math.abs(songInfo.value.beats[b] - t) < Math.abs(songInfo.value.beats[a] - t) ? b : a)
const dropBeat = computed(() => nearestBar(draft.value.shots.find((s: any) => s.drop).times[1]))
function drawWave() {
  const c = wave.value, info = songInfo.value
  if (!c || !info || !c.clientWidth) return
  const w = c.clientWidth, h = c.clientHeight, [start, end] = span.value
  c.width = w * devicePixelRatio; c.height = h * devicePixelRatio
  const g = c.getContext('2d')!, x = (t: number) => t / info.duration * w, step = w / info.peaks.length
  g.scale(devicePixelRatio, devicePixelRatio)
  g.fillStyle = 'rgba(255,255,255,.04)'; g.fillRect(x(start), 0, x(end) - x(start), h)
  // one 2px bar every 3px, the loudest peak under it
  for (let px = 0; px < w; px += 3) {
    const from = Math.floor(px / step), p = Math.max(...info.peaks.slice(from, Math.max(Math.floor((px + 3) / step), from + 1)))
    const t = (px + 1) / w * info.duration
    g.fillStyle = t >= start && t <= end ? '#a1a1aa' : '#2e2e35'
    g.fillRect(px, h / 2 - p * h * 0.42, 2, Math.max(p * h * 0.84, 1))
  }
  const d = x(info.beats[dropBeat.value])
  g.fillStyle = '#ff6a1a'; g.fillRect(d - 1, 0, 2, h)
  g.beginPath(); g.moveTo(d - 5, 0); g.lineTo(d + 5, 0); g.lineTo(d, 6); g.fill()
}
watch([songInfo, span, dropBeat], drawWave, { flush: 'post' })
onMounted(() => { drawWave(); addEventListener('resize', drawWave) })
onUnmounted(() => removeEventListener('resize', drawWave))
const dropAt = computed(() => songInfo.value?.beats[dropBeat.value] ?? 0)
const clickWave = (e: MouseEvent) => moveDrop(nearestBar(e.offsetX / wave.value!.clientWidth * songInfo.value.duration))
function keyWave(e: KeyboardEvent) {
  const step = ({ ArrowRight: 1, ArrowLeft: -1 } as any)[e.key], bars = songInfo.value.bars
  const next = step && bars[bars.indexOf(choice.drop ?? dropBeat.value) + step]
  if (next != null) { e.preventDefault(); moveDrop(next) }
}
</script>

<template>
  <section aria-label="Timeline" class="min-w-0 rounded-xl border border-default bg-muted px-5 pt-4 pb-5">
    <header class="mb-3 flex flex-wrap items-center gap-x-5 gap-y-1 font-mono text-[11px] tracking-wider text-muted uppercase">
      <span class="text-highlighted">Timeline</span>
      <span class="flex items-center gap-1.5"><i class="h-3 w-0.5 bg-primary" />Drop<span class="max-sm:hidden">&nbsp;· click the song to move it</span></span>
      <span class="flex items-center gap-1.5"><i class="h-3 w-[3px] rounded-full bg-primary" />Made from your clips</span>
      <span class="flex items-center gap-1.5"><i class="h-3 w-[3px] rounded-full bg-white/55" />Ordinary cut</span>
      <span class="flex items-center gap-1.5"><i class="size-2 rotate-45 rounded-[2px] bg-white" />Picked by you</span>
      <span class="flex items-center gap-1.5"><i class="h-2 w-px bg-white/70" />Kill</span>
      <span class="ml-auto tracking-normal normal-case tabular-nums">{{ plural(draft.shots.length, 'clip') }} · {{ clock(total) }}</span>
    </header>
    <canvas
      ref="wave" tabindex="0" role="slider" aria-label="Drop. Use the arrow keys to move it one bar."
      aria-valuemin="0" :aria-valuemax="Math.round(songInfo?.duration ?? 0)" :aria-valuenow="Math.round(dropAt)" :aria-valuetext="clock(dropAt)"
      class="block h-14 w-full cursor-pointer rounded-sm outline-offset-4 focus-visible:outline-2 focus-visible:outline-primary" @click="clickWave" @keydown="keyWave"
    />
    <div class="mt-3 overflow-x-auto pb-1">
      <div class="relative min-w-225 select-none">
        <!-- the ruler: drag along it to scrub -->
        <div
          ref="ruler" role="slider" tabindex="0" aria-label="Playhead. Arrow keys move one second, with Shift five."
          aria-valuemin="0" :aria-valuemax="Math.round(total)" :aria-valuenow="Math.round(time)" :aria-valuetext="clock(time)"
          class="relative h-6 cursor-ew-resize touch-none rounded-sm bg-white/[.04] transition-colors hover:bg-white/[.08] outline-offset-2 focus-visible:outline-2 focus-visible:outline-primary"
          @pointerdown="scrubStart" @pointermove="scrub" @pointerup="scrubEnd" @pointercancel="scrubEnd" @keydown="scrubKey"
        >
          <i
            v-for="t in ticks" :key="t" class="absolute bottom-1 w-px"
            :class="t % 5 ? 'h-1 bg-white/15' : 'h-2 bg-white/35'" :style="{ left: `${total ? t / total * 100 : 0}%` }"
          />
          <span
            v-for="t in ticks.filter(t => t % 10 === 0 && t < total - 3)" :key="'l' + t"
            class="absolute top-0.5 ps-1 font-mono text-[10px] leading-none text-muted tabular-nums" :style="{ left: `${t / total * 100}%` }"
          >{{ clock(t) }}</span>
        </div>
        <div ref="strip" role="listbox" aria-orientation="horizontal" aria-label="Clips in the video. Alt and an arrow key moves the focused clip." class="relative flex h-20 gap-px">
          <button
            v-for="x in shots" :key="x.s.id" :data-clip="x.s.id" role="option" :aria-selected="selected === x.s.id" :title="x.title"
            class="@container relative min-w-0 cursor-grab overflow-hidden rounded-md bg-accented bg-cover bg-center p-0 outline-offset-[-2px] transition-[filter,opacity] after:absolute after:inset-0 after:rounded-md after:ring-2 after:ring-inset hover:brightness-110 focus-visible:outline-2 focus-visible:outline-white"
            :class="[
              drag?.on && drag.from === x.i ? 'z-30 cursor-grabbing opacity-90 shadow-2xl shadow-black after:ring-white' : !drag?.on && selected === x.s.id ? 'after:ring-primary' : 'after:ring-transparent brightness-[.82]',
              drag?.on && drag.from !== x.i && 'opacity-60',
            ]"
            :style="{
              flex: `${x.length} 1 0`, backgroundImage: x.c.ready ? `url('${engineUrl(`/files/preview/${x.s.video ?? x.c.id}.jpg`)}')` : undefined,
              transform: drag?.on && drag.from === x.i ? `translate(${drag.dx}px, -6px) scale(1.04)` : undefined,
            }"
            @click="clickClip(x.i)" @keydown="onKey($event, x.i)"
            @pointerdown="grab($event, x.i)" @pointermove="pull" @pointerup="release" @pointercancel="drag = null"
          >
            <i v-for="m in x.marks" :key="m" class="absolute top-0 h-2.5 w-px bg-white/80" :style="{ left: `${m}%` }" />
            <span class="absolute inset-x-0 bottom-0 hidden overflow-hidden bg-linear-to-t from-black/85 to-transparent ps-1.5 pe-2 pt-3 pb-1 text-left font-mono text-[11px] leading-none font-medium whitespace-nowrap text-white @min-[2.25rem]:block">
              <b v-if="x.s.drop" class="me-1 text-primary">DROP</b><span :class="{ '@min-[4.25rem]:hidden': !x.s.drop }">{{ short(x.c) }}</span><span v-if="!x.s.drop" class="hidden @min-[4.25rem]:inline">{{ kills(x.c) }}</span>
            </span>
          </button>
          <!-- where a dragged clip lands -->
          <i v-if="drag?.on" class="pointer-events-none absolute -top-1 -bottom-1 z-40 w-[3px] -translate-x-1/2 rounded-full bg-primary shadow-[0_0_0_2px_var(--ui-bg-muted)]" :style="{ left: `${drag.line}px` }" />
        </div>
        <!-- a marker on every cut, to pick its transition -->
        <template v-if="!drag?.on">
          <button
            v-for="x in shots.slice(1)" :key="'seam' + x.s.id"
            class="group absolute top-6 z-10 flex h-20 w-3 -translate-x-1/2 cursor-pointer justify-center p-0 focus-visible:outline-2 focus-visible:outline-white"
            :style="{ left: `${x.at}%` }" :title="named(x.s.kind) + (x.mine ? ', chosen by you' : '')"
            :aria-label="`Transition into clip ${x.i + 1}: ${named(x.s.kind)}`" @click="toSeam(x.i)"
          >
            <i class="h-full w-[3px] rounded-full transition-[width] group-hover:w-[5px]" :class="x.s.steps ? 'bg-primary' : 'bg-white/55 shadow-[0_0_0_1px_rgba(0,0,0,.4)]'" />
            <i v-if="x.mine" class="absolute -top-1.5 size-2.5 rotate-45 rounded-[2px] bg-white" />
          </button>
        </template>
        <!-- the playhead, with its handle in the ruler -->
        <i
          class="pointer-events-none absolute top-3 bottom-0 z-20 w-0.5 -translate-x-1/2 bg-white shadow-[0_0_0_1px_rgba(0,0,0,.5)] before:absolute before:top-0 before:-left-1 before:h-3 before:w-2.5 before:rounded-[3px] before:bg-white"
          :style="{ left: `${total ? time / total * 100 : 0}%` }"
        />
      </div>
    </div>

    <UPopover
      v-model:open="menu" :reference="anchor" arrow
      :content="{ side: 'top', sideOffset: 10, collisionPadding: 12, onOpenAutoFocus: openFocus }"
      :ui="{ content: 'w-80 p-4' }"
    >
      <template #content>
        <div v-if="about" class="grid gap-3.5">
          <div>
            <p class="flex items-baseline justify-between gap-3 font-semibold text-highlighted">
              {{ about.title }}<span class="font-mono text-xs font-normal text-dimmed tabular-nums">{{ at + 1 }} / {{ draft.shots.length }}</span>
            </p>
            <p class="mt-0.5 text-sm text-muted">{{ about.meta }}</p>
          </div>
          <div v-if="!draft.shots[at]?.parent" class="flex gap-2">
            <UButton size="sm" :disabled="at === 0" icon="i-lucide-arrow-left" aria-label="Move earlier" @click="move(selected!, at - 1)" />
            <UButton size="sm" :disabled="at === draft.shots.length - 1" icon="i-lucide-arrow-right" aria-label="Move later" @click="move(selected!, at + 1)" />
            <UButton size="sm" icon="i-lucide-eye-off" class="ml-auto" @click="leaveOut(selected!)">Leave out</UButton>
          </div>
          <label v-if="into" class="grid gap-1.5 text-xs font-medium text-muted">Transition in
            <USelect
              id="transition" :model-value="into.wanted ?? 'auto'" :items="into.items" aria-label="Transition into this clip" class="w-full"
              @update:model-value="setCut(into.key, $event === 'auto' ? '' : $event)"
            />
          </label>
          <p v-if="into?.wanted && into.wanted !== into.s.kind" class="text-xs text-muted">
            {{ named(into.wanted) }} does not fit here once the clips are on the beat, so this is {{ named(into.s.kind) }}.
          </p>
          <div v-if="camera" class="grid grid-cols-2 gap-2">
            <label class="grid gap-1.5 text-xs font-medium text-muted">Camera
              <USelect :model-value="camera.shape" :items="camera.shapes" aria-label="How this clip is filmed" class="w-full" @update:model-value="setCam(camera.id, $event, camera.angle)" />
            </label>
            <label v-if="camera.shape !== 'pov'" class="grid gap-1.5 text-xs font-medium text-muted">Angle
              <USelect :model-value="camera.angle" :items="camera.angles" aria-label="Where the gun cam is" class="w-full" @update:model-value="setCam(camera.id, camera.shape, $event)" />
            </label>
          </div>
          <p v-if="camera?.auto" class="text-xs text-muted">The drop clip gets the gun cam automatically. Switch it off under Look.</p>
          <p v-if="camera?.waiting" class="text-xs text-muted">The gun cam is recorded with your next recording. Until then this plays in first person.</p>
          <USwitch
            v-if="emphasis" :model-value="emphasis.on" size="sm" label="Big kill messages"
            :description="`Your killfeed shows large below the crosshair after each kill${emphasis.auto ? ', on by itself for smoke kills and wallbangs' : ''}. For kills that are hard to see.`"
            @update:model-value="setEmphasis(emphasis.id, $event)"
          />
        </div>
      </template>
    </UPopover>

    <div class="mt-4 flex min-h-10 flex-wrap items-center gap-2.5 border-t border-default pt-4">
      <span class="mr-auto text-sm text-muted">Drag the ruler to scrub. Click a clip for its options, or drag it to reorder.</span>
      <UButton v-if="Object.keys(choice.cuts).length" variant="ghost" icon="i-lucide-rotate-ccw" @click="choice.cuts = {}; plan()">Reset transitions</UButton>
      <USelect
        v-if="spares.length" v-model="spare" :items="spares" :placeholder="`Add one of ${plural(spares.length, 'spare clip')}`"
        aria-label="Add a spare clip" class="w-72" @update:model-value="addPicked"
      />
    </div>
  </section>
</template>
