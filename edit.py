"""Beat detection, timeline planning and rendering."""
import json
import subprocess
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import cv2
import numpy as np

import csdm
import moves

W, H, OUT_FPS, SRC_FPS, TICK, SR = 1920, 1080, 60, 120, 64, 48000
BAR = 4
HANDLE = 0.35  # seconds of source kept spare at each clip end for transitions
OVERRUN = 0.25  # half of the longest transition: how far a clip plays past its cuts
STEP = 1 / 240  # seconds between the points where the speed is worked out

# A preset's "repeat" is how often one video may use each of the transitions in moves.py.

# How time runs. All speeds are times real time.
#   speed: average to aim for between two kills, min and max: averages allowed there
#   kill: on the kill, held for `hold` seconds, then `ease` seconds to get to or from cruise
#   burst: how fast dead time is skipped, at: where in the gap (0 right after a kill, 1 right before the next)
#   lead: beats before the first kill, lead_speed: average there
# shortcut: clips are recorded at 120 fps, so kill speeds under 0.5 would stutter. Record at more to go slower.
TIMINGS = {
    "snap": {"speed": 1.2, "min": 0.5, "max": 2.2, "kill": 0.5, "hold": 0.07, "ease": 0.16, "cruise": 1.0,
             "burst": 4.5, "at": 0.42, "lead": 2, "lead_speed": 1.4},
    "glide": {"speed": 1.05, "min": 0.6, "max": 1.6, "kill": 0.65, "hold": 0.05, "ease": 0.45, "cruise": 1.05,
              "burst": 2.0, "at": 0.45, "lead": 3, "lead_speed": 1.05},
    "impact": {"speed": 0.9, "min": 0.5, "max": 1.6, "kill": 0.5, "hold": 0.22, "ease": 0.09, "cruise": 1.0,
               "burst": 3.0, "at": 0.5, "lead": 3, "lead_speed": 1.0},
    "rush": {"speed": 1.6, "min": 0.5, "max": 3.0, "kill": 0.5, "hold": 0.04, "ease": 0.12, "cruise": 1.15,
             "burst": 6.0, "at": 0.35, "lead": 2, "lead_speed": 1.7},
}


def grade(contrast, saturation, gamma=1.0):
    """ffmpeg's eq filter as lutyuv, value for value: eq is GPL-only and the app ships an LGPL ffmpeg.
    eq works in 12-bit fixed point, and through a float table only when there is a gamma."""
    def fixed(c):
        m = int(c * 4096)
        return f"clip(floor(val*{m}/4096)+{127 - m // 32},0,255)"
    v = f"({contrast}*(val/255-0.5)+0.5)"
    y = fixed(contrast) if gamma == 1 else \
        f"if(lte({v},0),0,if(gte(pow({v},{1 / gamma}),1),255,trunc(256*pow({v},{1 / gamma}))))"
    return f"lutyuv=y='{y}':u='{fixed(saturation)}':v='{fixed(saturation)}'"


PRESETS = {
    "velocity": {
        "timing": "snap", "shutter": 0.7,
        "zoom": 0.09, "flash": 0.22, "shake": 9,
        "transitions": [("smoothleft", 16), ("zoomin", 16), ("fadewhite", 10), ("hblur", 16), ("smoothup", 16)],
        "drop": ("fadewhite", 12), "repeat": 2, "shots": 0.55, "killfeed": 1, "guncam": ("switch", "rifle"),
        "color": grade(1.08, 1.25, 1.06), "sharpen": "unsharp=5:5:0.5",
        "vignette": "vignette=PI/7"},
    "cinematic": {
        "timing": "glide", "shutter": 0.5,
        "zoom": 0.035, "flash": 0, "shake": 0,
        "transitions": [("fade", 2), ("fade", 2), ("fade", 24)],
        "drop": ("fade", 2), "repeat": 1, "shots": 0.4, "killfeed": 1, "guncam": ("replay", "rifle"),
        "color": f"{grade(1.05, 0.88)},colorbalance=bs=0.04:rh=0.03:bh=-0.03",
        "sharpen": "unsharp=5:5:0.3", "vignette": "vignette=PI/6"},
}

# Effects that can be switched off. Each name is also the preset key it controls.
EFFECTS = {"speed": "Speed changes", "shutter": "Motion blur", "zoom": "Zoom on kills", "shake": "Shake on kills",
           "flash": "White flashes", "transitions": "Transitions", "color": "Colour grade", "sharpen": "Sharpening",
           "vignette": "Dark corners", "shots": "Gunshot sounds",
           "killfeed": "Killfeed on vertical", "guncam": "Gun cam on the drop"}
# How a clip can use a free camera (guncam.py). A preset's "guncam" is what the drop clip gets, as (shape, angle).
SHAPES = {"pov": "First person", "whole": "Gun cam", "switch": "Gun cam from the kill", "replay": "Replay after"}
REPLAY_AFTER = 1.0  # seconds of a replay after its kill
CUT = ("fade", 2)
# The ordinary transitions, by the name the timeline offers them under: ffmpeg's xfade name and frames.
ORDINARY = {"cut": CUT, "dissolve": ("fade", 24), "white": ("fadewhite", 10), "slide": ("smoothleft", 16),
            "rise": ("smoothup", 16), "zoom": ("zoomin", 16), "blur": ("hblur", 16)}
FORMATS = ("landscape", "vertical")
MIN_SECONDS, MAX_SECONDS = 61, 90  # a little over a minute, so rounding never drops an upload below it
# Where CS2 draws the killfeed at 1080p: right edge, highest and lowest line, row distance, most rows to show.
# shortcut: measured with this machine's HUD settings, other HUD scales need other numbers
FEED_RIGHT, FEED_TOP, FEED_BOTTOM, FEED_STEP, FEED_ROWS = 1642, 172, 400, 34, 5
FEED_H = FEED_STEP * FEED_ROWS
FEED_WIDTH, FEED_Y = 720, 250  # part of the row shown on vertical, and how far down (below TikTok's tabs)


