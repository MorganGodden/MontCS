"""Run: python test_edit.py"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

import csdm
import edit
import flight
import moves

ME, MATE, FOE = "1", "2", "3"


def kill(tick, rnd=1, killer=ME, victim=FOE, sides=(2, 3), **extra):
    flags = dict.fromkeys(["isKillerControllingBot", "isHeadshot", "isNoScope", "isThroughSmoke", "isKillerAirborne",
                           "isKillerBlinded", "penetratedObjects"], 0)
    return {"tick": tick, "roundNumber": rnd, "killerSteamId": killer, "victimSteamId": victim,
            "killerSide": sides[0], "victimSide": sides[1], "weaponName": "AK-47", **flags, **extra}


def clip(i, ticks, end=None):
    return {"id": str(i), "score": i, "order": i, "start": ticks[0] - 192, "end": end or ticks[-1] + 128, "kills": ticks}


def singles(n):
    return [clip(i, [1000 + 10 * i]) for i in range(n)]


def test_clips():
    clips = csdm.find_clips({"clutches": [], "kills": [
        kill(1000), kill(1100), kill(1100 + 7 * 64),                 # the third is far away, so it is a single
        kill(5000, 2, victim=MATE, sides=(2, 2)), kill(5050, 2),     # a team kill does not make it a double
        kill(6000, 3, isKillerControllingBot=1), kill(6050, 3),      # nor does a bot takeover
        kill(7000, 4, isHeadshot=1, isNoScope=1),                    # single, however fancy
        kill(8000, 5, isThroughSmoke=1), kill(9000, 6, penetratedObjects=1),
        kill(9500, 7), kill(9550, 7), kill(9580, 7, killer=FOE, victim=ME)]}, ME)  # dies right after
    assert [(c["round"], len(c["kills"])) for c in clips] == [(1, 2), (5, 1), (6, 1), (7, 2)]
    assert clips[-1]["end"] == 9598 and clips[0]["victims"] == [FOE, FOE]
    assert [len(b) for b in csdm.batches([{"start": i, "end": i + 640} for i in range(5)], 25)] == [2, 2, 1]


def test_timeline():
    rng = np.random.default_rng(1)
    for bpm in (70, 100, 128, 174):
        for preset in (edit.preset_without("velocity", timing=name) for name in edit.TIMINGS):
            beats = np.cumsum(rng.normal(60 / bpm, 0.004, 900))
            clips = []
            for i in range(9):
                ticks = np.cumsum([10000] + list(rng.integers(3, 384, rng.integers(0, 5)))).tolist()
                clips.append(clip(i, ticks, ticks[-1] + int(rng.integers(48, 129))))
            line = edit.plan(clips, {"beats": beats.tolist()}, preset, 200)
            assert len(line["shots"]) == 9 and sum(s["drop"] for s in line["shots"]) == 1
            assert line["shots"][0]["transition"] is None and all(s["transition"] for s in line["shots"][1:])
            for a, b in zip(line["shots"], line["shots"][1:]):
                assert a["times"][-1] == b["times"][0]
            for s in line["shots"]:
                if s["drop"]:
                    assert s["id"] == "8" and np.isclose(s["times"][1], beats[200])
                assert s["beats"][-1] % 4 == 0
                assert np.allclose(edit.remap(s, preset, np.array(s["times"])), s["source"])
                assert 0 <= s["source"][0] and s["source"][-1] <= s["length"]
                for when in s["times"][1:-1]:  # on a beat, or exactly between two
                    assert np.abs(np.concatenate([beats, (beats[1:] + beats[:-1]) / 2]) - when).min() < 1e-6
                t = np.arange(s["times"][0] - 0.2, s["times"][-1] + 0.2, 1 / 60)
                assert (np.diff(edit.remap(s, preset, t)) >= -1e-9).all(), "time ran backwards"


def test_speeds():
    """Between kills: slow on both, real time around them, and the dead time skipped in one short burst."""
    for name in edit.TIMINGS:
        preset = edit.preset_without("velocity", timing=name)
        shot = {"times": [0, 1, 4, 5], "source": [1, 2, 2 + 3 * 1.3, 8], "length": 9}
        t = np.arange(1, 4, 1 / 240)
        speed = np.diff(edit.remap(shot, preset, t)) * 240
        assert np.allclose(speed[[0, -1]], preset["kill"], atol=0.02)
        fast = np.flatnonzero(speed > preset["cruise"] + 0.05)
        assert (np.diff(fast) == 1).all(), "more than one burst"
        assert speed.max() <= preset["burst"] + 0.01
        # too little footage: only the part between the kills gets slower, until there is not even enough for that
        for average in (0.75, 0.3):
            shot["source"] = [1, 2, 2 + 3 * average, 8]
            speed = np.diff(edit.remap(shot, preset, t)) * 240
            assert speed.max() <= preset["cruise"] + 0.01 and np.isclose(speed[0], min(preset["kill"], average), atol=0.02)
        # a transition never runs out of footage
        assert edit.remap({**shot, "source": [0.1, 2, 5, 8.9]}, preset, np.array([-0.2, 5.2])).round(6).tolist()[0] >= 0
        assert edit.remap({**shot, "source": [0.1, 2, 5, 8.9]}, preset, np.array([5.2]))[0] <= 9 + 1e-6


def test_real_time():
    rng = np.random.default_rng(2)
    preset = edit.preset_without("velocity", ["speed"])
    for bpm in (60, 87, 128, 174):
        beats = np.arange(900) * 60 / bpm
        clips = [clip(i, [1000, 1000, 1000 + g]) for i, g in enumerate(rng.integers(1, 384, 12).tolist())]
        line = edit.plan(clips, {"beats": beats.tolist()}, preset, 200)
        assert any(s["drop"] and np.isclose(s["times"][1], beats[200]) for s in line["shots"])
        for s in line["shots"]:
            assert np.abs(beats - s["times"][1]).min() < 1e-6 and np.abs(beats - s["times"][-1]).min() < 1e-6
            assert (np.diff(s["times"]) > 0).all() and 0 <= s["source"][0] and s["source"][-1] <= s["length"]
            t = np.arange(s["times"][0], s["times"][-1], 1 / 60)
            assert np.allclose(np.diff(edit.remap(s, preset, t)) * 60, 1, atol=0.01), "not real time"


def test_one_minute_rule():
    music = {"beats": (np.arange(500) * 0.5).tolist(), "bars": list(range(0, 500, 4)), "drop": 200}
    preset = edit.preset_without("velocity")
    few, many = edit.draft(singles(10), music, preset), edit.draft(singles(80), music, preset)
    assert few["seconds"] < edit.MIN_SECONDS and len(few["shots"]) == 10  # never padded out
    assert edit.MIN_SECONDS <= many["seconds"] < edit.MIN_SECONDS + 5     # and no more clips than needed
    assert {int(s["id"]) for s in many["shots"]} == set(range(80 - len(many["shots"]), 80))  # the best ones
    assert edit.draft([], music, preset) is None
    # a chosen order is kept, and filled up without moving its last clip
    order = [str(i) for i in (5, 70, 3, 9)]
    ids = [s["id"] for s in edit.draft(singles(80), music, preset, order=order)["shots"]]
    assert ids[:3] == order[:3] and ids[-1] == "9" and len(ids) == len(many["shots"])
    # a song with too little room never yields a long enough video
    short = {"beats": music["beats"][:100], "bars": list(range(0, 100, 4)), "drop": 48}
    assert edit.draft(singles(80), short, preset)["seconds"] < edit.MIN_SECONDS


def offers(i):
    """A clip that offers every transition."""
    first, last = 2.9, 2.9 + i % 3
    track = [[t, 960 + 40 * t, 500, 60] for t in np.arange(0, 8, 0.1).tolist()]
    return {"last": track, "first": track, "ahead": True, "scoped": i % 4 == 0, "leave": [last + 0.9, 500 - 1000 * (i % 2)],
            "enter": [1.4, 500], "tone": [0.6, 0.6, 0.6],
            "view": [[t, 300 * (i % 7), 900 * (i % 3), 64, 90, 0] for t in range(9)], "gun": "AK-47", "held": "AK-47",
            "outline": [900, 500, 30], "flash": True, "cutout": True}


def test_moves():
    """Transitions made from the clips keep every kill on the beat, the video long enough and the footage in range."""
    clips = [{**clip(i, [1000, 1000 + 64 * (i % 3)] if i % 3 else [1000], 1000 + 64 * (i % 3) + 128), "map": "de_dust2",
              "offers": offers(i)} for i in range(40)]
    seen = set()
    for bpm in (64, 87, 128, 174):
        beats = np.arange(600) * 60 / bpm
        music = {"beats": beats.tolist(), "bars": list(range(0, 600, 4)), "drop": 200}
        for style in edit.PRESETS:
            for off in ([], ["scope", "portal"], ["speed"], ["transitions"]):
                preset = edit.preset_without(style, off)
                line = edit.draft(clips, music, preset)
                shots, kinds = line["shots"], [s["transition"][0] for s in line["shots"][1:]]
                ours = [k for k in kinds if k in moves.MOVES]
                assert line["seconds"] >= edit.MIN_SECONDS and not set(ours) & set(off)
                assert max([ours.count(k) for k in ours], default=0) <= preset["repeat"] and ours.count("radar") <= 1
                assert bool(ours) == ("transitions" not in off) and (set(ours) <= {"radar"} or "speed" not in off)
                seen |= set(ours)
                assert any(s["drop"] and np.isclose(s["times"][1], beats[200]) for s in shots)
                for a, b in zip(shots, shots[1:]):
                    assert a["times"][-1] == b["times"][0]
                    kind, n = b["transition"]
                    if kind in moves.ON_KILL:  # starts on the kill
                        assert abs(edit.transition_start(b) / 60 - a["times"][-2]) < 1 / 60 and 10 <= n <= 30
                    if kind == "radar":  # both kills stay visible
                        assert a["times"][-2] * 60 < edit.transition_start(b) and edit.transition_start(b) + n < b["times"][1] * 60
                    if kind in moves.MOVES:
                        assert len(b["steps"]) == n + 1 and np.isfinite([v for s in b["steps"] for m in s.values() for v in m]).all()
                        assert a["times"][0] < edit.transition_start(b) / 60 and edit.transition_start(b) + n < b["times"][-1] * 60
                for s in shots:
                    assert (np.diff(s["times"]) > 0).all() and 0 <= s["source"][0] and s["source"][-1] <= s["length"]
                    if "speed" not in off:
                        for when in s["times"][1:-1]:
                            assert np.abs(np.arange(1200) * 30 / bpm - when).min() < 1e-6
    assert seen == set(moves.MOVES)
    # too few clips for a minute with cuts on the kills, but enough without
    for count in range(8, 40):
        plain = edit.draft(clips[:count], music, edit.preset_without("velocity", moves.ON_KILL))["seconds"]
        assert (edit.draft(clips[:count], music, edit.preset_without("velocity"))["seconds"] >= 61) >= (plain >= 61)


def test_chosen_transitions():
    """A transition picked on the timeline is used, also when the automatic choice would wait or pick another."""
    clips = [{**clip(i, [1000, 1000 + 64 * (i % 3)] if i % 3 else [1000], 1000 + 64 * (i % 3) + 128), "map": "de_dust2",
              "offers": offers(i)} for i in range(40)]
    music = {"beats": (np.arange(600) * 0.5).tolist(), "bars": list(range(0, 600, 4)), "drop": 200}
    preset = edit.preset_without("velocity")
    shots = edit.draft(clips, music, preset)["shots"]
    order = [s["id"] for s in shots]
    pairs = [f"{a}>{b}" for a, b in zip(order, order[1:])]
    for kind in [*edit.ORDINARY, *moves.MOVES]:
        for n in (0, 4, len(pairs) - 1):
            got = edit.draft(clips, music, {**preset, "cuts": {pairs[n]: kind}}, order=order)["shots"]
            ids = [s["id"] for s in got]  # a clip can be added when the video got too short
            at = ids.index(order[n + 1])
            assert ids[at - 1] == order[n] and got[0]["id"] == order[0] and ids[-1] == order[-1]
            # A flick can be too slow or fast to reach the beat from where it is. The timeline then says so.
            assert edit.kind_of(got[at]["transition"]) == kind or kind == "flick" or kind not in moves.options(
                next(c for c in clips if c["id"] == order[n]), next(c for c in clips if c["id"] == order[n + 1]), preset), (kind, n)
    # a hard cut everywhere
    plain = edit.draft(clips, music, {**preset, "cuts": dict.fromkeys(pairs, "cut")}, order=order)["shots"]
    assert all(s["transition"] == edit.CUT for s in plain[1:len(order)])


def test_blend():
    """Every transition starts as the old picture and ends as the new one."""
    rng = np.random.default_rng(4)
    raw = [np.repeat(rng.integers(40, 200, (edit.H * 3 // 2 // 20, edit.W // 20), np.uint8), 20, 0).repeat(20, 1).ravel() for _ in "ab"]
    a, b = map(edit.full_colour, raw)
    assert np.abs(edit.put_back(raw[0], a).astype(int) - raw[0]).mean() < 1
    mask = np.zeros((edit.H, edit.W), np.uint8)
    mask[470:530, 870:930] = 255
    one, two = ({**clip(i, [1000]), "map": "de_dust2", "offers": offers(i)} for i in (4, 1))
    for kind in moves.MOVES:
        n = 40
        steps = moves.frames(kind, n, one, two, np.full(n + 1, 3.0), np.full(n + 1, 2.0), 0)
        picture = moves.art(kind, "", "de_dust2") if kind == "radar" else mask
        for k, want in ((0, a), (n - 1, b)):
            got = moves.blend(kind, steps, k, a, b, picture)
            other, middle = b if want is a else a, np.s_[300:780, 720:1200]  # the scope is black around the middle
            away = lambda image: np.abs(got[middle].astype(int) - image[middle]).mean()
            assert got.shape == a.shape and away(want) < 0.6 * away(other), (kind, k)


def test_flight():
    """The flight starts and ends in the player's eyes, and stays over the map in between."""
    start, end = (-500, 1900, 64, -78, 5), (640, 900, 46, 171, -3)
    for p, eyes in ((0, start), (1, end)):
        rays, place = flight.camera("de_dust2", p, *(start, end))
        middle = np.array(rays) @ [960, 540, 1]
        yaw, pitch = np.radians(eyes[3:])
        assert np.allclose(middle / np.linalg.norm(middle), [np.cos(yaw) * np.cos(pitch), -np.sin(yaw) * np.cos(pitch), -np.sin(pitch)])
        assert np.allclose(place, [*flight.spot("de_dust2", *eyes[:2]), eyes[2] / flight.RADARS["de_dust2"][2]])
        # a step to the right in the picture is to the right of the player: clockwise seen from above
        side = np.array(rays) @ [1, 0, 0]
        assert np.cross(middle, side)[2] > 0  # the radar picture's y axis points down
    heights = [flight.camera("de_dust2", p, start, end)[1][2] for p in np.linspace(0, 1, 60)]
    assert max(heights) > 100 and min(heights) > 8


