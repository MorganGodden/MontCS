"""The flight over the map from one kill to the next: a lit 3D model of the map, made from its radar picture.

The camera starts and ends in the player's own eyes, so the model takes over from the footage where things really are.
ui/app/utils/preview.js has the same in its shader: compose() calls model() for every pixel.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import csdm

W, H, FOCAL = 1920, 1080, 720
RADAR_DIR = csdm.ROOT / "vendor/csdm/resources/static/images/maps/cs2/radars"
WALL = 200  # game units: how high all walls are drawn
REACH = 32  # radar pixels: the furthest distance to a wall that the relief stores
SUN = np.array([0.52, -0.38, 0.76])  # towards the sun, on the radar picture's axes
FAR = 6500  # game units: further than anything in view, where the change from footage to model is complete
PART = 0.24  # this much of the flight is the footage turning into the model, and back
# Game position of the radar picture's top left corner, and game units per pixel. From CS Demo Manager's map list.
# shortcut: maps with two floors are left out, they need the floor looked up by height
RADARS = {
    'de_ancient': (-2953, 2164, 5),
    'de_anubis': (-2796, 3328, 5.22),
    'de_assembly': (1628, 4512, 2.84),
    'de_aztec': (-3200, 2841, 6),
    'de_basalt': (-2345, 2391, 4.37),
    'de_brewery': (-4122, 4394, 2.1820312),
    'de_cache': (-2000, 3250, 5.5),
    'de_canals': (-2496, 1792, 4),
    'de_cbble': (-3615, 2712, 4.724792),
    'de_debris': (-3015, 2919, 1.9445695),
    'de_dogtown': (-1741, 3295, 2.0323243),
    'de_dust': (-2850, 4073, 6),
    'de_dust2': (-2476, 3239, 4.4),
    'de_edin': (-383, 4420, 4.803717),
    'de_eldorado': (-3548, 2571, 2.0656068),
    'de_fachwerk': (-2311, 2874, 2.5537856),
    'de_golden': (-856, 2399, 4.506695),
    'de_grail': (-4395, 4203, 2.1756864),
    'de_inferno': (-2087, 3870, 4.9),
    'de_jura': (-2126, 2389, 2.504188),
    'de_memento': (-2111, 2534, 3.9720395),
    'de_mills': (-4810, -320, 5.148437),
    'de_mirage': (-3230, 1713, 5),
    'de_overpass': (-4831, 1781, 5.2),
    'de_palacio': (-2443, 1896, 3.8676212),
    'de_poseidon': (-1046, 1166, 3.0124886),
    'de_rooftop': (-1847, 2301, 1.914732),
    'de_sanctum': (-1846, 674, 3.658203),
    'de_stronghold': (-2786, 2598, 2.9476247),
    'de_warden': (-3150, 2681, 5.642361),
    'de_whistle': (-1825, 1104, 2.8)}

ease = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))


def relief(name):
    """A picture of the map to build the model from. Red: distance to the nearest wall, grey is the wall itself and
    darker is inside. Green: the floor's brightness. Blue: how warm its colour is. Made once per map."""
    path = csdm.DATA / f"radar/{name}.png"
    if not path.exists():
        radar = cv2.imread(str(RADAR_DIR / f"{name}.png"), cv2.IMREAD_UNCHANGED)
        colour = radar[:, :, :3].astype(np.float32)
        open_ = ((radar[:, :, 3] > 128) & (colour.max(axis=2) > 25)).astype(np.uint8)  # some maps are black, not see-through
        for value in (0, 1):  # drop specks: grid dots outside the map, letters and thin lines inside it
            count, parts, stats, _ = cv2.connectedComponentsWithStats((open_ == value).astype(np.uint8))
            for i in range(1, count):
                if stats[i, cv2.CC_STAT_AREA] < (60 if value == 0 else 400):
                    open_[parts == i] = 1 - value
        # Outside the map only a thin wall is left standing, so the model has an edge instead of an endless plateau.
        _, parts = cv2.connectedComponents(1 - open_)
        outside = np.isin(parts, np.setdiff1d(np.unique(np.concatenate([parts[0], parts[-1], parts[:, 0], parts[:, -1]])), [0]))
        table = outside & (cv2.distanceTransform(1 - open_, cv2.DIST_L2, 5) > 14)
        open_[table] = 1
        colour[table] = 0
        big = cv2.GaussianBlur(cv2.resize(open_.astype(np.float32), (2048, 2048), interpolation=cv2.INTER_CUBIC), (0, 0), 1.6)
        solid = (big < 0.5).astype(np.uint8)
        distance = (cv2.distanceTransform(1 - solid, cv2.DIST_L2, 5) - cv2.distanceTransform(solid, cv2.DIST_L2, 5)) / 2
        light = cv2.resize(colour.max(axis=2), (2048, 2048))
        warm = cv2.resize(colour[:, :, 2] - colour[:, :, 0], (2048, 2048))
        typical = np.median(light[(solid == 0) & (light > 25)])
        path.parent.mkdir(exist_ok=True)
        cv2.imwrite(f"{path}.part.png", np.clip(np.dstack([
            128 + warm, light / typical * 110, 128 + cv2.GaussianBlur(distance, (0, 0), 1) / REACH * 127]), 0, 255).astype(np.uint8))
        Path(f"{path}.part.png").replace(path)
    return path


