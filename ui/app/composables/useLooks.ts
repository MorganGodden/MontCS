// The looks a video can have (DESIGN.md, Looks): MontCS's two, as the engine reports them (state.looks), and the
// person's own with the default look, which the engine keeps with their library (data/looks.json: GET and PUT
// /looks), so they last as long as their clips and videos do. A change shows at once and is kept a moment later. The
// setup window keeps its choice on Finish; the main window then reads them again (takeDefaults).
import { BUILT_IN, RESERVED_SAYS, isReserved, plainName, readShared, type Look } from '~/utils/looks'

/** The person's own looks, by id. */
const mine = ref<Record<string, Look>>({})
/** The look a video gets unless one is picked for it: one of MontCS's by name, or the id of one of the person's own. */
const defaultId = ref('velocity')

const copyOf = (look: Look): Look => JSON.parse(JSON.stringify(look))
const read = (key: string, fallback: any) => {
  try { return JSON.parse(localStorage.getItem(key) ?? 'null') ?? fallback } catch { return fallback }
}
const put = (kept: { looks: Record<string, Look>, default: string }) =>
  useMontage().api('/looks', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(kept) })
function take(kept: { looks: Record<string, Look>, default: string | null }) {
  mine.value = kept.looks
  defaultId.value = kept.default ?? 'velocity'
}

/** Reads them from the engine. Looks the page kept itself, before the engine kept them, move there the first time. */
export async function loadLooks() {
  const got = await useMontage().api('/looks')
  if (got.kept) return take(got)
  // Before: the page's own storage, where a name could be one of MontCS's, or another look's.
  const before: Record<string, Look> = read('looks', {}), names = new Set<string>()
  for (const look of Object.values(before)) {
    let name = isReserved(look.name) ? `${look.name} (yours)` : look.name
    for (let n = 2; names.has(plainName(name)); n++) name = `${look.name} ${n}`
    names.add(plainName(name))
    look.name = name
  }
  const first = localStorage.getItem('defaultLook') ?? read('look', {}).style ?? 'velocity'
  const kept = { looks: before, default: first in before || (BUILT_IN as readonly string[]).includes(first) ? first : 'velocity' }
  try {
    take(await put(kept))
    localStorage.removeItem('looks')
    localStorage.removeItem('defaultLook')
  } catch { take(kept) }  // kept next time
}

let soon: ReturnType<typeof setTimeout> | undefined
let keeping: Promise<boolean> = Promise.resolve(true)
async function keep() {
  let kept = false
  await useMontage().act(async () => {  // a failure is said in a toast
    try {
      await put({ looks: mine.value, default: defaultId.value })
      kept = true
    } catch (e) {
      await loadLooks().catch(() => {})  // back to what is kept
      throw e
    }
  })
  return kept
}
/** Keeps them a moment after the last change: a slider sends many. */
function persist() {
  clearTimeout(soon)
  soon = setTimeout(() => { soon = undefined; keeping = keep() }, 300)
}
/** Keeps any change not kept yet, now; whether they are kept. */
export async function flushLooks() {
  if (soon) { clearTimeout(soon); soon = undefined; keeping = keep() }
  return keeping
}

/** What the engine is asked for: one of MontCS's looks by name (style), or one of the person's own, whole (look). */
export function lookRequest(id: string, builtIn: Record<string, Look>) {
  if (mine.value[id] && !builtIn[id]) return { style: null, look: mine.value[id] }
  return { style: builtIn[id] ? id : 'velocity', look: null }
}

let made: ReturnType<typeof looksOf> | null = null
/** The looks, made once: the main page asks for them on every plan. */
export function useLooks() {
  return made ??= effectScope(true).run(looksOf)!  // detached: it outlives the component that first asked
}

function looksOf() {
  const { state } = useMontage()
  const builtIn = computed<Record<string, Look>>(() => state.value?.looks ?? {})
  const all = computed(() => [
    ...BUILT_IN.filter(id => builtIn.value[id]).map(id => ({ id: id as string, look: builtIn.value[id]!, own: false })),
    ...Object.entries(mine.value).map(([id, look]) => ({ id, look, own: true })),
  ])
  const get = (id: string | null | undefined): Look | undefined => id ? builtIn.value[id] ?? mine.value[id] : undefined
  /** The default look, or Velocity if that one was deleted meanwhile. */
  const fallback = computed(() => get(defaultId.value) || !state.value ? defaultId.value : 'velocity')

  /** Why a look of one's own cannot have a name, or ''. Names are its own: not MontCS's, and not another look's,
   * in any case or spacing. except: the look being renamed. */
  function nameSays(name: string, except?: string | null) {
    if (!plainName(name)) return 'Give your look a name.'
    if (isReserved(name, builtIn.value)) return RESERVED_SAYS
    const twin = Object.entries(mine.value).find(([id, l]) => id !== except && plainName(l.name) === plainName(name))
    return twin ? `You have a look called ${twin[1].name} already. Give this one another name.` : ''
  }
  /** A name no look has yet: the one asked for, or it numbered ("My look 2"). */
  function freeName(name: string) {
    const base = isReserved(name, builtIn.value) ? `${name} (yours)` : name
    let free = base
    for (let n = 2; nameSays(free); n++) free = `${base} ${n}`
    return free
  }

  /** Keeps a look of the person's own. MontCS's own looks, and their names, are never theirs to keep. */
  function save(id: string, look: Look) {
    if (builtIn.value[id]) throw new Error('Velocity and Cinematic cannot be changed. Duplicate one to make it yours.')
    const says = nameSays(look.name, id)
    if (says) throw new Error(says)
    mine.value = { ...mine.value, [id]: look }
    persist()
  }
  /** A new look of the person's own, under a name no look has yet; its id. */
  function add(look: Look) {
    const id = `own-${Date.now().toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`
    save(id, { ...copyOf(look), name: freeName(look.name) })
    return id
  }
  /** A copy of a look, as one of the person's own; its id. MontCS's own looks are never changed, only copied. */
  const copy = (id: string) => {
    const from = get(id) ?? builtIn.value.velocity!
    return add({ ...from, name: builtIn.value[id] ? 'My look' : `${from.name} copy` })
  }
  /** A look someone shared, from its code, as one of the person's own; its id. Throws, saying why, if unreadable. */
  const addShared = (code: string) => add(readShared(code))
  /** Deleting a look of the person's own: what used it goes back to Velocity. MontCS's own cannot be deleted. */
  function remove(id: string) {
    if (!mine.value[id]) return
    const { [id]: _, ...rest } = mine.value
    mine.value = rest
    if (defaultId.value === id) defaultId.value = 'velocity'
    persist()
  }
  function setDefault(id: string) {
    defaultId.value = id
    persist()
  }
  return { mine, builtIn, all, get, defaultId: fallback, nameSays, save, add, copy, addShared, remove, setDefault }
}