def preset_without(name, off=(), timing=None):
    """A preset with some effects switched off, and its own timing unless another is given."""
    timing = timing or PRESETS[name]["timing"]
    preset = {**PRESETS[name], **TIMINGS[timing], "timing": timing, **dict.fromkeys(off, 0)}
    preset["moves"] = [] if "transitions" in off else [m for m in moves.MOVES if m not in off]
    if "transitions" in off:
        preset.update(transitions=[CUT], drop=CUT)
    elif "flash" in off:
        preset["transitions"] = [t for t in preset["transitions"] if t[0] != "fadewhite"]
        if preset["drop"][0] == "fadewhite":
            preset["drop"] = preset["transitions"][0]
    return preset


# --- Music ---------------------------------------------------------------

def decode(path, rate, channels, start=0.0, duration=None):
    cut = ["-ss", f"{start:.4f}"] + (["-t", f"{duration:.4f}"] if duration else [])
    raw = subprocess.run([csdm.FFMPEG, "-v", "error", *cut, "-i", str(path), "-vn", "-f", "f32le",
                          "-ac", str(channels), "-ar", str(rate), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, channels)


def tidy_beats(beats, duration):
    """Fill gaps, extend to both ends of the song, and smooth out the tracker's 20 ms steps."""
    period = float(np.median(np.diff(beats)))
    filled = [beats[0]]
    for b in beats[1:]:
        n = max(round((b - filled[-1]) / period), 1)
        filled.extend(np.linspace(filled[-1], b, n + 1)[1:])
    filled = np.array(filled)
    smooth = [np.polyval(np.polyfit(np.arange(lo, hi) - i, filled[lo:hi], 1), 0)
              for i in range(len(filled)) for lo, hi in [(max(i - 4, 0), min(i + 5, len(filled)))]]
    period = (smooth[-1] - smooth[0]) / (len(smooth) - 1)  # the median above is only good to 20 ms
    return np.concatenate([np.arange(smooth[0] - period, 0, -period)[::-1], smooth,
                           np.arange(smooth[-1] + period, duration, period)])


def analyse_music(path):
    """Beat times, which beats start a bar, and the drop (all as beat indexes)."""
    cache = Path(f"{path}.beats.json")
    if cache.exists():
        return json.loads(cache.read_text())
    from beat_this.inference import Audio2Beats  # slow import, only needed for new tracks
    sr = 22050
    y = decode(path, sr, 1)[:, 0]
    duration = len(y) / sr
    beats, downbeats = Audio2Beats(checkpoint_path=str(csdm.model("beat_this-final0.ckpt")), device="cpu", dbn=False)(y.copy(), sr)
    if len(beats) < 32 or len(downbeats) < 8:
        raise ValueError("No steady beat was found in this track, or it is too short")
    beats = tidy_beats(beats, duration)
    bars = sorted({int(np.abs(beats - d).argmin()) for d in downbeats})

    level = np.array([np.sqrt(np.mean(y[int(beats[a] * sr):int(beats[b] * sr)] ** 2)) for a, b in zip(bars, bars[1:])])
    jump = [level[i:i + 4].mean() - level[i - 4:i].mean() for i in range(4, len(level) - 4)]
    drop = bars[4 + int(np.argmax(jump))] if jump else bars[0]

    peaks = np.abs(y[:len(y) // 1200 * 1200]).reshape(1200, -1).max(axis=1)
    info = {"bpm": round(60 / float(np.median(np.diff(beats))), 1), "duration": duration, "bars": bars, "drop": drop,
            "beats": [round(float(b), 4) for b in beats],
            "peaks": [round(float(p), 3) for p in peaks / max(peaks.max(), 1e-6)]}
    cache.write_text(json.dumps(info))
    return info


# --- Planning ------------------------------------------------------------

def gap_beats(seconds, beat, preset):
    """How many beats the footage between two kills gets, or None if it is too short to slow down that far."""
    fits = [n for n in (1, 2, 3, 4, 5, 6, 7, 8, 12, 16) if preset["min"] <= seconds / (n * beat) <= preset["max"]]
    if not fits:
        half = seconds / (0.5 * beat)
        return 0.5 if preset["min"] <= half <= preset["max"] else None
    return min(fits, key=lambda n: abs(np.log(seconds / (n * beat) / preset["speed"])))


def plan_shot(shot, beat, preset, on_drop=False, phase=0, enter=None, leave=None):
    """Beat offsets and source seconds of the cut, each kill and the next cut. The next cut starts a bar.

    phase: beats since the last bar started. enter: seconds before the first kill to start at, if that fits.
    leave: where to cut to the next clip, if not at the start of a bar: "kill" for right after the last kill, or a
    moment in seconds after it. Returns None if it cannot leave like that.
    """
    kills = [csdm.seconds(shot, t) for t in shot["kills"]]
    length = (shot["end"] - shot["start"]) / TICK
    if not preset["speed"]:
        return plan_real_time(kills, length, beat, BAR if on_drop else preset["lead"])
    pinned, offsets = [kills[0]], [0]
    for k in kills[1:]:
        n = gap_beats(k - pinned[-1], beat, preset)
        if n:  # otherwise the kill is too close to the last one to get its own beat
            pinned.append(k)
            offsets.append(offsets[-1] + n)

    max_lead, max_tail = kills[0] - HANDLE, max(length - kills[-1] - HANDLE, 0.1)
    tail_from = pinned[-1]
    max_tail += kills[-1] - tail_from
    steady = lambda source, n: 0.5 <= source / (n * beat) <= 2.5
    if on_drop:
        lead = -phase % BAR
        lead += BAR * (lead < 1.5)
    else:
        lead = preset["lead"] - phase % 1  # the kill is on a beat, even when the cut is not
    if enter and not on_drop:
        lead = min((lead + n for n in (-1, 0, 1, 2) if lead + n >= 1.5),
                   key=lambda n: abs(np.log(enter / (n * beat) / preset["lead_speed"])))
    enter = enter if enter and enter <= max_lead and steady(enter, lead) else None
    tail = -(phase + lead + offsets[-1]) % BAR or BAR
    while not on_drop and not enter and not leave and tail > 1 and tail * beat * preset["min"] > max_tail:
        lead, tail = lead + 1, tail - 1  # not enough footage after the kill, show more before it
    lead_src = enter or min(max_lead, lead * beat * preset["lead_speed"])
    tail_src = min(max_tail, max(tail * beat * 0.9, kills[-1] - tail_from + 0.2))
    if leave and tail_from != kills[-1]:
        return None
    if leave == "kill":  # the transition runs from the kill to the next beat, or half of that in slow songs
        tail = 0.5 if beat <= 0.5 else 0.25
        tail_src = tail * beat * preset["kill"]
    elif leave:
        tail = next((n for n in (tail, tail + BAR) if steady(leave, n)), None)
        tail_src = leave
        if not tail:
            return None
    beats = [0] + [lead + o for o in offsets] + [lead + offsets[-1] + tail]
    source = [kills[0] - lead_src, *pinned, tail_from + tail_src]
    return {"beats": beats, "source": source, "kills": kills}


def plan_real_time(kills, length, beat, want_lead):
    """Like plan_shot at normal speed: both cuts and the first kill are on a beat, later kills fall where they fall."""
    first, before = kills[0], kills[0] - HANDLE
    after, needed = length - first - HANDLE, kills[-1] - first + 0.2
    fits = [(total % BAR != 0, total % 2 != 0, abs(lead - want_lead), total, lead)
            for lead in range(1, int(before / beat) + 1)
            for total in range(lead + 1, lead + int(after / beat) + 1) if (total - lead) * beat >= needed]
    if fits:
        *_, total, lead = min(fits)
    else:  # shortcut: too little footage for whole beats (the player died right away), so this clip's end runs slower
        lead = max(min(int(before / beat), want_lead), 1)
        total = lead + int(np.ceil(needed / beat))
    pinned = [first]
    for k in kills[1:]:
        if k - pinned[-1] > 0.1:
            pinned.append(k)
    return {"beats": [0] + [lead + (k - first) / beat for k in pinned] + [total], "kills": kills,
            "source": [max(first - lead * beat, 0), *pinned, first + min((total - lead) * beat, after)]}


def fits(a, b, preset):
    """The transitions from clips (moves.py) that fit between two clips. They read the first-person picture, so none
    leave a clip that ends on a free camera, or enter one that starts on it."""
    if a.get("camera") or (b.get("camera") or {}).get("shape") in ("whole", "replay"):
        return []
    return moves.options(a, b, preset)


def with_cameras(order, best, preset):
    """The clips with their free camera, if any, as clip["camera"] = {"shape", "angle"}, and a replay after each clip
    that has one. preset["cams"] holds what was chosen by hand, by clip id; otherwise the drop clip gets preset["guncam"]."""
    out = []
    for c in order:
        cam = preset.get("cams", {}).get(c["id"])
        if cam is None and c["id"] == best["id"] and preset.get("guncam"):
            cam = dict(zip(("shape", "angle"), preset["guncam"]))
        if not cam or cam["shape"] == "pov":
            out.append(c)
        elif cam["shape"] == "replay":
            last = c["kills"][-1]
            out += [c, {**c, "id": f"{c['id']}~replay", "parent": c["id"], "kills": [last],
                        "end": min(c["end"], last + round(REPLAY_AFTER * TICK)), "score": 0, "camera": cam}]
        else:
            out.append({**c, "camera": cam})
    return out


def line_up(order, best, beat, preset):
    """Plan every clip and the transitions between them, without a place in the song yet."""
    shots, used, phase, enter, recent, repeat = [], Counter(), 0, None, [], preset["repeat"]
    fits_ = [fits(a, b, preset) for a, b in zip(order, order[1:])] + [[]]
    chances = Counter(kind for kinds in fits_ for kind in kinds)
    for n, (clip, after) in enumerate(zip(order, [*order[1:], None])):
        # Repeats are spread over the video, and the radar is only flown over once.
        kinds = [k for k in fits_[n] if k not in recent[-1:] and used[k] < (1 if k == "radar" else repeat)
                 and used[k] <= repeat * n / len(order)]
        on_kill = sum(used[k] for k in moves.ON_KILL)
        if "kill_cuts" in preset and not on_kill < preset["kill_cuts"] * (n + 1) / len(order):
            kinds = [k for k in kinds if k not in moves.ON_KILL]
        if len(recent) >= repeat and all(recent[-repeat:]):
            kinds = []  # an ordinary one now and then, so they stay special
        wanted = after and preset.get("cuts", {}).get(f"{clip['id']}>{after['id']}", "white" if after.get("parent") else None)
        if wanted in ORDINARY:
            kinds = []
        elif wanted in fits_[n]:
            kinds = [wanted]  # chosen by hand: it does not have to wait its turn
        for kind in [*sorted(kinds, key=lambda k: (used[k], chances[k])), None]:
            leave = "kill" if kind in moves.ON_KILL else None
            if kind == "flick":
                leave = clip["offers"]["leave"][0] - csdm.seconds(clip, clip["kills"][-1])
            shot = plan_shot(clip, beat, preset, clip["id"] == best["id"], phase, enter, leave)
            if shot:
                break
        shots.append({**shot, "leave": kind, "pick": wanted if wanted in ORDINARY else None})
        used[kind] += 1
        recent.append(kind)
        enter = moves.entry(kind, clip, after) if kind else None
        phase = (phase + shot["beats"][-1]) % BAR
    return shots


def plan(clips, music, preset, drop, keep_order=False, known=None):
    """Pin every cut and kill to a beat, with the best clip on the drop. Returns None if the song has no room there.

    clips: [{"id", "score", "order", "start", "end", "kills"}]. Without keep_order the second best clip closes
    and the rest play in the order they happened. known keeps what line_up found, for trying the same clips again.
    """
    known = {} if known is None else known
    beats = music["beats"]
    beat = float(np.median(np.diff(beats)))
    ranked = sorted(clips, key=lambda c: -c["score"])
    best, closer, rest = ranked[0], ranked[1:2], sorted(ranked[2:], key=lambda c: c["order"])

    if keep_order:
        orders = [clips]
    else:
        middle = len(rest) / 2
        orders = [rest[:k] + [best] + rest[k:] + closer
                  for k in sorted(range(len(rest) + 1), key=lambda k: abs(k - middle))]
    for order in orders:
        order = with_cameras(order, best, preset)
        ids = tuple(c["id"] for c in order)
        if ids not in known:
            known[ids] = line_up(order, best, beat, preset)
        before = next(i for i, c in enumerate(order) if c["id"] == best["id"])
        at = drop - known[ids][before]["beats"][1] - sum(s["beats"][-1] for s in known[ids][:before])
        if at >= 0 and at + sum(s["beats"][-1] for s in known[ids]) < len(beats) - 1:
            break
    else:
        return None

    shots, styles = [], 0
    for c, p in zip(order, known[ids]):
        p = dict(p)
        p["times"] = [float(np.interp(at + b, range(len(beats)), beats)) for b in p["beats"]]
        at += p["beats"][-1]
        p.update(id=c["id"], length=(c["end"] - c["start"]) / TICK, drop=c["id"] == best["id"], transition=None,
                 camera=c.get("camera"), parent=c.get("parent"))
        if shots and (kind := shots[-1]["leave"]):
            length = moves.LENGTH.get(kind) or 2 * round((p["times"][0] - shots[-1]["times"][-2]) * OUT_FPS)
            if kind == "radar":  # neither kill may happen during the flight
                room = min(p["times"][1] - p["times"][0], shots[-1]["times"][-1] - shots[-1]["times"][-2])
                length = 2 * max(min(int(room * OUT_FPS) - 2, length // 2), 8)
            p["transition"] = (kind, length)
        elif shots and shots[-1]["pick"]:
            p["transition"] = ORDINARY[shots[-1]["pick"]]
        elif shots and c["id"] == best["id"]:
            p["transition"] = preset["drop"]
        elif shots:
            p["transition"] = preset["transitions"][styles % len(preset["transitions"])]
            styles += 1
        shots.append(p)
    return {"shots": shots, "start": shots[0]["times"][0], "end": shots[-1]["times"][-1]}


def kind_of(transition):
    """The name the timeline shows a planned transition under."""
    name, frames = transition
    return name if name in moves.MOVES else "cut" if frames <= 2 else next(k for k, (n, _) in ORDINARY.items() if n == name)


def draft(clips, music, preset, drop=None, order=None):
    """Choose clips for one video of at least MIN_SECONDS. preset["cuts"] can hold the transitions chosen by hand,
    as {"first clip id>second clip id": a name from ORDINARY or moves.MOVES}.

    clips is everything that may be used. Without an order the best clips are taken until the video is long enough,
    and the others are left for the next one. A given order is kept, and only filled up when it is too short.
    Clips marked "reused" are only taken when the others are not enough.
    Returns a timeline with "seconds", or None when nothing fits the song.
    """
    ranked = sorted(clips, key=lambda c: (c.get("reused", False), -c["score"]))  # fresh clips first
    chosen = [c for i in order or [] for c in clips if c["id"] == i]
    spare = [c for c in ranked if c not in chosen]
    keep = bool(chosen)
    known = {}
    bars = [drop] if drop is not None else sorted(music["bars"], key=lambda b: abs(b - music["drop"]))
    if not chosen and spare:
        chosen.append(spare.pop(0))
    line = None
    while chosen:
        attempt = next((found for b in bars if (found := plan(chosen, music, preset, b, keep, known))), None)
        if not attempt:
            break  # no room for more in this song
        # replays show footage twice, so they do not count towards the minute
        replays = sum(s["times"][-1] - s["times"][0] for s in attempt["shots"] if s["parent"])
        line = {**attempt, "seconds": attempt["end"] - attempt["start"] - replays}
        if line["seconds"] >= MIN_SECONDS or not spare:
            break
        at = len(chosen) - keep  # in a chosen order, the last clip stays last, and two clips joined by hand stay joined
        while keep and at > 1 and f"{chosen[at - 1]['id']}>{chosen[at]['id']}" in preset.get("cuts", {}):
            at -= 1
        chosen.insert(at, spare.pop(0))
    if line and line["seconds"] < MIN_SECONDS and "kill_cuts" not in preset:
        # Cutting on the kill makes clips shorter, and a full minute matters more: use as many of them as it allows.
        count = sum(b["transition"][0] in moves.ON_KILL for b in line["shots"][1:])
        attempt = lambda limit: draft(clips, music, {**preset, "kill_cuts": limit}, drop, order)
        if count and (without := attempt(0))["seconds"] >= MIN_SECONDS:
            return next((found for n in range(count - 1, 0, -1) if (found := attempt(n))["seconds"] >= MIN_SECONDS), without)
    if line:
        by_id = {c["id"]: c for c in chosen}
        for a, b in zip(line["shots"], line["shots"][1:]):
            kind, n = b["transition"]
            if kind in moves.MOVES:
                t = (transition_start(b) + np.arange(n + 1)) / OUT_FPS
                at = [np.clip(remap(s, preset, t), 0, s["length"]) for s in (a, b)]
                b["steps"] = moves.frames(kind, n, by_id[a["id"]], by_id[b["id"]], *at, preset["flash"])
                b["radar"] = by_id[b["id"]]["map"] if kind == "radar" else None
    return line


def transition_start(shot):
    """The output frame at which the transition into this shot starts."""
    return round(shot["times"][0] * OUT_FPS) - shot["transition"][1] // 2


def speeds(a, b, distance, preset, at):
    """Speed at each moment of one stretch between two pinned points, covering `distance` source seconds.

    a, b: seconds since the kill before and until the kill after, infinite next to a cut. The footage runs at cruise
    speed and slows down at the kills. What is left over is made up in one burst, only as long as it has to be, with
    its middle `at` this far through the stretch.
    """
    t = np.arange(len(a)) * STEP
    ramps = preset["hold"] + preset["ease"]
    sides = int(np.isfinite(a[0])) + int(np.isfinite(b[-1]))  # kills next to this stretch, always 1 or 2
    squeeze = min(1, t[-1] / ramps / sides)  # shorter ramps where the kills are close together
    smooth = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    away = smooth((np.minimum(a, b) / squeeze - preset["hold"]) / preset["ease"])  # 0 at a kill, 1 clear of it
    covered = lambda v: (v.sum() - (v[0] + v[-1]) / 2) * STEP
    crawl = np.full(len(a), preset["kill"])
    base = crawl + (preset["cruise"] - preset["kill"]) * away
    if distance <= covered(base):  # little footage for this much music: less speed between the kills
        if distance <= covered(crawl):
            return crawl * distance / covered(crawl)
        return crawl + (base - crawl) * (distance - covered(crawl)) / covered(base - crawl)
    burst = lambda half: (preset["burst"] - preset["cruise"]) * away * smooth((half - np.abs(t - at * t[-1])) / preset["ease"])
    # at least one step wide, so there is always something to scale; at `high` the burst fills the whole stretch
    low, high = STEP, t[-1] + preset["ease"]
    for _ in range(30):
        half = (low + high) / 2
        low, high = (half, high) if covered(base + burst(half)) < distance else (low, half)
    extra = burst(high)
    return base + extra * (distance - covered(base)) / covered(extra)


def remap(shot, preset, t):
    """Source seconds for music times t. Hits every pinned kill and cut exactly and never runs backwards."""
    times, source = shot["times"], shot["source"]
    grid, position, last = [], [], len(times) - 2
    for i, (start, end) in enumerate(zip(times, times[1:])):
        n = max(round((end - start) / STEP), 2)
        since = np.linspace(0, n * STEP, n + 1)
        distance, scale = source[i + 1] - source[i], (end - start) / (n * STEP)
        if preset["speed"]:
            never = np.full(n + 1, np.inf)
            at = 0 if i == 0 else 1 if i == last else preset["at"]  # fast in from a cut, and fast out into the next
            v = speeds(since if i else never, since[::-1] if i < last else never, distance / scale, preset, at)
        else:
            v = np.ones(n + 1)
        done = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2)])
        grid.append(start + since * scale)
        position.append(source[i] + distance * done / done[-1])
    # Transitions run past the cuts: keep the speed, but no faster than the spare footage there allows.
    slope = lambda k: (position[k][1 if k == 0 else -1] - position[k][0 if k == 0 else -2]) / (grid[k][1] - grid[k][0])
    before = min(slope(0), source[0] / OVERRUN)
    after = min(slope(-1), max(shot["length"] - source[-1], 0) / OVERRUN)
    return (np.interp(t, np.concatenate(grid), np.concatenate(position))
            + np.minimum(t - times[0], 0) * before + np.maximum(t - times[-1], 0) * after)


def curve(shot, preset):
    """remap() once per output frame, starting OVERRUN before the cut, for the browser."""
    frames = int(np.ceil((shot["times"][-1] - shot["times"][0] + 2 * OVERRUN) * OUT_FPS))
    return remap(shot, preset, shot["times"][0] - OVERRUN + np.arange(frames + 1) / OUT_FPS).round(4).tolist()


# --- Rendering -----------------------------------------------------------

# NVENC: about twice as fast as x264 veryfast at the same quality, files ~30% bigger. Needs NVIDIA driver 610+.
COLOR = ["-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-color_range", "tv"]
ENCODE = ["-c:v", "h264_nvenc", "-tune", "hq", "-rc", "vbr", "-b:v", "0", *COLOR]


def motion(raw, shot, preset, t0, k):
    """Zoom punch, shake and flash after each kill, on frame k (from 0) of a part that starts t0 seconds into the
    video. Only the game picture moves, not the killfeed strips below it. Done here, not in ffmpeg, because its
    perspective and eq filters are GPL-only. ui/app/utils/preview.js draws the same from the same numbers."""
    hits = np.round([float(t) - t0 for t in [*shot.get("echo", []), *shot["times"][1:-1]]], 4)
    now = k / OUT_FPS
    pulse = lambda rate: float(np.exp(-rate * (now - hits[hits <= now])).sum())
    h = len(raw) * 2 // 3 // W
    if preset["zoom"] or preset["shake"]:
        hit = min(1.3, pulse(6))
        # shaking needs a little zoom, or the picture edge would show; the shake fades with it, so it never gets there
        zoom = (1 - 1 / (1 + max(preset["zoom"], 0.02 if preset["shake"] else 0) * hit)) / 2
        dx, dy = (preset["shake"] * hit * np.sin((k + 1) * f) for f in (2.1, 2.9))
        if max(W * zoom, abs(dx), abs(dy)) > 0.01:  # less would not move a pixel
            scale = 1 - 2 * zoom  # of the picture's part that fills the frame: an axis-aligned zoom, plus the shake
            raw = raw.copy()
            planes = [(raw[:H * W].reshape(H, W), 1), *((c, 2) for c in raw[h * W:].reshape(2, h // 2, W // 2)[:, :H // 2])]
            for plane, sub in planes:
                to = np.float32([[scale, 0, (W * zoom + dx) / sub], [0, scale, (H * zoom + dy) / sub]])
                plane[:] = cv2.warpAffine(plane, to, plane.shape[::-1], flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                                          borderMode=cv2.BORDER_REPLICATE)
    if preset["flash"] and (bright := preset["flash"] * min(1, pulse(14))):
        raw = raw.copy()
        luma = raw[:H * W].reshape(H, W)
        # eq's own rounding: it keeps brightness as a 32-bit float, then works in whole steps of 1/200
        luma[:] = cv2.add(luma, int(100 * float(np.float32(bright)) + 100) * 511 // 200 - 256)
    return raw


def look(preset):
    return ",".join(preset[k] for k in ("color", "sharpen", "vignette") if preset[k]) or "null"


def find_kills(red, before=()):
    """The player's own killfeed rows in a frame's red plane, as (top, bottom, left) with top and bottom inclusive.

    CS2 outlines the player's own kills in red, so a row is a pair of red lines of the same length, one plate height
    apart, with something less red in between. Rows slide when old ones expire, so they can be at any height.
    Rows found in the frame before are kept on red backgrounds, as long as their outline still stands out.
    """
    right, first = FEED_RIGHT // 2 - 1, FEED_TOP // 2
    area = red[first:FEED_BOTTOM // 2, :right - 4][:, ::-1] > 146  # the last 4 columns are the rounded corner
    length = np.where(area.all(axis=1), 9999, area.argmin(axis=1)) + 4
    lines = (length >= 60) & (length <= FEED_WIDTH // 2)
    found, y = [], 0
    while y < len(lines) - 14:
        ends = [e for e in range(y + 13, min(y + 18, len(lines))) if lines[e] and abs(length[e] - length[y]) <= 4]
        if lines[y] and ends:
            left = right - int(max(length[y], length[ends[0]]))
            if red[first + y + 5:first + y + 11, left + 3:left + 9].mean() < 146:
                found.append((first + y, first + ends[-1], left))
                y = ends[-1] + 1
                continue
        y += 1
    for top, bottom, left in before:
        if all(bottom < t or top > b for t, b, _ in found):
            inside = red[top + 5:top + 11, left + 3:right - 4].mean()
            if min(red[line, left + 3:right - 4].mean() for line in (top, bottom)) > inside + 8:
                found.append((top, bottom, left))
    return sorted(found)[-FEED_ROWS:]


def with_killfeed(frame, rows):
    """A raw yuv420p frame with two strips added below it: the player's own killfeed rows, centred, and their mask.

    rows holds what was found in the frame before and is updated; start a clip with an empty list.
    """
    frame = frame.copy()
    planes = [frame[:W * H].reshape(H, W), *frame[W * H:].reshape(2, H // 2, W // 2)]
    strips = [np.zeros((FEED_H, W), np.uint8), *np.full((2, FEED_H // 2, W // 2), 128, np.uint8)]
    mask = np.zeros((FEED_H, W), np.uint8)
    right = FEED_RIGHT // 2
    rows[:] = find_kills(planes[2], rows)
    for n, (top, bottom, left) in enumerate(rows):
        width, height, out, y = right - left, bottom - top + 1, (W // 2 - right + left) // 2, n * FEED_STEP // 2
        height = min(height, FEED_STEP // 2)
        for strip, plane, scale in zip(strips, planes, (2, 1, 1)):
            strip[scale * y:scale * (y + height), scale * out:scale * (out + width)] = \
                plane[scale * top:scale * (top + height), scale * left:scale * right]
        # the outline can start on the second of the two picture lines that share a colour line
        mask[2 * y + 1:2 * (y + height) - 1, 2 * out:2 * (out + width)] = 255
        # A long row reaches into the vertical crop, where it would show a second time, cut off. Cover that bit
        # with a mirror image of the picture next to it.
        poke = (W + 608) // 4 - left + 2
        if poke > 0:
            for plane, scale in zip(planes, (2, 1, 1)):
                part = plane[scale * top:scale * (bottom + 1)]
                at, size = scale * (left - 1), scale * poke
                part[:, at:at + size] = part[:, at - size:at][:, ::-1].copy()
    grey = np.full((FEED_H // 2, W // 2), 128, np.uint8)
    return np.concatenate([planes[0].ravel(), strips[0].ravel(), mask.ravel(), planes[1].ravel(), strips[1].ravel(),
                           grey.ravel(), planes[2].ravel(), strips[2].ravel(), grey.ravel()])


def picture(preset, vertical):
    """The filter graph from raw frames, already moved by motion(), to the finished look."""
    if not vertical:
        return look(preset)
    to_vertical = f"crop=608:1080,scale=1080:1920:flags=lanczos,setsar=1,{look(preset)}"
    if not preset["killfeed"]:
        return to_vertical
    return (f"split=3[game][feed][mask];[game]crop={W}:{H}:0:0,{to_vertical}[base];"
            f"[feed]crop={FEED_WIDTH}:{FEED_H}:{(W - FEED_WIDTH) // 2}:{H}[rows];"
            f"[mask]crop={FEED_WIDTH}:{FEED_H}:{(W - FEED_WIDTH) // 2}:{H + FEED_H},format=gray[alpha];"
            f"[rows][alpha]alphamerge,scale=1080:-2:flags=lanczos[plates];[base][plates]overlay=0:{FEED_Y}")


def source_frames(shot, preset, first, last):
    """Raw yuv420p pictures for output frames first..last-1 (frame 0 is music time 0), time remapped and motion blurred."""
    t = np.arange(first, last + 1) / OUT_FPS
    src = np.clip(remap(shot, preset, t), 0, shot["length"]) * SRC_FPS
    begin = max(int(src[0]) - 1, 0)
    size = W * H * 3 // 2
    reader = subprocess.Popen([csdm.FFMPEG, "-v", "error", "-ss", f"{begin / SRC_FPS:.5f}", "-i", str(shot["clip"]),
                               "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE)
    frames, read = deque(), begin  # frames[-1] is source frame read-1
    try:
        for i in range(last - first):
            lo = max(int(src[i]), begin)
            hi = max(int(src[i] + (src[i + 1] - src[i]) * preset["shutter"]), lo + 1)
            while read < hi:
                raw = reader.stdout.read(size)
                if len(raw) < size:
                    break  # end of the clip: hold the last frame
                frames.append(np.frombuffer(raw, np.uint8))
                read += 1
            if not frames:
                raise RuntimeError(f"Recorded clip has no usable frames: {Path(shot['clip']).name}")
            while len(frames) > 1 and read - len(frames) < lo:
                frames.popleft()
            pick = list(frames)[:hi - lo]
            if len(pick) == 1:
                yield pick[0]
            else:
                total = np.zeros(size, np.uint16)
                for f in pick:
                    total += f
                yield ((total + len(pick) // 2) // len(pick)).astype(np.uint8)
    finally:
        reader.kill()
        reader.wait()


def full_colour(raw):
    """The game picture of a raw yuv420p frame (with or without killfeed strips) as one H x W x 3 array."""
    h = len(raw) * 2 // 3 // W
    u, v = raw[h * W:].reshape(2, h // 2, W // 2)[:, :H // 2]
    return cv2.merge([raw[:H * W].reshape(H, W), *(cv2.resize(c, (W, H), interpolation=cv2.INTER_NEAREST) for c in (u, v))])  # put_back() undoes this exactly


def put_back(raw, image):
    """A copy of a raw frame with another game picture."""
    raw = raw.copy()
    h = len(raw) * 2 // 3 // W
    raw[:H * W] = image[:, :, 0].ravel()
    raw[h * W:].reshape(2, h // 2, W // 2)[:, :H // 2] = [cv2.resize(image[:, :, i], (W // 2, H // 2), interpolation=cv2.INTER_AREA) for i in (1, 2)]
    return raw


def render_shot(shot, preset, first, last, out, vertical, before=None):
    """Write output frames first..last-1. They begin with the transition out of the shot `before`, if one is given."""
    color = ["-colorspace", "bt709", "-color_range", "tv"]
    feed = vertical and preset["killfeed"]
    kind, length = shot["transition"] if before else (None, 0)
    if before:
        shot = {**shot, "echo": before["times"][1:-1]}  # its last kill still shakes the picture
        # These start from the picture at the kill and keep it, so the outline and the flash stay in place.
        old = source_frames(before, preset, first, first + (1 if kind in moves.HOLD else length))
        art = moves.art(kind, before["art"], shot["radar"])
        if isinstance(art, str):
            art = cv2.imread(art, cv2.IMREAD_GRAYSCALE)
    writer = subprocess.Popen([csdm.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", *color,
                               "-s", f"{W}x{H + 2 * FEED_H if feed else H}", "-r", str(OUT_FPS), "-i", "-", "-vf",
                               picture(preset, vertical), *ENCODE, "-preset", "p1", "-cq", "14", str(out)],
                              stdin=subprocess.PIPE)
    rows, old_rows, previous = [], [], None
    try:
        for k, image in enumerate(source_frames(shot, preset, first, last)):
            image = with_killfeed(image, rows) if feed else image
            if k < length:
                if (fresh := next(old, None)) is not None:
                    previous = with_killfeed(fresh, old_rows) if feed else fresh
                mixed = moves.blend(kind, shot["steps"], k, full_colour(previous), full_colour(image), art,
                                    (600, 1320) if vertical else (0, W))  # the vertical crop, and some for zoom and shake
                image = put_back(previous if k < length / 2 else image, mixed)
            writer.stdin.write(motion(image, shot, preset, first / OUT_FPS, k))
    finally:
        writer.stdin.close()
        failed = writer.wait()
    if failed:
        raise RuntimeError("ffmpeg failed while rendering a clip")


def mix_audio(timeline, music_path, preset):
    """Music plus each kill's gunshot at its original speed."""
    start, seconds = timeline["start"], timeline["end"] - timeline["start"]
    mix = np.zeros((int(seconds * SR), 2), np.float32)
    song = decode(music_path, SR, 2, start, seconds)[:len(mix)]
    mix[:len(song)] = song * 0.85
    for shot in timeline["shots"]:
        for src, when in zip(shot["source"][1:-1], shot["times"][1:-1]):
            begin = max(src - 0.15, 0)
            sound = decode(shot["clip"], SR, 2, begin, 0.75).copy()
            ramp = np.minimum(np.linspace(0, len(sound) / SR / 0.05, len(sound)), 1)
            fade = np.minimum(np.linspace(len(sound) / SR / 0.4, 0, len(sound)), 1)
            at = int((when - (src - begin) - start) * SR)
            sound = sound[max(-at, 0):len(mix) - max(at, 0)]
            mix[max(at, 0):max(at, 0) + len(sound)] += sound * (ramp * fade)[-len(sound) or None:, None][:len(sound)] \
                * preset["shots"]
    return mix


def run_ffmpeg(args, seconds, report):
    """Run ffmpeg and report how far it is, from 0 to 1."""
    p = subprocess.Popen([csdm.FFMPEG, "-v", "error", "-y", "-progress", "pipe:1", *args], stdout=subprocess.PIPE, text=True)
    for line in p.stdout:
        key, _, value = line.strip().partition("=")
        if key == "out_time_us" and value.isdigit():
            report(min(int(value) / 1e6 / seconds, 1))
    if p.wait():
        raise RuntimeError("ffmpeg failed. The terminal shows why.")


def render(timeline, music_path, preset, formats, work, out, progress=lambda text, **_: None):
    """Make the video in each format. Each shot of the timeline needs its recorded "clip" and the path of its "art"."""
    shots = timeline["shots"]
    first, last = (round(timeline[k] * OUT_FPS) for k in ("start", "end"))
    seconds = (last - first) / OUT_FPS
    # Each part starts where its transition starts. Ours are drawn into the new part, so the old one can stop there.
    ours = [bool(s.get("steps")) for s in shots]
    starts = [first] + [transition_start(s) for s in shots[1:]]
    overlap = [0] + [0 if mine else s["transition"][1] for s, mine in zip(shots[1:], ours[1:])]
    ends = [start + both for start, both in zip(starts[1:], overlap[1:])] + [last]
    sound = work / "mix.f32"
    mix_audio(timeline, music_path, preset).tofile(sound)

    videos = []
    for n, kind in enumerate(f for f in FORMATS if f in formats):
        report = lambda text, part: progress(text, fraction=(n + part) / len(formats))
        parts = [work / f"{kind}{i}.mp4" for i in range(len(shots))]
        with ThreadPoolExecutor(4) as pool:
            jobs = [pool.submit(render_shot, shot, preset, starts[i], ends[i], parts[i], kind == "vertical",
                                shots[i - 1] if ours[i] else None) for i, shot in enumerate(shots)]
            for done, job in enumerate(as_completed(jobs), 1):
                job.result()
                report("Adding effects", 0.5 * done / len(shots))

        graph, stream = [f"[{i}:v]settb=1/{OUT_FPS},setpts=N[v{i}]" for i in range(len(parts))], "v0"
        for i, shot in enumerate(shots[1:], 1):
            join = f"concat,settb=1/{OUT_FPS}" if ours[i] else (f"xfade={shot['transition'][0]}:duration={overlap[i] / OUT_FPS:.5f}"
                                                                f":offset={(starts[i] - first) / OUT_FPS:.5f}")
            graph.append(f"[{stream}][v{i}]{join}[x{i}]")
            stream = f"x{i}"
        graph += [f"[{stream}]fade=in:0:15,fade=out:st={seconds - 0.8:.3f}:d=0.8,format=yuv420p[v]",
                  f"[{len(parts)}:a]afade=in:d=0.25,afade=out:st={seconds - 1.2:.3f}:d=1.2,"
                  f"alimiter=limit=0.95:level=false:latency=true[a]"]
        inputs = [a for p in parts for a in ("-i", str(p))]
        videos.append(out.with_name(f"{out.name}-{kind}.mp4"))
        run_ffmpeg([*inputs, "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", str(sound), "-filter_complex",
                    ";".join(graph), "-map", "[v]", "-map", "[a]", *ENCODE, "-preset", "p5", "-cq", "23",
                    "-c:a", "aac", "-b:a", "256k", "-t", f"{seconds:.4f}", "-movflags", "+faststart", str(videos[-1])],
                   seconds, lambda part: report("Writing the video", 0.5 + 0.5 * part))
        for p in parts:
            p.unlink()
    return videos


# --- Preview -------------------------------------------------------------

def make_preview(clip, out):
    """Small copies of a recorded clip for the browser: video with the killfeed strips below, sound and a thumbnail."""
    size = W * H * 3 // 2
    reader = subprocess.Popen([csdm.FFMPEG, "-v", "error", "-i", str(clip), "-vf", "fps=60", "-f", "rawvideo", "-pix_fmt",
                               "yuv420p", "-"], stdout=subprocess.PIPE)
    small = Path(f"{out}.part.mp4")
    # a keyframe every 10 frames, so the browser can jump around quickly
    writer = subprocess.Popen([csdm.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s",
                               f"{W}x{H + 2 * FEED_H}", "-r", "60", "-i", "-", "-vf", "scale=960:-2", *ENCODE,
                               "-preset", "p4", "-cq", "28", "-g", "10", "-bf", "0", "-movflags", "+faststart",
                               str(small)], stdin=subprocess.PIPE)
    rows = []
    while len(raw := reader.stdout.read(size)) == size:
        writer.stdin.write(with_killfeed(np.frombuffer(raw, np.uint8), rows))
    writer.stdin.close()
    if reader.wait() or writer.wait():
        raise RuntimeError("Could not prepare the preview of a clip")
    subprocess.run([csdm.FFMPEG, "-v", "error", "-y", "-i", str(clip), "-vn", "-c:a", "copy", f"{out}.m4a"], check=True)
    subprocess.run([csdm.FFMPEG, "-v", "error", "-y", "-ss", "3", "-i", str(clip), "-frames:v", "1", "-vf",
                    "crop=1080:1080,scale=160:-2", f"{out}.jpg"], check=True)
    small.replace(f"{out}.mp4")  # last, so this file means everything is ready


# --- Smaller copies ------------------------------------------------------

def fit(megabytes, seconds):
    """Video and audio bitrate for a file size, and the largest picture that still looks fine at that bitrate."""
    total = megabytes * 8e6 * 0.97 / seconds  # 3% spare for the container and encoder drift
    audio = 160e3 if total > 3e6 else 96e3
    video = total - audio
    if video < 150e3:
        raise ValueError(f"This montage is too long for {megabytes} MB. Pick a larger size.")
    for short_side, fps in ((1080, 60), (720, 60), (720, 30), (540, 30), (360, 30)):
        if video >= 0.035 * short_side ** 2 * 16 / 9 * fps:
            break
    return video, audio, short_side, fps


def shrink(source, megabytes, work, progress=lambda text, **_: None):
    """A copy of a montage that is at most this many megabytes."""
    seconds = float(subprocess.run([csdm.FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(source)], capture_output=True, text=True, check=True).stdout)
    video, audio, short_side, fps = fit(megabytes, seconds)
    out = work / "small.mp4"
    scale = f"fps={fps},scale='if(gt(iw,ih),-2,{short_side})':'if(gt(iw,ih),{short_side},-2)':flags=lanczos"
    for attempt in range(3):
        # NVENC looks at each frame twice (multipass) to keep to the average bitrate; this loop catches an overshoot.
        # Not libx264 two-pass: x264 is GPL-only, and the app ships an LGPL ffmpeg.
        run_ffmpeg(["-i", str(source), "-vf", scale, "-c:v", "h264_nvenc", "-tune", "hq", "-preset", "p6", "-rc", "vbr",
                    "-multipass", "fullres", "-b:v", f"{video:.0f}", "-maxrate", f"{video * 1.5:.0f}",
                    "-bufsize", f"{video * 2:.0f}", *COLOR, "-c:a", "aac", "-b:a", f"{audio:.0f}",
                    "-movflags", "+faststart", str(out)], seconds, lambda part: progress("Making it smaller", fraction=part))
        size = out.stat().st_size / 1e6
        if size <= megabytes:
            return out
        video *= megabytes / size * 0.97
    raise RuntimeError(f"Could not get this montage under {megabytes} MB. Pick a larger size.")