def spot(name, x, y):
    left, top, scale = RADARS[name]
    return np.array([(x - left) / scale, (top - y) / scale])


def camera(name, p, start, end):
    """Place and direction at p (0 to 1). start, end: the player's x, y, eye height over the floor, yaw and pitch."""
    scale = RADARS[name][2]
    (a, b), way = (spot(name, *e[:2]) for e in (start, end)), None
    way = b - a
    far = max(np.linalg.norm(way), 1)
    top = np.clip(0.42 * far * scale, 650, 1500) / scale
    up = ease((p - 0.16) / 0.32) * ease((0.86 - p) / 0.32)
    along = ease((p - 0.2) / 0.62)
    heading = np.degrees(np.arctan2(-way[1], way[0]))
    turn = lambda one, two, k: one + ((two - one + 180) % 360 - 180) * k
    yaw = turn(turn(start[3], heading, ease((p - 0.14) / 0.3)), end[3], ease((p - 0.58) / 0.28))
    pitch = start[4] * (1 - along) + end[4] * along + (40 - start[4] * (1 - along) - end[4] * along) * up
    ground = a + way * along - way / far * top * 0.75 * up  # hangs back, so the goal is in view
    height = (start[2] + (end[2] - start[2]) * along) / scale + top * up
    y, d = np.radians(yaw), np.radians(pitch)
    ahead = np.array([np.cos(y) * np.cos(d), -np.sin(y) * np.cos(d), -np.sin(d)])
    right = np.array([np.sin(y), np.cos(y), 0])
    below = np.cross(ahead, right)
    below *= -np.sign(below[2])
    rays = np.column_stack([right, below, FOCAL * ahead - W / 2 * right - H / 2 * below])  # pixel to direction
    return rays, [*ground, height]


def model(picture, rays, v, columns=(0, W), shrink=1.5):
    """The model as float RGB (0 to 1), and how far away each pixel is in game units, for these columns of the picture.

    Worked out in strips at a smaller size, because this is a lot of numbers and the camera is moving fast anyway.
    v: camera x, y, z and game units per radar pixel, start x, y and goal x, y (all in radar pixels), haze colour.
    """
    wide, high = round((columns[1] - columns[0]) / shrink), round(H / shrink)
    strips = [(i, min(i + 24, high)) for i in range(0, high, 24)]
    with ThreadPoolExecutor(6) as pool:
        parts = list(pool.map(lambda rows: strip(picture, rays, v, columns[0], wide, rows, shrink), strips))
    colour, away = (np.concatenate(p) for p in zip(*parts))
    size = (columns[1] - columns[0], H)
    return cv2.resize(colour, size, interpolation=cv2.INTER_CUBIC), cv2.resize(away, size)