def test_on_screen():
    me = {"x": 0, "y": 0, "z": 0, "yaw": 90, "pitch": 0, "is ducking": 0}
    x, y, tall = moves.on_screen(me, {"x": 0, "y": 720, "z": 28})  # straight ahead, chest at eye height
    assert np.allclose([x, y, tall], [960, 540, 72])
    assert moves.on_screen(me, {"x": 100, "y": 720, "z": 0})[0] > 960  # looking along +y, +x is to the right
    assert moves.on_screen(me, {"x": 0, "y": -100, "z": 0}) is None


def test_preview_matches_render():
    """The browser reads the speed changes off a curve with one value per frame."""
    rng, cases = np.random.default_rng(3), []
    for name in edit.TIMINGS:
        for off in ([], ["speed"]):
            preset = edit.preset_without("velocity", off, name)
            clips = [clip(i, np.cumsum([1000] + rng.integers(20, 380, 3).tolist()).tolist()) for i in range(4)]
            for s in edit.plan(clips, {"beats": (np.arange(400) * 0.53).tolist()}, preset, 100)["shots"]:
                t = np.linspace(s["times"][0] - 0.2, s["times"][-1] + 0.2, 60)
                cases.append({"shot": {"times": s["times"], "curve": edit.curve(s, preset)}, "t": t.tolist(),
                              "want": edit.remap(s, preset, t).tolist()})
    script = (f"import {{remap}} from {json.dumps(str(Path(__file__).parent / 'ui/app/utils/preview.js'))};"
              "let s = ''; for await (const d of process.stdin) s += d;"
              "console.log(Math.max(...JSON.parse(s).flatMap(c => c.t.map((t, i) => Math.abs(remap(c.shot, t) - c.want[i])))))")
    out = subprocess.run(["node", "--input-type=module", "-e", script], input=json.dumps(cases), capture_output=True,
                         text=True, check=True).stdout
    assert float(out) < 1 / edit.SRC_FPS, out  # less than one recorded frame


