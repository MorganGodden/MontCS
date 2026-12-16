"""Free-camera shots worked out from the demo: a camera behind the gun, in front of the face, or circling the player.

CS2 on Linux has no camera scripting, but CS Demo Manager runs console commands on chosen ticks. track() gives one
spec_goto per tick; csdm.py hands them to CS Demo Manager's action file just before CS2 starts.
"""
import numpy as np

BODY, EYES, DUCK = 72, 64, 18  # game units, the same as moves.py
LEAD = 0
SIZE = (1920, 1080)  # of free-camera recordings
FPS = 128  # free cameras are recorded at two frames per tick, so the frame kept for each tick is always drawn at the same moment

# Where the camera sits in the player's own frame (ahead, right, up, in game units) and what it looks at.
#   aim: the camera turns with the player's pitch too, and looks where they look
#   face: looks back at the eyes
#   turn: degrees per second the camera circles the player, starting from `right`
#   smooth: ticks of blur on the player's angles, so mouse shake does not shake the camera
#   toward, tilt: degrees an aiming camera turns left and down from the player's view, to put the gun in the picture
#   fov: the camera's field of view in degrees; narrower makes the gun bigger without going closer and into it
#   lead: ticks ahead of the demo the camera is put (measured: 0 keeps it on the player; 2 to 6 trail behind)
ANGLES = {
    # behind and just above the gun, so that both the gun and what it is aimed at are in the middle 608 columns, all the
    # vertical video shows. Tuned by eye on pistols, AK, AWP, shotgun and SMG: they all fit from here. Keep it within about
    # 15 units of the eyes: CS2 hides the player's head from there, further away it fills the picture.
    "rifle": {"ahead": -7, "right": 9, "up": 5, "aim": True, "smooth": 1.5, "toward": 6, "tilt": 16, "fov": 70},
    "face": {"ahead": 55, "right": 10, "up": 2, "aim": False, "smooth": 8},
    "orbit": {"ahead": 0, "right": 85, "up": 12, "aim": False, "smooth": 8, "turn": 40},
}
NAMES = {"rifle": "Behind the gun", "face": "Facing the player", "orbit": "Circling"}


def _blur(values, sigma):
    if sigma <= 0 or len(values) < 3:
        return values
    r = int(3 * sigma)
    kernel = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    padded = np.pad(values, r, mode="edge")
    return np.convolve(padded, kernel / kernel.sum(), mode="valid")


def _look(frm, to):
    """CS2's pitch and yaw from one point to another: pitch is positive looking down."""
    d = to - frm
    return -np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))), np.degrees(np.arctan2(d[:, 1], d[:, 0]))


def track(states, start, end, angle, tick_rate=64):
    """[(tick, x, y, z, pitch, yaw)] for every tick from start to end. states: {tick: positions row} of one player.

    A tick the player has no row for, or is dead in, keeps the last place they had.
    """
    a = ANGLES[angle]
    rows, last, lead = [], None, a.get("lead", LEAD)
    for t in range(start, end + 1):
        s = states.get(t + lead)
        last = s if s and s["is alive"] else last or s
        if last:
            rows.append((t, last["x"], last["y"], last["z"] + EYES - DUCK * last["is ducking"], last["yaw"], last["pitch"]))
    if not rows:
        return []
    ticks, x, y, z, yaw, pitch = map(np.array, zip(*rows))
    yaw = _blur(np.unwrap(np.radians(yaw)), a["smooth"])
    pitch = np.radians(_blur(pitch, a["smooth"])) if a["aim"] else np.zeros_like(yaw)
    eyes = np.stack([x, y, _blur(z, 4)], 1)  # crouching moves the eyes over a few ticks, not in one
    ahead = np.stack([np.cos(yaw) * np.cos(pitch), np.sin(yaw) * np.cos(pitch), -np.sin(pitch)], 1)
    right = np.stack([np.sin(yaw), -np.cos(yaw), np.zeros_like(yaw)], 1)
    up = np.cross(right, ahead)
    turn = np.radians(a.get("turn", 0) * (ticks - ticks[0]) / tick_rate)[:, None]
    side = right * np.cos(turn) + np.stack([np.cos(yaw), np.sin(yaw), np.zeros_like(yaw)], 1) * np.sin(turn)
    camera = eyes + a["ahead"] * ahead + a["right"] * side + a["up"] * up
    if a["aim"]:
        p, w = np.degrees(pitch) + a.get("tilt", 0), np.degrees(yaw) + a.get("toward", 0)
    else:
        p, w = _look(camera, eyes - [0, 0, 6])  # the chest, a little under the eyes
    return [(int(t), *(round(float(v), 2) for v in (*c, pp, ww))) for t, c, pp, ww in zip(ticks, camera, p, w)]