def strip(picture, rays, v, left, wide, rows, shrink):
    side = picture.shape[0] / 1024
    cx, cy, cz, scale, ax, ay, bx, by, *haze = v[:11]
    haze = np.array(haze, np.float32)
    wall, eps = WALL / scale, 1e-6
    sx, sy = np.meshgrid(left + np.arange(wide, dtype=np.float32) * shrink, np.arange(*rows, dtype=np.float32) * shrink)
    dx, dy, dz = (np.float32(r[0]) * sx + np.float32(r[1]) * sy + np.float32(r[2]) for r in np.reshape(rays, (3, 3)))
    size = np.sqrt(dx * dx + dy * dy + dz * dz)
    dx, dy, dz = dx / size, dy / size, dz / size
    flat = np.maximum(np.sqrt(dx * dx + dy * dy), eps)

    def look(x, y):
        return cv2.remap(picture, (x * side - 0.5).astype(np.float32), (y * side - 0.5).astype(np.float32), cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE).astype(np.float32)

    def clear(x, y, red=None):
        """Distance to the nearest wall. The player never stands in one, whatever the radar says."""
        red = look(x, y)[..., 2] if red is None else red
        d = (red - 128) / 127 * REACH
        return np.maximum(d, np.maximum(70 / scale - np.hypot(x - ax, y - ay), 70 / scale - np.hypot(x - bx, y - by)))

    falling = np.minimum(dz, -eps)
    ground = np.where(dz < -eps, cz / -falling, 1e5)  # distance to the floor
    roof = np.where(dz < -eps, np.maximum((cz - wall) / -falling, 0), 0) if cz > wall else np.zeros_like(dz)
    t = np.minimum(roof, 1e4)
    on_top = (cz > wall) & (dz < -eps) & (clear(cx + dx * t, cy + dy * t) < 0)
    limit = np.minimum(ground, 5000 / scale)
    limit = np.where(dz > eps, np.minimum(limit, max(wall - cz, 0) / np.maximum(dz, eps)), limit)
    side_hit = np.zeros_like(on_top)
    for _ in range(44):
        d = clear(cx + dx * t, cy + dy * t)
        going = ~on_top & ~side_hit & (t < limit)
        if not going.any():
            break
        side_hit |= going & (d < 0.12)
        t = np.where(going & ~side_hit, np.minimum(t + np.maximum(d, 0.12) / flat, limit), t)
    on_floor = ~on_top & ~side_hit & (dz < 0) & (t >= ground * 0.999)
    x, y, z = cx + dx * t, cy + dy * t, cz + dz * t
    texture = look(x, y)
    d = clear(x, y, texture[..., 2])

    # sunlight, with the walls' shadows
    gx, gy = clear(x + 0.7, y) - clear(x - 0.7, y), clear(x, y + 0.7) - clear(x, y - 0.7)
    norm = np.maximum(np.hypot(gx, gy), eps)
    facing = np.where(side_hit, np.maximum((gx * SUN[0] + gy * SUN[1]) / norm, 0), SUN[2])
    lit, s = np.ones_like(t), np.full_like(t, 0.8)
    for _ in range(14):
        h = z + s * SUN[2]
        near = clear(x + s * SUN[0] + np.where(side_hit, gx / norm, 0), y + s * SUN[1] + np.where(side_hit, gy / norm, 0))
        lit = np.where(h < wall, np.minimum(lit, np.clip(0.5 + near * 5 / s, 0, 1)), lit)
        s = s + np.clip(near, 0.8, 8)
    lit = np.where(on_top, 1, lit) * facing

    clay = np.array([0.93, 0.90, 0.86], np.float32)
    warm = np.clip((texture[..., 0] - 128) / 127, -0.35, 0.35)
    ground_tone = 0.12 + 0.40 * np.clip(texture[..., 1] / 110, 0, 1.4)  # the table around the map is dark
    shade = np.where(on_floor, ground_tone, np.where(on_top, 0.80, 0.90))[..., None]
    base = clay * shade * (1 + np.stack([warm, warm * 0.1, -warm], -1) * np.where(on_floor, 1, 0)[..., None])
    hidden = np.where(on_floor, 0.45 + 0.55 * np.clip(d * scale / 110, 0, 1) ** 0.6, np.where(side_hit, 0.5 + 0.5 * np.clip(z / wall, 0, 1), 1))
    sky = np.array([0.36, 0.42, 0.50], np.float32)
    colour = base * (lit[..., None] * np.array([1.12, 0.94, 0.72], np.float32) + hidden[..., None] * sky)
    away = t * scale
    edge = np.where(on_top, np.clip(1 + d * scale / (3 + away / 500), 0, 1), 0)[..., None]
    colour += edge * 0.22

    # the way from kill to kill, drawn on the floor like a trace of light
    wx, wy = bx - ax, by - ay
    k = np.clip(((x - ax) * wx + (y - ay) * wy) / max(wx * wx + wy * wy, eps), 0, 1)
    off = np.hypot(x - ax - wx * k, y - ay - wy * k) * scale
    reached = ease((v[11] - k) / 0.05 + 0.5)
    trace = (np.exp(-(off / (7 + away / 300)) ** 2) + 0.2 * np.exp(-off / 70)) * reached
    goal = np.hypot(x - bx, y - by) * scale
    ring = np.exp(-((goal - 95) / (5 + away / 400)) ** 2) + 0.35 * np.exp(-goal / 70)
    light = np.where(side_hit, 0, np.maximum(trace, ring)) * ease((away - 200) / 500)  # not right at the player's feet
    colour += light[..., None] * np.array([1.1, 0.24, 0.10], np.float32)

    seen = on_floor | on_top | side_hit
    fog = np.where(seen, 1 - np.exp(-(away / 3000) ** 2), 1)[..., None]
    air = haze + (haze * np.array([0.45, 0.66, 0.92], np.float32) - haze) * np.clip(dz * 1.8 + 0.1, 0, 1)[..., None]  # bluer higher up
    colour = colour * (1 - fog) + air * fog
    return np.clip(colour, 0, 1.6).astype(np.float32), np.where(seen, away, 6000).astype(np.float32)


