<script setup lang="ts">
// The MontCS signature, a gold sticker (DESIGN.md, The signature): Kristi signed with a heavy pen, gold over a black
// outline on a die-cut paper edge, a faint fingerprint, a light that follows the pointer, and a corner that lifts.
// The outline and the edge are strokes round the same path, so the weight is the same at every size.
// With WebGL2 it is a little 3D scene (utils/sticker.ts) whose corner can be dragged and peeled; without, or with
// reduced motion, this SVG, whose corner lifts on hover (still, with reduced motion).
import { SIGNATURE_PATH, SIGNATURE_VIEW } from '~/utils/signature'
import { Sticker } from '~/utils/sticker'

const props = withDefaults(defineProps<{ width?: number, label?: string }>(), { width: 136, label: 'MontCS' })
const id = useId().replace(/[^\w-]/g, '-')  // the ids are referenced from url(#…)
const height = computed(() => Math.round(props.width * 150 / 272))
const light = ref({ x: 150, y: 20 })  // in the viewBox's units, a little above the surface
const still = import.meta.client && matchMedia('(prefers-reduced-motion: reduce)').matches
function move(e: PointerEvent) {
  if (still) return
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect()
  light.value = { x: 20 + (e.clientX - r.left) / r.width * 272, y: 10 + (e.clientY - r.top) / r.height * 150 }
}
const rest = () => { light.value = { x: 150, y: 20 } }

const host = useTemplateRef<HTMLElement>('host'), canvas = useTemplateRef<HTMLCanvasElement>('canvas')
const live = ref(false)  // the WebGL sticker is drawing
let sticker: Sticker | undefined
let gone = false
onMounted(() => {
  if (still) return
  // the SVG shows first; the sticker's maps are made once the page has settled, and it takes the SVG's place
  const later = window.requestIdleCallback ?? ((f: () => void) => setTimeout(f, 300))
  later(() => {
    if (gone) return
    try {
      sticker = new Sticker(host.value!, canvas.value!, props.width, () => { live.value = false })
      live.value = true
    } catch (e) { console.warn('The signature is the SVG one:', e) }  // no WebGL2: the SVG stays
  })
})
onBeforeUnmount(() => { gone = true; sticker?.dispose() })
const prints = Array.from({ length: 10 }, (_, i) => ({ rx: 8 + i * 3.75, ry: 11 + i * 5 }))
const tilt = 'rotate(-6 210 110)'
</script>

<template>
  <span
    ref="host" :class="live ? 'sticker' : 'peel'" :role="label ? 'img' : undefined" :aria-label="label || undefined"
    :style="{ width: `${width}px`, height: `${height}px`, '--w': width }" @pointermove="live || move($event)" @pointerleave="live || rest()"
  >
    <canvas v-show="live" ref="canvas" aria-hidden="true" />
    <span v-if="!live" class="peel-front">
      <svg aria-hidden="true" :viewBox="SIGNATURE_VIEW">
        <defs>
          <path :id="`${id}-p`" :d="SIGNATURE_PATH" />
          <linearGradient :id="`${id}-g`" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="#f6e3a6" /><stop offset=".35" stop-color="#d9b25b" /><stop offset=".55" stop-color="#9c7127" />
            <stop offset=".78" stop-color="#e8c977" /><stop offset="1" stop-color="#a67a2c" />
          </linearGradient>
          <!-- the gold's light: a bevel from the stroke edges and brushed grain, lit by a light that follows the pointer -->
          <filter :id="`${id}-f`" x="-5%" y="-10%" width="110%" height="120%" color-interpolation-filters="sRGB">
            <feTurbulence type="fractalNoise" baseFrequency="1.2 0.06" numOctaves="2" seed="4" result="grain" />
            <feGaussianBlur in="SourceAlpha" stdDeviation="1.4" result="soft" />
            <feComposite in="grain" in2="soft" operator="arithmetic" k2="0.18" k3="1" result="bump" />
            <feSpecularLighting in="bump" surfaceScale="2.6" specularConstant="1.2" specularExponent="18" lighting-color="#fff4cc" result="spec">
              <fePointLight :x="light.x" :y="light.y" z="90" />
            </feSpecularLighting>
            <feComposite in="spec" in2="SourceAlpha" operator="in" result="specIn" />
            <feDiffuseLighting in="bump" surfaceScale="2.6" diffuseConstant="1.05" lighting-color="#fff" result="diff">
              <feDistantLight azimuth="235" elevation="50" />
            </feDiffuseLighting>
            <feComposite in="SourceGraphic" in2="diff" operator="arithmetic" k1="1.2" result="lit" />
            <feComposite in="specIn" in2="lit" operator="arithmetic" k2=".9" k3="1" result="metal" />
            <feComposite in="metal" in2="SourceAlpha" operator="in" />
          </filter>
          <filter :id="`${id}-l`" x="-10%" y="-20%" width="120%" height="140%"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#000" flood-opacity=".6" /></filter>
          <filter :id="`${id}-w`"><feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2" seed="9" result="n" /><feDisplacementMap in="SourceGraphic" in2="n" scale="9" /></filter>
          <clipPath :id="`${id}-c`"><use :href="`#${id}-p`" :transform="tilt" /></clipPath>
        </defs>
        <g :transform="tilt" stroke-linejoin="round" stroke-linecap="round">
          <use :href="`#${id}-p`" fill="#ece5d6" stroke="#ece5d6" stroke-width="17.5" :filter="`url(#${id}-l)`" />
          <use :href="`#${id}-p`" fill="#0a0908" stroke="#0a0908" stroke-width="8.3" />
          <use :href="`#${id}-p`" :fill="`url(#${id}-g)`" :stroke="`url(#${id}-g)`" stroke-width="3.5" :filter="`url(#${id}-f)`" />
        </g>
        <!-- one faint fingerprint on the C and S -->
        <g :clip-path="`url(#${id}-c)`" opacity=".55" style="mix-blend-mode: overlay">
          <g :filter="`url(#${id}-w)`" fill="none" stroke="#fff" stroke-width="1.4">
            <ellipse v-for="(e, i) in prints" :key="i" cx="250" cy="110" :rx="e.rx" :ry="e.ry" />
          </g>
        </g>
      </svg>
    </span>
    <span v-if="!live" class="peel-back" aria-hidden="true">
      <svg :viewBox="SIGNATURE_VIEW">
        <path :d="SIGNATURE_PATH" :transform="tilt" fill="#d9d1c0" stroke="#d9d1c0" stroke-width="17.5" stroke-linejoin="round" stroke-linecap="round" />
      </svg>
    </span>
  </span>
</template>
