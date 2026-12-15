// The signature as a WebGL2 sticker (DESIGN.md, The signature): the same outlined letters as the SVG, made into maps
// once (the die-cut paper, the black outline, the gold, a normal map with the bevel, brushed grain and one fingerprint),
// on a fine mesh. Resting the pointer on it lifts the top-right corner; dragging peels it as far as you pull, round a
// small curl, and letting go springs it back. The key light follows the pointer. It draws only while something moves.
import { SIGNATURE_PATH } from './signature'

const VIEW = { x: 20, y: 50, w: 272, h: 150 }   // SIGNATURE_VIEW: the sticker's box on the page
const BOX = { x: 6, y: 36, w: 300, h: 178 }     // the canvas and the maps: the box and 14 units round it, for the shadow
const PX = 2                                    // map pixels a unit: twice the screen's, at 136px wide and 2x
const TW = BOX.w * PX, TH = BOX.h * PX
const HOVER = 24                                // how far the fold comes in while the pointer rests on it, in units
const REACH = 150                               // how far the corner can be pulled

type Maps = { maps: Uint8Array, normals: Uint8Array, corner: [number, number], gold: [number, number] }
let made: Maps | undefined  // made once, for every sticker on the page

// --- The maps

function layer(g: CanvasRenderingContext2D, path: Path2D, stroke: number, tilt = true) {
  g.setTransform(1, 0, 0, 1, 0, 0)
  g.clearRect(0, 0, TW, TH)
  g.setTransform(PX, 0, 0, PX, -BOX.x * PX, -BOX.y * PX)
  if (tilt) { g.translate(210, 110); g.rotate(-6 * Math.PI / 180); g.translate(-210, -110) }  // rotate(-6 210 110)
  g.lineJoin = 'round'
  g.lineCap = 'round'
  g.lineWidth = stroke
  g.fillStyle = g.strokeStyle = '#fff'
  g.fill(path)
  if (stroke) g.stroke(path)
  const d = g.getImageData(0, 0, TW, TH).data, out = new Float32Array(TW * TH)
  for (let i = 0; i < out.length; i++) out[i] = d[i * 4 + 3]! / 255
  return out
}

/** A running mean along `lines` lines of `n` samples, `step` apart, the lines `stride` apart. */
function box(src: Float32Array, dst: Float32Array, n: number, lines: number, r: number, step: number, stride: number) {
  const k = 1 / (2 * r + 1)
  for (let l = 0; l < lines; l++) {
    const o = l * stride
    let sum = 0
    for (let i = 0; i <= r && i < n; i++) sum += src[o + i * step]!
    for (let i = 0; i < n; i++) {
      dst[o + i * step] = sum * k
      if (i + r + 1 < n) sum += src[o + (i + r + 1) * step]!
      if (i - r >= 0) sum -= src[o + (i - r) * step]!
    }
  }
}

/** A gaussian blur of `sigma` map pixels, as three box blurs. */
function blur(src: Float32Array, sigma: number) {
  const r = Math.max(1, Math.round((Math.sqrt(4 * sigma * sigma + 1) - 1) / 2))
  const a = Float32Array.from(src), b = new Float32Array(src.length)
  for (let pass = 0; pass < 3; pass++) {
    box(a, b, TW, TH, r, 1, TW)
    box(b, a, TH, TW, r, TW, 1)
  }
  return a
}

function hash(x: number, y: number) {
  let h = (Math.imul(x, 374761393) + Math.imul(y, 668265263)) | 0
  h = Math.imul(h ^ (h >>> 13), 1274126177)
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296
}
function noise(x: number, y: number) {
  const ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy)
  const a = hash(ix, iy), b = hash(ix + 1, iy), c = hash(ix, iy + 1), d = hash(ix + 1, iy + 1)
  return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy
}