def wave(p):
    """How far the model has spread from the player, in game units, and how far the new footage has."""
    return [FAR * np.clip(k, 0, 1) ** 2.2 for k in (p / PART, (p - 1 + PART) / PART)]


def smear(colour, away, now, then, left):
    """Motion blur: every pixel is spread along the way it moves until the next frame."""
    (rays, v), (rays2, v2) = now, then
    x, y = np.meshgrid(left + np.arange(colour.shape[1], dtype=np.float32), np.arange(H, dtype=np.float32))
    way = [np.float32(r[0]) * x + np.float32(r[1]) * y + np.float32(r[2]) for r in np.reshape(rays, (3, 3))]
    far = away / v[3] / np.sqrt(sum(w * w for w in way))
    back = np.linalg.inv(np.reshape(rays2, (3, 3))).astype(np.float32)
    point = [w * far + np.float32(v[i] - v2[i]) for i, w in enumerate(way)]
    u, w, depth = (sum(back[i][j] * point[j] for j in range(3)) for i in range(3))
    good = depth > 1e-3
    du, dv = (np.where(good, np.clip(q / np.where(good, depth, 1) - o, -160, 160), 0) * 0.8 for q, o in ((u, x), (w, y)))
    total = np.zeros_like(colour)
    for i in range(10):
        total += cv2.remap(colour, x - left + du * i / 10, y + dv * i / 10, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return total / 10


def draw(picture, now, then, a, b, to_yuv, columns):
    """A frame of the flight between the pictures a and b (1080p YUV)."""
    (rays, v), (left, right) = now, columns
    colour, away = model(picture, rays, v, columns)
    result = to_yuv(*np.moveaxis(np.clip(smear(colour, away, now, then, left), 0, 1), -1, 0))
    light = to_yuv(0.9, 0.75, 0.55) - to_yuv(0, 0, 0)
    for image, front, inside in ((a, v[12], False), (b, v[13], True)):
        if 0 < front < FAR or (front == 0 and not inside):
            sky = away > FAR - 600  # fades over, it is too far away for the wave
            spread = np.where(sky, ease(front / FAR * 1.1), ease((front - away) / (20 + front * 0.03) + 0.5))[..., None]
            part = image[:, left:right].astype(np.float32)
            result = part + (result - part) * (1 - spread if inside else spread)
            result += np.exp(-((away - front) / (8 + front * 0.02)) ** 2)[..., None] * light * ~sky[..., None]
    out = np.full((H, W, 3), (16, 128, 128), np.float32)
    out[:, left:right] = result
    return out