def test_killfeed():
    planes = [np.full((edit.H, edit.W), 90, np.uint8), *np.full((2, edit.H // 2, edit.W // 2), 128, np.uint8)]

    def plate(top, width, outline):
        left = edit.FEED_RIGHT - width
        planes[0][top:top + 32, left:edit.FEED_RIGHT] = 30
        for y in (top // 2, top // 2 + 15):
            planes[2][y, left // 2:edit.FEED_RIGHT // 2] = outline
    plate(184, 300, 128)  # someone else's kill
    plate(226, 400, 160)  # mine, faint outline, sliding between two positions
    plate(262, 300, 200)  # mine
    planes[2][150:167, 400:] = 200  # red damage flash further down
    assert [bottom - top for top, bottom, _ in edit.find_kills(planes[2])] == [15, 15]
    before = planes[0].copy()
    luma = edit.with_killfeed(np.concatenate([p.ravel() for p in planes]), [])[:edit.W * (edit.H + 2 * edit.FEED_H)]
    luma = luma.reshape(-1, edit.W)
    strip, mask = luma[edit.H:edit.H + edit.FEED_H], luma[edit.H + edit.FEED_H:]
    for row, width in ((0, 400), (1, 300)):
        line = row * edit.FEED_STEP + 16
        assert abs(int((mask[line] > 0).sum()) - width) <= 4 and strip[line][mask[line] > 0].max() == 30
        assert abs(np.flatnonzero(mask[line]).mean() - edit.W / 2) < 3  # centred
    assert mask[2 * edit.FEED_STEP:].max() == 0
    assert luma[240][:(edit.W + 608) // 2].min() == 90 and luma[240][1400] == 30  # gone from the vertical crop only
    assert (planes[0] == before).all()


def test_effects():
    for name in edit.PRESETS:
        preset = edit.preset_without(name)
        for effect in edit.EFFECTS:
            assert effect in preset and not edit.preset_without(name, [effect])[effect] or effect == "transitions"
        plain = edit.preset_without(name, list(edit.EFFECTS))
        assert edit.picture(plain, False) == "null" and plain["drop"] == edit.CUT
    calm = edit.preset_without("velocity", ["flash"])
    assert "fadewhite" not in [t[0] for t in calm["transitions"] + [calm["drop"]]]


def test_ffmpeg_is_lgpl():
    """The app ships an LGPL ffmpeg, so nothing may need a GPL-only part. ./setup.sh downloads it."""
    version = subprocess.run([csdm.FFMPEG, "-version"], capture_output=True, text=True, check=True).stdout
    assert "--enable-gpl" not in version, f"{csdm.FFMPEG} is a GPL build: run ./setup.sh"


def test_grade():
    def eq(values, contrast, gamma=1.0):
        """What ffmpeg's eq filter does to 8-bit values, as in its C code (checked against eq itself once)."""
        if gamma == 1:
            m = int(contrast * 4096)
            return np.clip((values * m >> 12) + 127 - m // 32, 0, 255)
        v = contrast * (values / 255 - 0.5) + 0.5
        return np.where(v <= 0, 0, np.minimum(256 * np.maximum(v, 0) ** (1 / gamma), 255).astype(int))
    ramp = np.arange(256)
    luma = np.repeat(ramp, 2)[None].repeat(2, axis=0)  # 512 x 2, so each chroma plane holds the ramp once
    frame = np.concatenate([luma.ravel(), ramp, ramp]).astype(np.uint8).tobytes()
    for contrast, saturation, gamma in ((1.08, 1.25, 1.06), (1.05, 0.88, 1.0)):
        out = np.frombuffer(subprocess.run(
            [csdm.FFMPEG, "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "512x2", "-i", "-",
             "-vf", edit.grade(contrast, saturation, gamma), "-f", "rawvideo", "-"],
            input=frame, capture_output=True, check=True).stdout, np.uint8)
        assert (out[:512:2] == eq(ramp, contrast, gamma)).all()
        assert (out[1024:1280] == eq(ramp, saturation)).all() and (out[1280:] == eq(ramp, saturation)).all()


def test_motion():
    h = edit.H + 2 * edit.FEED_H  # with the killfeed strips below the game picture
    luma = np.full((h, edit.W), 100, np.uint8)
    luma[:edit.H, edit.W // 2 + 200:] = 180  # an edge 200 pixels right of the centre
    raw = np.concatenate([luma.ravel(), np.full(h * edit.W // 2, 128, np.uint8)])
    shot = {"times": [0, 1.0, 3]}  # a kill one second in
    velocity = edit.preset_without("velocity")
    assert edit.motion(raw, shot, velocity, 0, 59) is raw  # nothing moves before the kill

    flash = edit.motion(raw, shot, edit.preset_without("velocity", ["zoom", "shake"]), 0, 60)
    gain = flash[:edit.H * edit.W].astype(int) - raw[:edit.H * edit.W]
    assert (gain == 53).all() and (flash[edit.H * edit.W:] == raw[edit.H * edit.W:]).all()  # what eq=brightness=0.22 adds

    zoom = edit.motion(raw, shot, edit.preset_without("velocity", ["shake", "flash"]), 0, 60)
    row = zoom[edit.H // 2 * edit.W:][:edit.W].astype(int)
    edge = np.flatnonzero(row > 140)[0] - edit.W // 2
    scale = 1 / (1 + velocity["zoom"])  # how much of the picture still fills the frame, at the kill
    assert abs(edge - 200 / scale) < 1.5, edge
    assert (zoom[edit.H * edit.W:h * edit.W] == raw[edit.H * edit.W:h * edit.W]).all()  # the strips stay put


def test_model_download():
    with tempfile.TemporaryDirectory() as tmp:
        tmp, data, models = Path(tmp), csdm.DATA, csdm.MODELS
        (tmp / "weights").write_bytes(b"w" * 3_000_000)
        good = hashlib.sha256(b"w" * 3_000_000).hexdigest()
        try:
            csdm.DATA = tmp / "data"
            csdm.MODELS = {"ok.pth": ((tmp / "weights").as_uri(), good), "bad.pth": ((tmp / "weights").as_uri(), "0" * 64)}
            assert csdm.model("ok.pth").read_bytes() == b"w" * 3_000_000
            try:
                csdm.model("bad.pth")
                raise AssertionError("a damaged download was kept")
            except RuntimeError:
                pass
            assert sorted(f.name for f in (csdm.DATA / "models").iterdir()) == ["ok.pth"]  # nothing half-written left
        finally:
            csdm.DATA, csdm.MODELS = data, models


def test_render():
    """Every filter the render uses exists in the shipped ffmpeg, in both formats."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        clips = [clip(i, [1000 + 60 * i, 1100 + 60 * i]) for i in range(2)]
        song = tmp / "song.m4a"
        subprocess.run([csdm.FFMPEG, "-v", "error", "-f", "lavfi", "-i", "sine=440:d=120", "-c:a", "aac", str(song)],
                       check=True)
        line = edit.plan(clips, {"beats": (np.arange(220) * 0.53).tolist()}, edit.preset_without("velocity"), 100)
        for shot, c in zip(line["shots"], clips):
            shot["clip"] = tmp / f"{c['id']}.mp4"
            subprocess.run([csdm.FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"testsrc2=1920x1080:120:d={shot['length'] + 1}",
                            "-f", "lavfi", "-i", "sine=880", "-shortest", *edit.ENCODE, "-c:a", "aac", str(shot["clip"])],
                           check=True)
        videos = edit.render(line, song, edit.preset_without("velocity"), edit.FORMATS, tmp, tmp / "out")
        for video, size in zip(videos, ("1920,1080", "1080,1920")):
            found = subprocess.run([csdm.FFPROBE, "-v", "error", "-select_streams", "v", "-show_entries",
                                    "stream=width,height:format=duration", "-of", "csv=p=0", str(video)],
                                   capture_output=True, text=True, check=True).stdout.split()
            assert found[0] == size and abs(float(found[1]) - (line["end"] - line["start"])) < 0.1, found



def test_engine_guard():
    import app
    client, app.PORT = app.app.test_client(), 5999
    host = {"Host": "127.0.0.1:5999"}
    assert client.get(f"/state?t={app.TOKEN}x", headers=host).status_code == 403
    assert client.get(f"/state?t={app.TOKEN}", headers={"Host": "evil.example:5999"}).status_code == 403
    refused = client.get("/song/x", headers={**host, "Origin": "tauri://localhost"})
    assert refused.status_code == 403 and refused.headers["Access-Control-Allow-Origin"] == "tauri://localhost"
    preflight = client.options("/draft", headers={**host, "Origin": "tauri://localhost"})
    assert preflight.status_code == 204 and "POST" in preflight.headers["Access-Control-Allow-Methods"]
    assert "Access-Control-Allow-Origin" not in client.options("/draft", headers={**host, "Origin": "https://evil.example"}).headers


def test_engine_lifecycle():
    """Starts on a free port, prints how to reach it, answers only with its token, stops when stdin closes."""
    with tempfile.TemporaryDirectory() as tmp:
        engine = subprocess.Popen([sys.executable, str(Path(__file__).parent / "app.py")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                  env={**os.environ, "MONTCS_DATA": tmp})
        try:
            ready = json.loads(engine.stdout.readline())
            base = f"http://127.0.0.1:{ready['port']}"
            assert json.load(urllib.request.urlopen(f"{base}/state?t={ready['token']}"))["clips"] == []
            try:
                urllib.request.urlopen(f"{base}/state")
                raise AssertionError("answered without the token")
            except urllib.error.HTTPError as error:
                assert error.code == 403
            engine.stdin.close()
            assert engine.wait(timeout=15) == 0
        finally:
            engine.kill()

def test_tidy_beats():
    true = 0.31 + np.arange(200) * 60 / 88
    heard = np.delete(np.round(true / 0.02) * 0.02, [50, 51, 120])  # 20 ms steps, three missed beats
    tidy = edit.tidy_beats(heard[2:], true[-1] + 2)
    assert np.abs(tidy[:, None] - true).min(axis=0).max() < 1 / 120  # within half an output frame


def test_fit():
    for size in (10, 25, 50, 100):
        for seconds in (20, 68, 180):
            video, audio, _, _ = edit.fit(size, seconds)
            assert (video + audio) * seconds / 8e6 <= size
    assert edit.fit(100, 68)[2:] == (1080, 60) and edit.fit(10, 68)[2] < 1080


def test_used_clips():
    """Only published videos use up their clips, and unpublished ones only lend theirs when fresh ones run out."""
    import app
    with tempfile.TemporaryDirectory() as tmp:
        app.OUT = Path(tmp)
        (app.OUT / "a b-vertical.mp4").touch()
        (app.OUT / "a b-vertical-10MB.mp4").touch()
        (app.OUT / "a b.json").write_text(json.dumps({"clips": ["x"], "song": "s"}))
        (app.OUT / "old-landscape.mp4").touch()  # made before videos kept a list
        (app.OUT / "gone.json").write_text(json.dumps({"clips": ["y"]}))  # its video was deleted by hand
        found = {v["name"]: v for v in app.videos()}
        assert found["a b"]["clips"] == ["x"] and len(found["a b"]["files"]) == 2 and found["old"]["clips"] == []
        assert "y" not in [c for v in found.values() for c in v["clips"]]
        app.matches = lambda: [{"clips": [{"id": i, "demo": "d", "start": 1, "end": 2} for i in "xz"]}]
        assert [(c["used"], c["reused"]) for c in app.library()] == [(False, True), (False, False)]
        (app.OUT / "a b.json").write_text(json.dumps({"clips": ["x"], "published": True}))
        assert [(c["used"], c["reused"]) for c in app.library()] == [(True, False), (False, False)]
    music = {"beats": (np.arange(500) * 0.5).tolist(), "bars": list(range(0, 500, 4)), "drop": 200}
    best_taken = [{**c, "reused": int(c["id"]) >= 40} for c in singles(80)]
    picked = [int(s["id"]) for s in edit.draft(best_taken, music, edit.preset_without("velocity"))["shots"]]
    assert max(picked) < 40  # lower scores, but fresh
    few_fresh = [{**c, "reused": int(c["id"]) >= 5} for c in singles(80)]
    picked = [int(s["id"]) for s in edit.draft(few_fresh, music, edit.preset_without("velocity"))["shots"]]
    assert set(range(5)) < set(picked) and max(picked) == 79


def test_guncam():
    import guncam
    # the rifle camera sits beside the eyes, on the player's right, and looks where they look
    for yaw, right in ((0, (0, -1)), (90, (1, 0))):
        me = {t: {"x": 0, "y": 0, "z": 0, "yaw": yaw, "pitch": 0, "is alive": 1, "is ducking": 0} for t in range(100, 140)}
        tick, x, y, z, pitch, cam_yaw = guncam.track(me, 100, 139, "rifle")[5]
        a = guncam.ANGLES["rifle"]
        ahead = (np.cos(np.radians(yaw)), np.sin(np.radians(yaw)))
        assert np.allclose([x, y], np.multiply(ahead, a["ahead"]) + np.multiply(right, a["right"]), atol=0.01)
        assert z == moves.EYES + a["up"] and abs(cam_yaw - yaw - a["toward"]) < 1 and tick == 105
        assert abs(pitch - a["tilt"]) < 1
    # the face camera turns round to look back at the player
    assert abs(guncam.track(me, 100, 139, "face")[0][5] % 360 - (90 + 180 - 10.3)) < 1
    # camera moves join csdm's own actions of the right sequence, in tick order
    seqs = [{"actions": [{"cmd": "a", "tick": 96}, {"cmd": "b", "tick": 200}]}, {"actions": [{"cmd": "c", "tick": 96}]}]
    merged = guncam.merge(seqs, {"2": guncam.actions([(150, 1, 2, 3, 4, 5), (151, 1, 2, 3, 4, 6)], "rifle")})
    assert merged[0]["actions"] == [{"cmd": "a", "tick": 96}, {"cmd": "b", "tick": 200}]
    assert [a["tick"] for a in merged[1]["actions"]] == [96, 150, 150, 150, 151, 151]
    assert [a["cmd"] for a in merged[1]["actions"]][2:] == [f"fov_cs_debug {guncam.ANGLES['rifle']['fov']}", "spec_goto 1 2 3 4 5", "spec_goto 1 2 3 4 6", "fov_cs_debug 0"]
    # the camera is put where the player is `lead` ticks later
    moving = {t: {"x": t, "y": 0, "z": 0, "yaw": 0, "pitch": 0, "is alive": 1, "is ducking": 0} for t in range(100, 140)}
    guncam.ANGLES["test"] = {**guncam.ANGLES["face"], "lead": 4}
    assert guncam.track(moving, 100, 120, "test")[0][1] == 104 + guncam.ANGLES["face"]["ahead"]
    del guncam.ANGLES["test"]
    shot = {"start": 10, "end": 20}
    assert csdm.clip_path("d", "p", shot) != csdm.clip_path("d", "p", {**shot, "cam": "rifle"})
    assert csdm.clip_path("d", "p", {**shot, "cam": "rifle"}).name == "d_p_10_20_rifle.mp4"


def test_cameras_in_plan():
    music = {"beats": (np.arange(500) * 0.5).tolist(), "bars": list(range(0, 500, 4)), "drop": 200}
    clips = singles(80)
    plain = edit.draft(clips, music, edit.preset_without("velocity", ["guncam"]))
    assert not any(s["camera"] for s in plain["shots"])
    auto = edit.draft(clips, music, edit.preset_without("velocity"))
    assert [s["camera"] for s in auto["shots"] if s["drop"]] == [{"shape": "switch", "angle": "rifle"}]
    # a replay follows its clip, also on the drop, enters with a white flash and does not count towards the minute
    replay = edit.draft(clips, music, edit.preset_without("cinematic"))
    i = next(i for i, s in enumerate(replay["shots"]) if s["drop"])
    after = replay["shots"][i + 1]
    assert after["parent"] == replay["shots"][i]["id"] and after["id"] == f"{after['parent']}~replay"
    assert after["camera"] == {"shape": "replay", "angle": "rifle"} and after["transition"] == edit.ORDINARY["white"]
    assert replay["seconds"] < replay["end"] - replay["start"] and replay["seconds"] >= edit.MIN_SECONDS
    # chosen by hand: another clip filmed whole, and the drop clip back to first person
    drop = replay["shots"][i]["id"]
    other = next(s["id"] for s in replay["shots"] if not s["drop"] and not s["parent"])
    cams = {drop: {"shape": "pov"}, other: {"shape": "whole", "angle": "orbit"}}
    hand = edit.draft(clips, music, {**edit.preset_without("cinematic"), "cams": cams})
    assert {s["id"]: s["camera"] for s in hand["shots"] if s["camera"]} == {other: {"shape": "whole", "angle": "orbit"}}
    assert not any(s["parent"] for s in hand["shots"])


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