function make(): Maps {
  const canvas = document.createElement('canvas')
  canvas.width = TW
  canvas.height = TH
  const g = canvas.getContext('2d', { willReadFrequently: true })!
  const path = new Path2D(SIGNATURE_PATH)
  // the three layers of the SVG: the paper edge, the black outline and the gold, each round the same path. The gold is a
  // little narrower than the SVG's 3.5: here its bevel catches the light right to the edge, where the SVG's goes dark.
  const paper = layer(g, path, 17.5), ink = layer(g, path, 8.3), gold = layer(g, path, 2.4)
  // the gold gradient runs down the letters as drawn, before the tilt
  const upright = layer(g, path, 0, false)
  let top = TH, bottom = 0
  for (let j = 0; j < TH; j++) for (let i = 0; i < TW; i += 2) if (upright[j * TW + i]! > .5) { top = Math.min(top, j); bottom = Math.max(bottom, j); break }
  // the corner that lifts: the paper furthest to the top right
  let corner: [number, number] = [0, 0], most = -Infinity
  for (let j = 0; j < TH; j++) for (let i = 0; i < TW; i++) {
    if (paper[j * TW + i]! > .5 && i - j > most) { most = i - j; corner = [BOX.x + (i + .5) / PX, BOX.y + (j + .5) / PX] }
  }
  // height: a bevel from each layer's edges (the gold most), brushed grain and the fingerprint's ridges, on the gold
  const edges = new Float32Array(TW * TH)
  for (let i = 0; i < edges.length; i++) edges[i] = gold[i]! + .35 * ink[i]! + .12 * paper[i]!
  const bevel = blur(edges, 1.4 * PX), shadow = blur(paper, 3 * PX)
  const height = bevel, print = new Float32Array(TW * TH)
  const turn = 25 * Math.PI / 180, cos = Math.cos(turn), sin = Math.sin(turn)
  for (let j = 0; j < TH; j++) for (let i = 0; i < TW; i++) {
    const k = j * TW + i, on = gold[k]!
    if (!on) continue  // grain and the print are on the gold only
    const x = BOX.x + (i + .5) / PX, y = BOX.y + (j + .5) / PX
    const grain = .67 * noise(x * 1.2, y * .06) + .33 * noise(x * 2.4 + 17, y * .12)
    // one fingerprint on the C and S: whorled ridges 2.2 units apart, fading out with a broken edge
    const qx = x - 250, qy = y - 110
    if (qx * qx + qy * qy < 1600) {
      const rx = qx * cos + qy * sin, ry = (qy * cos - qx * sin) * .78
      const dist = Math.hypot(rx, ry) + 3 * noise(x * .12, y * .12)
      const reach = Math.min(Math.max((24 - dist - 6 * noise(x * .3 + 5, y * .3)) / 10, 0), 1)
      print[k] = on * reach * (.5 + .5 * Math.cos(2 * Math.PI * dist / 2.2))
    }
    height[k]! += on * (.12 * grain + .06 * print[k]!)
  }
  const maps = new Uint8Array(TW * TH * 4), normals = new Uint8Array(TW * TH * 4)
  const K = 2.5 * PX / 2  // the bevel's steepness, from map pixels to units
  for (let j = 0; j < TH; j++) for (let i = 0; i < TW; i++) {
    const k = j * TW + i, o = k * 4
    const dx = (height[j * TW + Math.min(i + 1, TW - 1)]! - height[j * TW + Math.max(i - 1, 0)]!) * K
    const dy = (height[Math.min(j + 1, TH - 1) * TW + i]! - height[Math.max(j - 1, 0) * TW + i]!) * K
    const l = Math.sqrt(dx * dx + dy * dy + 1)
    maps[o] = paper[k]! * 255
    maps[o + 1] = ink[k]! * 255
    maps[o + 2] = gold[k]! * 255
    maps[o + 3] = print[k]! * 255
    normals[o] = (-dx / l * .5 + .5) * 255
    normals[o + 1] = (-dy / l * .5 + .5) * 255
    normals[o + 2] = shadow[k]! * 255
    normals[o + 3] = 255
  }
  return { maps, normals, corner, gold: [BOX.y + top / PX, (bottom - top + 1) / PX] }
}

