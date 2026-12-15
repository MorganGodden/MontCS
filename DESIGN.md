# MontCS design

How MontCS screens are designed and built. A new screen, part or state starts here. If what you need is not
here, add it here first, with the reason, in the same pull request. That way the next person finds it.

The direction is **editorial**: the app reads like a magazine page about your video, not like a control panel. The
design canvas shows it in five boards: the editor when ready, while recording, on first run, these foundations and the
signature.
An earlier, denser "editor" pass sits on the canvas's second page for comparison. The page today (`ui/`) is being
moved to the editorial design. "From today's page" at the end lists what changes.

Contents: [Principles](#principles) · [Layout](#layout) · [The sentence](#the-sentence) · [Tokens](#tokens) ·
[The signature](#the-signature) · [Parts](#parts) · [States](#states) · [Words](#words) ·
[Accessibility](#accessibility) · [The axe check](#the-axe-check) · [Making a change](#making-a-change) ·
[From today's page](#from-todays-page)

## Principles

1. **Ink, paper and gold.** Everything around the picture is warm ink and paper, and gold is the interface's one
   colour: the signature, the one button, and where you are. The footage brings the rest.
2. **Type leads.** A serif tells the story: the video, as a sentence. A plain sans does the work, and a mono counts.
   Lines divide the page. Boxes are only for the picture and for things that float.
3. **Say it as a sentence.** The video is described in one sentence, and its settings are words in it. More detail
   is always one step further in, never all at once ([The sentence](#the-sentence)).
4. **One next step.** Every state says in plain words what is happening and what to do next. It has at most one
   gold button: Export video in the masthead, or, before there is a video, the step's own button in the column.
   Everything else is a word: text buttons, underlined words, links.
5. **Every state is designed.** Each screen is drawn and built for each state in [States](#states), not only for
   the ready one.
6. **No platform by default.** MontCS makes videos for TikTok, YouTube Shorts and others. Anything that belongs to
   one platform, such as safe zones, is a view option. It is off until chosen, and never part of the layout.
7. **Accessible as built.** WCAG 2.2 AA. axe checks it on every pull request ([The axe check](#the-axe-check)), and
   a keyboard pass checks what axe cannot.

## Layout

### The editor

| Region | Size | Element | Holds |
|---|---|---|---|
| Masthead | 72px high | `<header>`, the signature as the `<h1>` | the signature, "Video No. 4" in gold, Undo my changes · Library, Exports, Settings as text buttons · **Export video** |
| Stage | the rest of the width | `<main>` | the picture(s), then one row: the figure caption, and play, time, volume, View |
| Column | 440px wide | `<aside aria-label="Your video">` | the kicker with More settings beside it, the sentence, its choices, the standfirst |
| Timeline | 192px high, full width | `<section aria-labelledby>` | a 42px bar (count, Add a spare clip, Reset transitions, Key), the ruler, the Clips lane, the Song lane |

- Everything is on one surface, ink. 1px rules split the regions. There are no padding wrappers or cards around
  regions, and nothing in a region is boxed again.
- There is no status bar. The column's kicker carries the state ("Ready to export · 1:04", "Recording · 42%").
- Every format being exported shows at once. They sit side by side, fitted into the stage, at their own shapes.
  They never make the window or another region wider.
- The figure caption names the clip under the playhead in serif italic ("FIG. 4/12 Four kills with the M4A1-S,
  Ancient, round 18"). It is the text alternative for the picture, which is a canvas.
- All timeline lanes share one time scale, the video's. Lane labels are serif italic ("Clips", "Song").
- The drop sits on the drop clip. Dragging the Song lane slides the song under the clips, a bar at a time; with the
  lane focused, ← and → do the same.

### Window sizes

- The default window is 1360×900 and the smallest is 720×560 (`src-tauri/tauri.conf.json`). Check every change at
  1360×900, 1920×1080 and 720×560.
- Under 1100px wide, the column narrows to 360px and the sentence drops to 38px.
- Under 860px, the column moves under the stage, and the page scrolls above the timeline.

### Other surfaces

| Surface | For | Never for |
|---|---|---|
| A page of the column (More settings) | everything else about this video | app-wide options |
| Slideover (`USlideover`, 560px, serif title) | managing things: Library (matches and clips), Exports, Settings | changing the video being edited |
| Menu (`UDropdownMenu`) | options set rarely: View › Safe zones, Full screen | anything needed to finish a video |
| Toast (`UToast`) | results: an export is done, an update is ready | errors that need an action (they go in the column) |
| Small window (prompt, sign-in) | one question or one form: the signature, one sentence, one gold button | more than one task |

## The sentence

Settings come in three layers, each one step further in, in the same column. Nobody sees more than they asked for.

1. **The sentence.** The video in one sentence, in the serif. Each underlined word is a setting.
   - The video: "A **1:04** **Velocity** cut of **12 clips**, set to **Night Drive**." Length, look, clips, song.
   - A clip, once clicked in the timeline, gets its own headline and sentence: "Four kills with the M4A1-S, on
     Ancient, round 18." "It comes in with **a dissolve**, filmed **in first person**, with big kill messages
     **off**." Transition in, camera, big kill messages. "← The whole video" goes back.
2. **The choices.** A word opens its choices right under the sentence, below an accent rule. They push the rest down
   and never float over it.
   - One word is open at a time. Picking a choice applies it and closes the choices.
   - There are two to six choices, one line each, with at most one more line of description.
   - The list may end with one link further in: Speed, effects and transitions; Change your default in Settings;
     Open the library.
3. **More settings.** Opened from the link beside the kicker. Everything else for this video, on one page of the
   column, with Done to go back: speed,
   effects, transitions made from your clips, formats. Options for the app, such as the default length and running
   in the background, stay in Settings.

Rules:

- A sentence has at most four words to change. They are values and nouns ("Velocity", "12 clips"), never verbs.
- The sentence must read as plain English with every possible choice in it. Write the choices' wording for the
  sentence: "a flash of white", not "White".
- Where a new setting goes depends on how often it changes:
  - in most videos: a word in a sentence;
  - sometimes: More settings;
  - rarely, or for one platform: a menu;
  - for every video, once: Settings.
- A setting lives in one layer only. Never repeat a word's choices in More settings.

## Tokens

Tokens are Nuxt UI's CSS variables, set in `ui/app/assets/css/main.css`, with Tailwind's warm `stone` greys as the
neutral. Components use their classes (`bg-default`, `text-muted`, `border-default` and so on), never raw hex values
or arbitrary pixel values. `main.css` is the only place a hex value appears. A new value goes there, under a name,
and into this file.

### Colour

Contrast ratios are against Ink. Text needs 4.5:1. An outline that is the only sign of a control or its state needs
3:1.

| Name | Variable | Value | Use | On Ink |
|---|---|---|---|---|
| Ink | `--ui-bg` | #0d0d0c | the page and the stage | — |
| Raised | `--ui-bg-elevated` | #151513 | menus, slideovers, timeline lanes | — |
| Hover | `--ui-bg-accented` | #1f1e1b | a row under the pointer | — |
| Rule | `--ui-border` | #2b2a26 | lines between parts | decoration |
| Strong rule | `--ui-border-accented` | #3b3a35 | menu edges, dashed empty lanes | decoration |
| Outline | `--color-outline` (in `@theme`: `border-outline`, `decoration-outline`) | #78746b | underlines under words, radios, the outline button | 4.18 |
| Paper | `--ui-text-highlighted` | #f2eee6 | titles, the sentence, the play button | 16.80 |
| Text | `--ui-text` | #dcd8cf | body, the clip sentence | 13.67 |
| Muted | `--ui-text-muted` | #a8a399 | kickers, standfirsts, labels, text buttons | 7.74 |
| Dimmed | `--ui-text-dimmed` | #8c887f | asides only | 5.50 (4.72 on Hover) |
| Error | `--ui-error` | #f0968c | failures | 8.75 |
| Warning | `--ui-warning` | #e6c36a | not enough clips, a choice that was overruled | 11.46 |

**The accent** is `primary`, defined as a full scale in `main.css`. It is gold (#dcb866, 10.27 on Ink, and ink text
on it at 10.27) by default. It is used only for:

- the gold button;
- the selection ring;
- the rule over open choices;
- the drop;
- transitions made from your clips;
- progress;
- "now" tags (REC, DROP);
- radio and checkbox fills;
- "Video No." in the masthead.

Words in a sentence are underlined in a dark gold (#8a7445); the open word's underline is the accent. The accent
can also be Paper (#f2eee6, 16.8), Blue (#5f81ff, 5.62) or Rose (#f2a7b8, 10.18); then the button is flat in that
colour. Orange is not used anywhere.

**Gold metal** is for the signature and the one button only, never for text or large areas:

- The button is a vertical gradient from #f8e9b8 to #c19343 and back, with brushed grain (an SVG noise overlay at
  22%), a light inner top edge, and a sheen that crosses it on hover. Its text is #1a1408, at 6.5:1 or more on every
  part of the metal.
- The signature's gold is in [The signature](#the-signature).

Clip thumbnails without a picture use a dark tint per map, with paper text (8.9:1 or more). Transitions made from
your clips are accent bars; ordinary cuts are Outline bars, so the two differ in lightness as well as colour.

### Type

| Role | Face, size | Where |
|---|---|---|
| Sentence (the video) | Instrument Serif 46, line 1.1, −0.01em | the column |
| Headline (a clip, a page, an empty state) | Instrument Serif 38–46 | the column |
| Clip sentence | Instrument Serif 25, line 1.3 | the column |
| Figure caption, lane labels, asides | Instrument Serif italic 17–22 | the stage, the timeline, the column |
| Standfirst | Geist 16, line 1.55, muted | under the sentence |
| Controls, choices, links | Geist 14 (13 in bars) | everywhere |
| Kicker | Geist Mono 11, caps, 0.14em, muted | above headlines, legends, FIG. |
| Times and sizes | Geist Mono 13, `tabular-nums` | the transport, the ruler |

- Instrument Serif is light and narrow, so it is never under 17px, and never used for controls or long text.
- Serif headlines end with a full stop ("Add a song to start."). Kickers, buttons and labels do not.
- Prose stays under 40 characters a line in the column, and under 60 elsewhere.
- All four faces come from Google Fonts through `@nuxt/fonts`, which bundles them, so the app stays offline. All
  are under the SIL Open Font License, listed in `THIRD_PARTY_NOTICES.txt`.

### Space, size, corners

- Space is on a 4px grid.
  - The stage and the timeline pad 32 at the sides; the column pads 44.
  - Within a group, items sit 8 to 14 apart. Between groups there is a rule, with 18 to 34 above and 14 to 18
    below.
- Sizes:
  - the gold button is 40 high in the masthead and 44 in the column;
  - the outline button is 44;
  - text buttons are 28 to 32;
  - the play button is 36 round.
- Every click target is at least 24×24 (WCAG 2.5.8). A thin visual, such as a transition seam, gets an invisible
  24px-wide hit area.
- Corners:
  - 2: tags;
  - 3: clips;
  - 4: buttons and the landscape picture;
  - 6: the vertical picture and hover rows;
  - 8: menus.
- Shadows are only on things that float.

### Motion and icons

- Colour and opacity change in 150ms. Nothing moves more than 200ms. Layout never animates while a video plays.
  With `prefers-reduced-motion`, nothing animates.
- Words are preferred to icons: "Vol.", "View", "Library". Icons appear only where a word will not fit: play and
  pause, full screen. Those are Lucide (`i-lucide-*`), with an `aria-label` and a tooltip with the same words.

## The signature

The wordmark is "MontCS" signed with a heavy pen, like a player's gold signature sticker. The signature board on
the canvas shows it, with its light and its peel.

- **Lettering:** Kristi, with the stroke thickened by 3.5 units at a 132-unit size, tilted 6° up.
- **Two textures:**
  - gold: a warm gradient, brushed grain, a bevel from the stroke edges, and a specular highlight;
  - a black outline (2.4 units) under the gold.
- **The sticker:** a die-cut paper edge (7 units) around both, lifted a little off the page by a soft shadow.
- **A fingerprint:** one faint print, on the C and S, as ridges that dull the shine. It is meant to be found, not
  seen.
- **Light:** the highlight follows the pointer while it is over the signature.
- **The peel:** resting the pointer on it lifts the top-right corner, showing the paper back with a shadow under it.
  In the app you can drag the corner further; let go and it springs back.
- **Where it goes:** the masthead, the sign-in window and the prompt window, at least 120px wide. Never in copy, and
  never as decoration.
- **Its name:** it is the window's `<h1>`, named "MontCS" (visually hidden text when the picture is a canvas).

**In the app** it is a small WebGL scene (`ui/app/components/Signature.vue`):

- **Library:** OGL or plain WebGL2, not three.js: one subdivided quad in the sticker's shape, under 40 kB of code.
- **Material:** gold, metal, roughness 0.28. Maps in `ui/app/assets/signature/`:
  - a normal map from the stroke's distance field and the grain;
  - a roughness map where the fingerprint raises it to about 0.5;
  - an ID mask for the outline and the paper, which are not metal.
- **Light:** a soft environment for the gold to reflect, and a key light that follows the pointer.
- **Peel:** the vertex shader curls the mesh round a cylinder along the fold line. Hover lifts it to 15%, a drag
  follows the pointer, and a critically damped spring brings it back.
- **Quiet:** it draws only while the pointer is on it or the spring is moving; otherwise it is idle.
- **Fallback:** without WebGL2, or with `prefers-reduced-motion`, an SVG of the same sticker shows instead
  (`signature.svg`, with the filters the canvas uses), still, with no peel. The canvas is `aria-hidden`.
- **Licence:** Kristi is under the SIL Open Font License; the lettering is outlined into the SVG and the mesh, so the
  font is not shipped.

## Parts

Use Nuxt UI components in these variants. Shared `ui` presets go in `ui/app/app.config.ts`, not in each use.

| Part | Component | Looks | When |
|---|---|---|---|
| Gold button | `UButton color="primary" variant="solid"`, the `gold` preset | gold metal, ink text, 40 high in the masthead, 44 in the column | the one next step. A verb and its object: "Export video", "Find song" |
| Outline button | `UButton variant="outline"` | Outline edge, paper text, 44 | Done, and the rare second action on a page |
| Text button | `UButton variant="link" color="neutral"` | muted; paper and underlined on hover | everything else: Library, Undo my changes, Leave out |
| Word | a `<button>` in the sentence | underlined in Outline; in the accent while open | a setting ([The sentence](#the-sentence)) |
| Choices | `URadioGroup` in a `fieldset` with a kicker `legend` | a gold rule above, gold radios, rows that light on hover | under the sentence |
| Kicker | `<p>` | mono caps, muted | above a headline; the state |
| Rule | `USeparator` | 1px Rule | between regions and groups |
| More link | text button | serif italic 22 and → | More settings, Speed, effects and transitions |
| Menu | `UDropdownMenu`, radio items | Raised, Strong rule edge | View: Safe zones, Full screen |
| Progress | `UProgress` with `aria-label`, size 2px | a rule that fills | a running job |

Timeline parts are MontCS's own:

- **Clip:** a `role="option"` button in a `role="listbox"`. Its name starts with its visible text ("2 kills, AK-47,
  Dust2 round 3. Clip 1 of 12."). When selected, it has an accent ring. A clip that is not recorded yet is
  striped, with an Outline edge.
- **Transition seam:** a 24px-wide button over the cut. Its name says the transition ("Transition into clip 4:
  a dissolve, picked by you").
- **Playhead:** a range input, with `aria-valuetext` given as times.
- **Drop:** a range input on the Song lane, with `aria-valuetext` given as times.
- **Tags** (DROP, REC): mono 10, accent fill, ink text.

Platform safe zones are data, one entry per platform: name, boxes in per cent, labels. They live in
`ui/app/utils/zones.ts`, so YouTube Shorts is one more entry when its numbers are known. Until then the View menu
lists it as "Coming later". The overlay is paper at 16% with a dashed edge and a serif label ("TikTok covers
this").

## States

Every screen handles each of these.

| State | Kicker | Headline or sentence | Standfirst | Gold button |
|---|---|---|---|---|
| Starting | Starting | MontCS is starting. | | none |
| Not signed in | none: the sign-in window shows instead | | | |
| No song | Before your first video | Add a song to start. The song form follows. The stage shows the three steps | Your clips are cut to its beat… | Find song |
| No matches | Before your first video | Get your matches. | what happens, and to close CS2 first | Start |
| Working (fetching, recording, preparing) | Recording · 42% | Recording seven clips. | what CS2 is doing, then a 2px progress rule with "3 of 7" and the time left | none |
| Not enough clips | Not enough clips yet | the sentence, with the length word in Warning | how many seconds are missing, and what to do | Check for new matches |
| Ready | Ready to export · 1:04 | the sentence | Play it through, then export it at the top… | Export video, in the masthead |
| Exporting | Exporting · 60% | the sentence | progress | none |
| A job failed | Did not work | what did not work | what to do, in Error | the retry, if there is one |
| Engine stopped | Stopped | MontCS stopped working. | | Restart |

While a job runs, the sentence still works. Export video stays in the masthead, turned off, with a `title` saying when it will turn on.

## Words

- Plain words, second person, sentence case. Say what happens and what to do: "CS2 opens by itself, so close it
  first."
- In serif headlines, numbers under ten are words ("Four kills", "Recording seven clips."). Everywhere else they
  are digits, and times are m:ss in mono.
- Use the same names everywhere: Clips, Song, Look, Length, Formats, Library, Exports, Settings, More settings, Big
  kill messages, Safe zones.
- Buttons start with a verb. Never "OK", "Submit" or "Click here".
- An error says what happened, then what to do. A confirmation is only for something that cannot be undone, and
  it says what stays ("Your clips and videos stay here").
- No exclamation marks, no jargon (render, encode, codec, FPS), and no platform names in general copy.

## Accessibility

WCAG 2.2 AA:

- **Structure.**
  - Each window has one `<h1>` (the signature), landmarks as in [Layout](#layout), and headings in order.
  - Where the sentence stands in for a heading, a visually hidden `h2` ("Your video") comes before it.
- **Names.**
  - Every control has a visible label or an `aria-label`. An accessible name starts with, or contains, the
    control's visible text (2.5.3).
  - A word's name is the word, then what it changes: "Velocity: the look. Change it". It has `aria-expanded`, and
    `aria-controls` pointing at its choices.
  - Choices are native radios in a `fieldset` with a `legend`.
  - Menus have names.
- **Keyboard.** Everything works without a mouse, with a 2px paper `:focus-visible` ring and a 3px gap. Keys:
  - Space: play or pause;
  - F: full screen;
  - Escape: close a word's choices, a menu or full screen;
  - ← and →: on the ruler, move one second (with Shift, five); on the Song lane, move the drop one bar;
  - on a clip: ← and → move the focus, and with Alt they move the clip.
- **Contrast.** As in [Colour](#colour). Text over footage (safe zone labels, the big kill message) gets its own
  backing, because axe cannot measure text over a picture.
- **Live text.**
  - The kicker is `role="status"`, and the standfirst is `aria-live="polite"`.
  - Progress is announced in steps (each clip, each quarter), not each percent.
- **Motion.** `prefers-reduced-motion` is respected. The interface never flashes. The Velocity flash belongs to
  the footage, so it shows only in the picture.

## The axe check

A pull request that touches `ui/` runs axe-core over the built page in each state, and fails on any violation.
Hosted runners can do this: it needs no GPU, unlike the engine's tests. The check (`ui/a11y/` and the job below) is
added with the move to the editorial design, and turned on once today's violations below are fixed.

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
  - each word's choices open;
  - a clip's sentence, with its choices open;
  - More settings;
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

  The editorial mock-up passes with none in every state above that it covers.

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
   size or part needs a reason that the existing ones cannot meet. A new setting needs its layer
   ([The sentence](#the-sentence)).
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
- [ ] New settings are in the right layer: word, More settings, menu or Settings
- [ ] Every state it touches, drawn and built
- [ ] Tokens and parts only; no new hex or px values in components
- [ ] axe: no violations; needs-review items looked at
- [ ] Keyboard: reachable, visible focus, Escape closes
- [ ] Checked at 1360×900, 1920×1080 and 720×560
```

## From today's page

| Today | Editorial |
|---|---|
| Orange (signal) for actions and marks | gold: flat for marks, metal for the one button and the signature; no orange |
| Geist only; "CS2 montage" in mono caps | Instrument Serif for the story, Geist for controls, Geist Mono for counts; the gold signature sticker as the `<h1>` |
| The summary sentence of buttons, each opening a slideover | the sentence, each word opening its choices under it; a clip gets its own sentence |
| The next-step heading at 40px, and its button | the kicker, the sentence or headline and the standfirst in the column; Export video and Undo my changes in the masthead |
| The clip popover | the clip's sentence in the column ("← The whole video") |
| Look's slideover (style, speed, effects, transitions, formats) | the look word (style); everything else on the More settings page, linked beside the kicker |
| The timeline in a bordered, padded card, inside a bordered, padded footer | a docked region, edge to edge, split by one rule |
| The waveform of the whole song over the clips | the Song lane in video time; dragging it moves the drop |
| The "Show what TikTok covers" switch under the preview | View › Safe zones: Off, TikTok, YouTube Shorts (coming later) |
| Header buttons with icons; Sign out in the header | text buttons: Library, Exports, Settings; Sign out in Settings › Account |
| Seams 12px wide; progress bars and the popover without names | 24px seams; every progress bar, menu and set of choices has a name |

Library, Exports and Settings stay as slideovers, restyled with these tokens. The small prompt and sign-in windows
take the signature, one serif sentence and one gold button.
