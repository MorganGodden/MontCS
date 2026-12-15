# MontCS design

How MontCS screens are designed and built. A new screen, part or state starts here. If what you need is not
here, add it here first, with the reason, in the same pull request. That way the next person finds it.

The editor this describes is mocked up on a design canvas: the main editor, the editor while recording, the first
run, and these foundations. The page today (`ui/`) is being moved to it. "From today's page" at the end lists what
changes.

Contents: [Principles](#principles) · [Layout](#layout) · [Tokens](#tokens) · [Parts](#parts) · [States](#states) ·
[Words](#words) · [Accessibility](#accessibility) · [The axe check](#the-axe-check) · [Making a change](#making-a-change) ·
[From today's page](#from-todays-page)

## Principles

1. **Footage first.** Everything around the picture is graphite and quiet. The footage is the only colourful thing
   on screen. Orange (signal) marks one of two things: the one thing to do next, or where you are (the selection,
   the drop, progress).
2. **One next step.** Every state says in plain words what is happening and what to do next. It has at most one
   solid orange button. The person never has to guess which button matters.
3. **Edit in place, set in the inspector.** You change the video on the timeline and the picture. The inspector
   shows the settings of whatever is selected: the video, or the clip you clicked. Editing never opens a dialog.
4. **Regions, not cards.** The window is a few fixed regions, split by 1px lines. Things inside a region sit on it
   directly. Cards are only for choices that need a description (style cards) and for things that float (menus,
   popovers, toasts).
5. **Every state is designed.** Each screen is drawn and built for each state in [States](#states), not only for
   the ready one.
6. **No platform by default.** MontCS makes videos for TikTok, YouTube Shorts and others. Anything that belongs to
   one platform, such as safe zones, is a view option. It is off until chosen, and never part of the layout.
7. **Accessible as built.** WCAG 2.2 AA. axe checks it on every pull request ([The axe check](#the-axe-check)), and
   a keyboard pass checks what axe cannot.

## Layout

### The editor

| Region | Size | Surface | Element | Holds |
|---|---|---|---|---|
| Top bar | 48px high | `bg-muted` | `<header>` with the window's `<h1>` | MontCS, Undo my changes · Library, Exports, Settings · **Export video** |
| Viewer | the rest | `bg` (the stage) | `<main>` | a 40px bar (clip under the playhead, View menu), the picture(s), the transport (52px) |
| Inspector | 340px wide | `bg-muted` | `<aside aria-labelledby>` | the selection's settings, under its next-step block |
| Timeline | 220px high, full width | `bg-muted` | `<section aria-labelledby>` | a 40px bar (count, Add a spare clip, Reset transitions, key), the ruler, the Clips lane, the Song lane |
| Status bar | 28px high | `bg-muted` | `<footer>`, its message in `role="status"` | what is running, its progress; the formats on the right |

- Regions are split by 1px `border-default` lines. A region has no outer padding wrapper, and nothing in it is
  boxed again. The timeline goes edge to edge.
- The viewer is the darkest surface, so the picture stands out. All other chrome is one surface, `bg-muted`.
- Every format being exported shows at once. They sit side by side, fitted into the viewer, at their own shapes.
  They never make the window or another region wider.
- All timeline lanes share one time scale, the video's. The whole song, where the drop is picked, is shown in the
  inspector's Song section.

### Window sizes

- The default window is 1360×900 and the smallest is 720×560 (`src-tauri/tauri.conf.json`). Check every change at
  1360×900, 1920×1080 and 720×560.
- Under 980px wide, the inspector narrows to 288px and the timeline key hides.
- Under 760px, the inspector becomes a slideover, opened from an Inspector button in the top bar.

### Other surfaces

| Surface | For | Never for |
|---|---|---|
| Slideover (`USlideover`, `sm:max-w-xl`) | managing things: Library (matches and clips), Exports, Settings | changing the video being edited |
| Menu (`UDropdownMenu`) | options set rarely: View › Safe zones, Full screen | anything needed to finish a video |
| Popover (`UPopover`) | short help and keys | settings (they go in the inspector) |
| Toast (`UToast`) | results: an export is done, an update is ready | errors that need an action (those go in the next-step block) |
| Small window (prompt, sign-in) | one question or one form, with one region and one primary button | more than one task |

## Tokens

Tokens are Nuxt UI's CSS variables, set in `ui/app/assets/css/main.css`. Components use the Tailwind classes for
them (`bg-muted`, `text-dimmed`, `border-default` and so on), never raw hex values or arbitrary pixel values.
`main.css` is the only place a hex value appears. A new value goes there, under a name, and into this file.

### Colour

Contrast ratios are against the surface named. Text needs 4.5:1. An outline that is the only sign of a control
or its state needs 3:1.

| Token | Class | Value | Use | On `bg-muted` |
|---|---|---|---|---|
| `--ui-bg` | `bg-default` | #0c0c0e | the stage: under the picture | — |
| `--ui-bg-muted` | `bg-muted` | #131316 | chrome: bars, inspector, timeline | — |
| `--ui-bg-elevated` | `bg-elevated` | #16161a | fields, menus, popovers | — |
| `--ui-bg-accented` | `bg-accented` | #232329 | hover, the chosen segment, count badges | — |
| `--ui-border` | `border-default` | #222227 | lines between regions and groups | decoration |
| `--ui-border-accented` | `border-accented` | #34343b | field edges (fields always show text) | decoration |
| zinc-500 | `bg-zinc-500`, `ring-zinc-500` | #71717a | outlines that show state: switch track (off), checkbox | 3.84 |
| `--ui-text-highlighted` | `text-highlighted` | #ffffff | titles, values, the time | 18.54 |
| `--ui-text` | `text-default` | #e4e4e7 | body and control text | 14.61 |
| `--ui-text-muted` | `text-muted` | #a1a1aa | labels, help, secondary text | 7.24 |
| `--ui-text-dimmed` | `text-dimmed` | #85858f | asides. **Never on `bg-accented`** (4.28) | 5.08 |
| primary (signal-500) | `bg-primary`, `text-primary` | #ff6a1a | see below. Text on it is black (7.33), never white (2.87) | 6.47 |
| signal-400 | `text-signal-400` | #ff7f3d | small orange text | 7.38 |
| error | `text-error` | red-400 | failures | 6.70 |
| warning | `text-warning`, `color="warning"` | amber-400 | not enough clips, a choice that was overruled | 11.11 |

Orange is used only for:

- the one primary button;
- the selection ring;
- the drop;
- transitions made from your clips;
- progress;
- the focus ring;
- "now" markers (REC, the current step).

It never decorates. Clip thumbnails without a picture use a dark tint per map, with white text (10:1 or more).

### Type

Geist for words. Geist Mono for numbers, times, sizes and small labels, with `tabular-nums` wherever numbers
change.

| Role | Size / weight | Classes |
|---|---|---|
| Empty-state title | 28 / 600, −0.02em | `text-[28px] font-semibold tracking-tight text-highlighted` |
| Panel title (next step, clip) | 15 / 600 | `text-[15px] font-semibold text-highlighted` |
| Body, controls, menu items | 13 / 400 | `text-[13px]` (the editor's base size) |
| Help under a field, timeline key | 12 / 400 | `text-xs text-muted` |
| Times and sizes | 13 or 11 mono | `font-mono tabular-nums` |
| Section label | 11 mono, 500, caps, 0.08em | `font-mono text-[11px] font-medium tracking-[.08em] uppercase text-muted` |

Lines run 1.4 to 1.5. Text is never under 11px. Prose stays under 60 characters a line.

### Space, size, corners

- Space is on a 4px grid: 4, 8, 12, 16, 24, 32, 48 (`1 2 3 4 6 8 12`).
  - Regions pad 16.
  - Rows in a group sit 8 to 12 apart.
  - Groups sit 24 apart, or are split by a line with 14 to 16 above and below.
- Control heights:
  - 24: chips, and icon buttons inside them;
  - 28: region bars;
  - 32: the inspector and the top bar;
  - 36: forms;
  - 48: the top bar itself.
- Every click target is at least 24×24 (WCAG 2.5.8). A thin visual, such as a transition seam, gets an invisible
  24px-wide hit area.
- Inspector field rows have a 92px label column and the control in the rest.
- Corners:
  - 4: clips, badges;
  - 6 (`--ui-radius`): controls;
  - 8: menus, popovers, segmented controls;
  - 16: the vertical picture.
- Shadows are only on things that float (menus, popovers, toasts) and under the picture.

### Motion and icons

- Colour and opacity change in 150ms. Nothing moves more than 200ms. Layout never animates while a video plays.
  With `prefers-reduced-motion`, nothing animates.
- Icons are Lucide (`i-lucide-*`), 15 to 16px in controls, stroke 2. An icon-only button has an `aria-label` and
  a tooltip with the same words. Add new icons to `icon.clientBundle.icons` in `nuxt.config.ts`: the app has no
  icon server.

## Parts

Use Nuxt UI components in these variants. Shared `ui` presets go in `ui/app/app.config.ts`, not in each use.

| Part | Component | Variant | When |
|---|---|---|---|
| Primary button | `UButton color="primary" variant="solid"` | black text, semibold | the one next step. A verb and its object: "Export video", "Record clips" |
| Button | `UButton` (outline, neutral: the app default) | | other actions in a region |
| Bar button | `UButton variant="ghost" size="sm"` | | in bars and section headers |
| Icon button | ghost, square | `aria-label` and `UTooltip` | play, full screen, settings |
| Field row | `<label for>`, then `USelect` or `UInput` | 32px, `bg-elevated` | inspector settings |
| Section label | `<h3>` | the section label type | the inspector's groups |
| Segmented | `URadioGroup` with the `segmented` preset | | two or three choices without descriptions (Style) |
| Choice cards | `URadioGroup variant="card"` | | choices that need a description (Speed, in a slideover) |
| Switch | `USwitch` with `label` and `description` | track off zinc-500 | on and off settings that apply at once |
| Checkbox | `UCheckbox` | | several at once (Formats) |
| Menu | `UDropdownMenu`, radio and checkbox items | | View: Safe zones, Full screen |
| Chip | `UBadge variant="soft" color="neutral"` and a remove button | 24px | a view option that is on ("TikTok safe zones ×") |
| Progress | `UProgress` with `aria-label` | | a job's progress, in the next-step block and the status bar |
| Next-step block | inspector top, 16px padding, a line under | title 15/600, detail muted | the state in words; never a card |

Timeline parts are MontCS's own:

- **Clip:** a `role="option"` button in a `role="listbox"`. Its name starts with its visible text ("2 kills, AK-47,
  Dust2 round 3. Clip 1 of 12.").
- **Transition seam:** a 24px-wide button over the cut. Its name says the transition ("Transition into clip 4:
  Dissolve, picked by you").
- **Playhead and drop:** range inputs, with `aria-valuetext` given as times.

Platform safe zones are data, one entry per platform: name, boxes in per cent, labels. They live in
`ui/app/utils/zones.ts`, so YouTube Shorts is one more entry when its numbers are known. The menu lists it as
"Coming later" until then.

## States

Every screen handles each of these. The next-step block and the status bar say the same thing in two lengths.

| State | Next-step block (title) | Viewer | Status bar | Export |
|---|---|---|---|---|
| Starting | Starting MontCS | empty | Starting | off |
| Not signed in | none: the sign-in window shows instead | | | |
| No song | Add a song to start, with the song form | the three steps | Signed in. No matches yet. | off |
| No matches | Get your matches, **Start** | the three steps, step 2 current | | off |
| Working (fetching, recording, preparing) | the job, its detail, progress | the clip card ("Recording now", "Preparing the preview") | job · % · what comes next | off |
| Not enough clips | Not enough clips for a video yet, warning progress, **Check for new matches** | the preview so far | | off |
| Ready | Your 1:04 video is ready | the preview | Ready | **on** |
| Exporting | Exporting, progress | the preview | Exporting · % | off |
| A job failed | what did not work and what to do | unchanged | the failure, in `text-error` | as before |
| Engine stopped | MontCS stopped working, **Restart** | empty | Stopped | off |

The primary button is on only when that action can run. A turned-off button has a `title` saying when it will turn
on.

## Words

- Plain words, second person, sentence case. Say what happens and what to do: "CS2 opens by itself, so close it
  first."
- Use the same names everywhere: Clips, Song, Look, Length, Formats, Library, Exports, Settings, Big kill messages,
  Safe zones.
- Buttons start with a verb. Never "OK", "Submit" or "Click here".
- Give times as m:ss in mono, and sizes as 1080×1920.
- An error says what happened, then what to do. A confirmation is only for something that cannot be undone, and
  it says what stays ("Your clips and videos stay here").
- No exclamation marks, no jargon (render, encode, codec, FPS), and no platform names in general copy.

## Accessibility

WCAG 2.2 AA:

- **Structure.**
  - Each window has one `<h1>`, landmarks as in [Layout](#layout), and headings in order (`h2` per region, `h3` per
    inspector section).
  - A heading that would only repeat what is visible may be visually hidden (`sr-only`), but it is not left out.
- **Names.**
  - Every control has a visible label or an `aria-label`.
  - An accessible name contains the control's visible text (2.5.3): "Clips: 4 in this video, 2 spare. Change"
    fails for a button that shows "4 clips"; "4 clips: change the clips" passes.
  - Dialogs and menus have names.
- **Keyboard.** Everything works without a mouse, with a 2px orange `:focus-visible` ring and a 2px gap. Keys:
  - Space: play or pause;
  - F: full screen;
  - Escape: close, or leave full screen;
  - ← and →: on the ruler, move one second (with Shift, five); on the song, move the drop one bar;
  - on a clip: ← and → move the focus, and with Alt they move the clip.
- **Contrast.** As in [Colour](#colour). Text over footage (safe zone labels, the big kill message) gets its own
  backing, because axe cannot measure text over a picture.
- **The preview** is a canvas that axe cannot see into. The viewer bar names the clip under the playhead in text.
- **Live text.**
  - The status bar's `role="status"` announces jobs.
  - Progress is announced in steps (each clip, each quarter), not each percent.
  - The next-step block is `aria-live="polite"`.
- **Motion.** `prefers-reduced-motion` is respected. The interface never flashes. The Velocity flash belongs to
  the footage, so it shows only in the picture.

## The axe check

A pull request that touches `ui/` runs axe-core over the built page in each state, and fails on any violation.
Hosted runners can do this: it needs no GPU, unlike the engine's tests. The check (`ui/a11y/` and the job below) is
added with the move to the editor, and turned on once today's violations below are fixed.

- **What runs:** Playwright with `@axe-core/playwright` against `ui/.output/public`.
  - A stand-in engine serves fixed state and drafts from `testdata/`.
  - A stub of the Tauri bridge answers `engine`, `settings` and the window label, so the prompt and sign-in
    windows are checked too.
- **States checked:**
  - first run;
  - fetching matches;
  - recording;
  - not enough clips;
  - ready;
  - a clip selected;
  - the View menu open, with safe zones on;
  - both formats;
  - each slideover (Library, Exports, Settings);
  - the sign-in window, with an error;
  - the prompt window.
- **Rules:** tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa` and `best-practice`. A violation fails the
  job. "Needs review" results are listed in the job summary for a person to check; they do not fail it.
- **Exceptions:** `ui/a11y/exceptions.json`. Each entry has the rule, the selector, why, and the date. Add one only
  when a fix is not possible. Remove it when the code it names changes. There are none today.
- **Locally:** `npm --prefix ui run a11y` will build the page, start the stand-in engine and print each state's
  results.
- **Today's page before the move:** run in December 2026 at 1360×900, it has these serious violations, to fix first
  or as part of the move:
  - an unnamed progress bar;
  - buttons in the summary sentence whose names leave out their visible text;
  - 12px transition seams (targets must be at least 24px);
  - an unnamed clip popover dialog.

  The mock-up passes with none in every state above that it covers.

The job, once `ui/a11y/` exists:

```yaml
  ui-a11y:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: npm, cache-dependency-path: ui/package-lock.json }
      - uses: actions/setup-python@v5
        with: { python-version: "3.14" }
      - run: npm --prefix ui ci && npx --prefix ui playwright install --with-deps chromium
      - run: npm --prefix ui run a11y   # builds, serves with the stand-in engine, fails on any violation
```

## Making a change

1. **Find the pattern here.** If none fits, change this file in the same pull request and say why. A new colour,
   size or part needs a reason that the existing ones cannot meet.
2. **Draw every state** from [States](#states) that the change touches. Anything across regions is mocked up on
   the design canvas first.
3. **Build with tokens and parts only.** No hex values or arbitrary pixel values in components. A one-off needs a
   comment saying why.
4. **Check it:**
   - `npx vue-tsc --noEmit -p .nuxt/tsconfig.app.json` in `ui/`;
   - `npm --prefix ui run a11y` (once it exists);
   - a keyboard pass;
   - a look at 1360×900, 1920×1080 and 720×560.
5. **Put the checklist in the pull request:**

```md
- [ ] Follows DESIGN.md (or changes it, with the reason)
- [ ] Every state it touches, drawn and built
- [ ] Tokens and parts only; no new hex or px values in components
- [ ] axe: no violations; needs-review items looked at
- [ ] Keyboard: reachable, visible focus, Escape closes
- [ ] Checked at 1360×900, 1920×1080 and 720×560
```

## From today's page

| Today | In the editor |
|---|---|
| The timeline in a bordered, padded card, inside a bordered, padded footer | a docked region, edge to edge, split by one line |
| The "Show what TikTok covers" switch under the preview | View › Safe zones: Off, TikTok, YouTube Shorts (coming later), with a chip while one is on |
| The summary sentence of buttons (length, look, clips, song) | the inspector's Video settings: Song, Look, Output (Length, Formats), Clips |
| The next-step heading at 40px, and its button | the inspector's next-step block, with the status bar; Export video moves to the top bar |
| The clip popover | the inspector's Clip view (Back to Video, or Escape) |
| The waveform of the whole song over the clips | the song lane in video time; the whole song, to move the drop, in the inspector |
| Sign out in the header | Settings › Account |
| Formats under Look › More options | Output › Formats |
| Seams 12px wide; progress bars and the popover without names | 24px seams; every progress bar and menu has a name |

Library, Exports and Settings stay as slideovers. The small prompt and sign-in windows keep their layout, with
these tokens.