// --- The scene

const VERTEX = `#version 300 es
in vec2 aPos;           // on the flat sheet, in the signature's units (y down)
uniform vec4 uBox;      // the canvas and the maps, in those units
uniform vec2 uCorner;   // the corner that lifts
uniform vec2 uDir;      // from the corner inwards, square to the fold
uniform float uFold;    // how far in the fold is
uniform float uRadius;  // the curl's radius
uniform int uPass;      // 0: the shadow on the page, 1: the sheet still flat, 2: what is lifted
out vec2 vUv;
out vec3 vPos;          // where it is now, z towards the viewer
out float vTurn;        // how far it has turned over: 0 to pi
const float PI = 3.14159265;
void main() {
  vec3 p = vec3(aPos, 0.);
  float s = dot(aPos - uCorner, uDir), d = uFold - s, turn = 0.;
  if (uFold > 0. && d > 0.) {  // past the fold: round the curl, then flat again over the sheet, face down
    float arc = PI * uRadius;
    turn = min(d / uRadius, PI);
    p.xy += uDir * ((d < arc ? uFold - uRadius * sin(turn) : uFold + d - arc) - s);
    p.z = d < arc ? uRadius * (1. - cos(turn)) : 2. * uRadius;
  }
  vUv = (aPos - uBox.xy) / uBox.zw;
  vPos = p;
  vTurn = turn;
  if (uPass == 0) p.xy += vec2(0., 3.) + vec2(-.35, .8) * p.z;  // lit from above: the higher, the further down
  vec2 c = (p.xy - uBox.xy) / uBox.zw;
  gl_Position = vec4(c.x * 2. - 1., 1. - c.y * 2., -p.z / 64., 1.);
}`

const FRAGMENT = `#version 300 es
precision highp float;
precision highp int;
uniform sampler2D uMaps;     // paper, outline, gold, fingerprint
uniform sampler2D uNormals;  // the normal's x and y, the paper blurred (for shadows)
uniform vec4 uBox;
uniform vec2 uCorner, uDir, uGold;  // uGold: the letters' top and height, upright
uniform float uFold, uRadius;
uniform vec3 uLight;
uniform int uPass;
in vec2 vUv;
in vec3 vPos;
in float vTurn;
out vec4 outColor;
const float PI = 3.14159265;
const vec3 ROOM = vec3(-.369, -.527, .766);  // the room's light, from the top left
const vec3 LAMP = vec3(1., .957, .8);         // the key light, warm, where the pointer is
const vec3 PAPER = vec3(.925, .898, .839), BACK = vec3(.851, .820, .753), INK = vec3(.039, .035, .031);
vec3 goldAt(float t) {  // the SVG's gradient, down the letters
  vec3 a = vec3(.965, .890, .651), b = vec3(.851, .698, .357), c = vec3(.612, .443, .153), d = vec3(.910, .788, .467), e = vec3(.651, .478, .173);
  return t < .35 ? mix(a, b, t / .35) : t < .55 ? mix(b, c, (t - .35) / .2) : t < .78 ? mix(c, d, (t - .55) / .23) : mix(d, e, (t - .78) / .22);
}
void main() {
  vec4 m = texture(uMaps, vUv), n = texture(uNormals, vUv);
  if (uPass == 0) { outColor = vec4(0., 0., 0., n.b * .6 / (1. + vPos.z * .15)); return; }
  bool lifted = vPos.z > 1e-3;
  if ((uPass == 2) != lifted || m.r < .004) discard;
  vec2 at = uBox.xy + vUv * uBox.zw, perp = vec2(-uDir.y, uDir.x);
  float c = cos(vTurn), s = sin(vTurn);
  vec3 rgb, H = normalize(normalize(uLight - vPos) + vec3(0., 0., 1.));
  if (c < 0.) {  // turned over: the back of the paper, darker into the curl and at its cut edge, with a little sheen
    vec3 B = -vec3(uDir * s, c);
    float past = uFold - dot(at - uCorner, uDir) - PI * uRadius, far = smoothstep(0., 40., past);
    rgb = BACK * (.66 + .22 * max(dot(B, ROOM), 0.) / ROOM.z + .12 * far) * mix(.8, 1., smoothstep(.25, .85, n.b))
      + LAMP * .1 * pow(max(dot(B, H), 0.), 24.);
  } else {
    // the map's normal, turned with the curl
    vec3 f = vec3(n.rg * 2. - 1., 0.);
    f.z = sqrt(max(1. - dot(f.xy, f.xy), 0.));
    float along = dot(f.xy, uDir);
    vec3 N = normalize(vec3(uDir * (along * c + f.z * s) + perp * dot(f.xy, perp), f.z * c - along * s));
    float lit = max(dot(N, ROOM), 0.), ndh = max(dot(N, H), 0.), print = m.a;
    float up = (at.x - 210.) * .1045 + (at.y - 110.) * .9945 + 110.;  // y before the tilt
    vec3 gold = goldAt(clamp((up - uGold.x) / uGold.y, 0., 1.)) * lit * 1.26
      + LAMP * mix(1.1, .45, print) * pow(ndh, mix(18., 6., print));
    vec3 ink = INK * (.5 + .5 * lit / ROOM.z) + LAMP * .16 * pow(ndh, 40.);
    vec3 paper = PAPER * (.86 + .14 * lit / ROOM.z) + LAMP * .04 * pow(ndh, 8.);
    rgb = mix(mix(paper, ink, m.g), gold, m.b);
    if (!lifted && uFold > 0.) {  // the shadow of the folded flap, a little further in than the flap
      float here = dot(at - uCorner, uDir), from = 2. * uFold - (here - 1.4 * uRadius) - PI * uRadius;
      if (here > uFold - uRadius && from > 0. && from < uFold) {
        vec2 flap = at + uDir * (from - here);
        rgb *= 1. - .55 * texture(uNormals, (flap - uBox.xy) / uBox.zw).b;
      }
    }
  }
  outColor = vec4(rgb * m.r, m.r);
}`