def actions(path, angle):
    """CS Demo Manager's console actions for a camera track. The field of view goes back to normal at its end."""
    if not path:
        return []
    fov = ANGLES[angle].get("fov", 0)  # 0 is CS2's own
    found = [{"cmd": "cl_demo_freecam 0", "tick": path[0][0]}, {"cmd": f"fov_cs_debug {fov}", "tick": path[0][0]}]
    return (found + [{"cmd": f"spec_goto {x} {y} {z} {p} {w}", "tick": t} for t, x, y, z, p, w in path]
            + [{"cmd": "fov_cs_debug 0", "tick": path[-1][0]}])


def merge(sequences, extra):
    """Add actions to CS Demo Manager's sequences. extra: {sequence number from 1: [actions]}."""
    for number, more in extra.items():
        seq = sequences[int(number) - 1]["actions"]
        # stable sort: on one tick, CS Demo Manager's own actions still run first
        seq[:] = sorted(seq + more, key=lambda a: a["tick"])
    return sequences


def _phase(changes, step):
    """The offset into the frames where picking one frame per tick moves most evenly: one or two offsets land
    on frames drawn before that tick's camera move, and those judder."""
    def unevenness(phase):
        picked = np.floor(np.arange(int((len(changes) - 2) / step)) * step + phase).astype(int)
        d = np.add.reduceat(changes, picked)[:-1]  # change from one picked frame to the next
        r = d[1:-1] / ((d[:-2] + d[2:]) / 2 + 1e-6)
        return np.std(np.log(r + 1e-3))
    return min(np.arange(0, step, 0.125), key=unevenness)


def steady(path, fps=FPS, tick_rate=64, out_fps=120, size=None):
    """Rewrite a free-camera recording so it shows one picture per tick, still as an fps video.

    The camera only moves on ticks while CS2 draws the world between them, so the raw recording judders. Keeping the
    frame after each tick's camera move fixes it (measured: as even as first person)."""
    import subprocess

    import edit  # here, not at the top: csdm.py inject imports this module before CS2 starts
    from csdm import FFMPEG
    small = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf", "scale=240:136,format=gray",
                            "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(small, np.uint8).reshape(-1, 136 * 240).astype(np.float32)
    changes = np.abs(np.diff(frames, axis=0)).mean(1)  # changes[i]: from frame i to i + 1
    step = fps / tick_rate
    phase = _phase(changes, step)
    keep = set(np.floor(np.arange(int((len(frames) - 1 - phase) / step) + 1) * step + phase).astype(int).tolist())

    w, h = size or SIZE
    size = w * h * 3 // 2
    out = path.with_suffix(".steady.mp4")
    reader = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                              stdout=subprocess.PIPE)
    writer = subprocess.Popen([FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}",
                               "-r", str(tick_rate), "-i", "-", "-i", str(path), "-map", "0:v", "-map", "1:a?", "-r", str(out_fps),
                               *edit.ENCODE, "-preset", "p4", "-cq", "17", "-c:a", "copy",
                               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                               "-color_range", "tv", str(out)], stdin=subprocess.PIPE)
    n = 0
    while len(frame := reader.stdout.read(size)) == size:
        if n in keep:
            writer.stdin.write(frame)
        n += 1
    writer.stdin.close()
    if reader.wait() or writer.wait():
        out.unlink(missing_ok=True)
        raise RuntimeError(f"Could not steady {path.name}")
    out.replace(path)


def join(first_person, camera, at, out, fps=120):
    """First person until `at` seconds, the free camera from there on. Both recordings cover the same ticks."""
    import subprocess

    import edit  # here, not at the top: csdm.py inject imports this module before CS2 starts
    from csdm import FFMPEG
    at = round(at * fps) / fps  # on a frame, so neither side loses or repeats one
    part = out.with_suffix(".part.mp4")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(first_person), "-i", str(camera), "-filter_complex",
                    f"[0:v]trim=end={at},setpts=PTS-STARTPTS[a];[1:v]trim=start={at},setpts=PTS-STARTPTS[b];"
                    "[a][b]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "0:a?", *edit.ENCODE, "-preset", "p4",
                    "-cq", "17", "-c:a", "copy", str(part)], check=True)
    part.replace(out)
