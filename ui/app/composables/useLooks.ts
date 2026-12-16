// The looks a video can have (DESIGN.md, Looks): MontCS's two, as the engine reports them (state.looks), and the
// person's own, kept in localStorage like the page's other settings. The setup window and the main window share it;
// the other window hears of a change through the storage event.
import { BUILT_IN, RESERVED_SAYS, isReserved, type Look } from '~/utils/looks'

const read = (key: string, fallback: any) => {
  try { return JSON.parse(localStorage.getItem(key) ?? 'null') ?? fallback } catch { return fallback }
}
/** The person's own looks as kept, never under one of MontCS's names (a copy kept before they were taken is renamed). */
const readMine = (): Record<string, Look> => Object.fromEntries(Object.entries(read('looks', {}) as Record<string, Look>)
  .map(([id, look]) => [id, isReserved(look.name) ? { ...look, name: `${look.name} (yours)` } : look]))
const client = import.meta.client
/** The person's own looks, by id. */
const mine = ref<Record<string, Look>>(client ? readMine() : {})
// The look a video gets unless one is picked for it: one of MontCS's by name, or the id of one of the person's own.
// Before there were looks, the style picked last was kept with the other settings, and stayed.
const defaultId = ref<string>((client && (localStorage.getItem('defaultLook') ?? read('look', {}).style)) || 'velocity')

function persist() {
  localStorage.setItem('looks', JSON.stringify(mine.value))
  localStorage.setItem('defaultLook', defaultId.value)
}
/** Reads them again: another window changed them. */
export function reloadLooks() {
  mine.value = readMine()
  defaultId.value = localStorage.getItem('defaultLook') || 'velocity'
}
if (client) window.addEventListener('storage', (e: StorageEvent) => { if (e.key == null || e.key === 'looks' || e.key === 'defaultLook') reloadLooks() })

const copyOf = (look: Look): Look => JSON.parse(JSON.stringify(look))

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
  /** Whether a name is one of MontCS's own looks', which no look of one's own may take. */
  const taken = (name: string) => isReserved(name, builtIn.value)

  /** Keeps a look of the person's own. MontCS's own looks, and their names, are never theirs to keep. */
  function save(id: string, look: Look) {
    if (builtIn.value[id]) throw new Error('Velocity and Cinematic cannot be changed. Duplicate one to make it yours.')
    if (taken(look.name)) throw new Error(RESERVED_SAYS)
    mine.value = { ...mine.value, [id]: look }
    persist()
  }
  /** A copy of a look, as one of the person's own; its id. MontCS's own looks are never changed, only copied. */
  function copy(id: string, name?: string) {
    const from = get(id) ?? builtIn.value.velocity!
    const names = all.value.map(x => x.look.name)
    const base = name ?? (builtIn.value[id] ? 'My look' : `${from.name} copy`)
    let free = base
    for (let n = 2; names.includes(free); n++) free = `${base} ${n}`
    return add({ ...from, name: free })
  }
  /** A new look of the person's own; its id. */
  function add(look: Look) {
    const made = `own-${Date.now().toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`
    save(made, copyOf(look))
    return made
  }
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
  return { mine, builtIn, all, get, defaultId: fallback, taken, save, add, copy, remove, setDefault }
}