type Vec = [number, number]

export class Sticker {
  private gl: WebGL2RenderingContext
  private program: WebGLProgram
  private where: Record<string, WebGLUniformLocation | null> = {}
  private count: number
  private maps: Maps
  private rest: Vec = [-Math.SQRT1_2, Math.SQRT1_2]  // the way the corner lifts by itself: in, at 45°
  private q: Vec       // where the corner is pulled to; the fold is half way, square to it
  private v: Vec = [0, 0]
  private light = [150, 20]
  private pointer: Vec = [150, 20]
  private over = false
  private grab: { from: Vec, q: Vec, id: number } | null = null
  private frame = 0
  private last = 0

  /** host: the element the pointer is on, the sticker's box; width: its width in CSS pixels. */
  constructor(private host: HTMLElement, private canvas: HTMLCanvasElement, width: number, lost: () => void) {
    const gl = canvas.getContext('webgl2', { antialias: true, premultipliedAlpha: true })
    if (!gl) throw new Error('No WebGL2')
    this.gl = gl
    this.maps = made ??= make()  // about 60 to 110ms, once
    this.q = [...this.maps.corner]
    const k = width / VIEW.w, ratio = Math.min(devicePixelRatio || 1, 2)
    Object.assign(canvas.style, {
      position: 'absolute', left: `${(BOX.x - VIEW.x) * k}px`, top: `${(BOX.y - VIEW.y) * k}px`,
      width: `${BOX.w * k}px`, height: `${BOX.h * k}px`, pointerEvents: 'none',
    })
    canvas.width = Math.round(BOX.w * k * ratio)
    canvas.height = Math.round(BOX.h * k * ratio)
    canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.dispose(); lost() })

    const shader = (type: number, source: string) => {
      const s = gl.createShader(type)!
      gl.shaderSource(s, source)
      gl.compileShader(s)
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) ?? 'shader')
      return s
    }
    const p = this.program = gl.createProgram()
    gl.attachShader(p, shader(gl.VERTEX_SHADER, VERTEX))
    gl.attachShader(p, shader(gl.FRAGMENT_SHADER, FRAGMENT))
    gl.linkProgram(p)
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) ?? 'program')
    gl.useProgram(p)
    for (const name of ['uBox', 'uCorner', 'uDir', 'uFold', 'uRadius', 'uPass', 'uMaps', 'uNormals', 'uGold', 'uLight']) this.where[name] = gl.getUniformLocation(p, name)

    // a mesh over the maps, two units a square: fine enough to curl round a radius of a few units
    const nx = BOX.w / 2, ny = BOX.h / 2, points = new Float32Array((nx + 1) * (ny + 1) * 2), index = new Uint16Array(nx * ny * 6)
    for (let j = 0, o = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) { points[o++] = BOX.x + i * 2; points[o++] = BOX.y + j * 2 }
    for (let j = 0, o = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const a = j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1
      index.set([a, c, b, b, c, d], o)
      o += 6
    }
    this.count = index.length
    gl.bindVertexArray(gl.createVertexArray())
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer())
    gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW)
    const at = gl.getAttribLocation(p, 'aPos')
    gl.enableVertexAttribArray(at)
    gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0)
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer())
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW)

    const texture = (unit: number, data: Uint8Array) => {
      gl.activeTexture(gl.TEXTURE0 + unit)
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture())
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, TW, TH, 0, gl.RGBA, gl.UNSIGNED_BYTE, data)
      gl.generateMipmap(gl.TEXTURE_2D)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
    }
    texture(0, this.maps.maps)
    texture(1, this.maps.normals)
    gl.uniform1i(this.where.uMaps!, 0)
    gl.uniform1i(this.where.uNormals!, 1)
    gl.uniform4f(this.where.uBox!, BOX.x, BOX.y, BOX.w, BOX.h)
    gl.uniform2f(this.where.uCorner!, ...this.maps.corner)
    gl.uniform2f(this.where.uGold!, ...this.maps.gold)
    gl.viewport(0, 0, canvas.width, canvas.height)
    gl.enable(gl.BLEND)
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
    gl.depthFunc(gl.LESS)

    host.addEventListener('pointerenter', this.enter)
    host.addEventListener('pointermove', this.move)
    host.addEventListener('pointerleave', this.leave)
    host.addEventListener('pointerdown', this.down)
    host.addEventListener('pointerup', this.up)
    host.addEventListener('pointercancel', this.up)
    this.draw()
  }

  dispose() {
    cancelAnimationFrame(this.frame)
    for (const [name, fn] of [['pointerenter', this.enter], ['pointermove', this.move], ['pointerleave', this.leave],
      ['pointerdown', this.down], ['pointerup', this.up], ['pointercancel', this.up]] as const) this.host.removeEventListener(name, fn)
    this.gl.getExtension('WEBGL_lose_context')?.loseContext()
  }

  // --- The pointer, in the signature's units
  private units(e: PointerEvent): Vec {
    const r = this.host.getBoundingClientRect()
    return [VIEW.x + (e.clientX - r.left) / r.width * VIEW.w, VIEW.y + (e.clientY - r.top) / r.height * VIEW.h]
  }

  private enter = (e: PointerEvent) => { this.over = true; this.move(e) }
  private leave = () => { this.over = false; this.kick() }
  private move = (e: PointerEvent) => {
    this.pointer = this.units(e)
    this.kick()
  }

  private down = (e: PointerEvent) => {
    if (e.button !== 0) return
    e.preventDefault()  // no text selection while peeling
    this.host.setPointerCapture(e.pointerId)
    this.grab = { from: this.units(e), q: [...this.q], id: e.pointerId }
    this.host.style.cursor = 'grabbing'
  }

  private up = (e: PointerEvent) => {
    if (!this.grab) return
    if (this.host.hasPointerCapture(this.grab.id)) this.host.releasePointerCapture(this.grab.id)
    this.grab = null
    this.host.style.cursor = ''
    const r = this.host.getBoundingClientRect()
    this.over = e.type === 'pointerup' && e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom
    this.kick()
  }

  /** Where the corner is going: where it is dragged, lifted a little under the pointer, or down. */
  private target(): Vec {
    const [cx, cy] = this.maps.corner
    if (this.grab) {
      // the corner moves with the pointer, inwards only and not further than REACH
      let x = Math.min(this.grab.q[0] + this.pointer[0] - this.grab.from[0], cx)
      let y = Math.max(this.grab.q[1] + this.pointer[1] - this.grab.from[1], cy)
      const l = Math.hypot(x - cx, y - cy)
      if (l > REACH) { x = cx + (x - cx) * REACH / l; y = cy + (y - cy) * REACH / l }
      return [x, y]
    }
    return this.over ? [cx + this.rest[0] * 2 * HOVER, cy + this.rest[1] * 2 * HOVER] : [cx, cy]
  }

  private kick() {
    if (!this.frame) { this.last = performance.now(); this.frame = requestAnimationFrame(this.step) }
  }

  private step = (now: number) => {
    const dt = Math.min((now - this.last) / 1000, 1 / 20)
    this.last = now
    // a critically damped spring: quick to follow a drag, softer back
    const goal = this.target(), w = this.grab ? 30 : 13
    for (let n = 0; n < 4; n++) {
      const h = dt / 4
      for (const i of [0, 1]) {
        this.v[i]! += (w * w * (goal[i]! - this.q[i]!) - 2 * w * this.v[i]!) * h
        this.q[i]! += this.v[i]! * h
      }
    }
    const lightGoal = this.over || this.grab ? [this.pointer[0], this.pointer[1]] : [150, 20], f = 1 - Math.exp(-dt * 12)
    for (const i of [0, 1]) this.light[i]! += (lightGoal[i]! - this.light[i]!) * f
    this.draw()
    const still = Math.hypot(goal[0] - this.q[0], goal[1] - this.q[1]) < .02 && Math.hypot(...this.v) < .05
      && Math.hypot(lightGoal[0]! - this.light[0]!, lightGoal[1]! - this.light[1]!) < .1
    this.frame = still && !this.grab ? 0 : requestAnimationFrame(this.step)
  }

  private draw() {
    const gl = this.gl, [cx, cy] = this.maps.corner
    const ox = this.q[0] - cx, oy = this.q[1] - cy, length = Math.hypot(ox, oy), fold = length / 2
    // the fold is square to the pull; near the corner it keeps to 45°, so the sheet lies flat when it is down
    const pull = smooth(fold / 8), raw: Vec = length > 1e-4 ? [ox / length, oy / length] : this.rest
    let dx = this.rest[0] + (raw[0] - this.rest[0]) * pull, dy = this.rest[1] + (raw[1] - this.rest[1]) * pull
    const l = Math.hypot(dx, dy)
    dx /= l
    dy /= l
    gl.uniform2f(this.where.uDir!, dx, dy)
    gl.uniform1f(this.where.uFold!, fold > .01 ? fold : 0)
    gl.uniform1f(this.where.uRadius!, Math.min(Math.max(fold * .3, .5), 4.5))
    gl.uniform3f(this.where.uLight!, this.light[0]!, this.light[1]!, 90)
    gl.clearColor(0, 0, 0, 0)
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)
    for (const pass of [0, 1, 2]) {
      if (pass === 2 && fold <= .01) break
      if (pass === 2) gl.enable(gl.DEPTH_TEST)
      else gl.disable(gl.DEPTH_TEST)
      gl.uniform1i(this.where.uPass!, pass)
      gl.drawElements(gl.TRIANGLES, this.count, gl.UNSIGNED_SHORT, 0)
    }
  }
}

const smooth = (t: number) => { const x = Math.min(Math.max(t, 0), 1); return x * x * (3 - 2 * x) }
