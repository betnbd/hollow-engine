"""Per-sample lighting shared by Twilight and Moonlight."""

from math import exp, hypot, sin

from ..drawing import mix
from .model import WINDS

# Zenith, mid-sky and horizon.
SKIES = {
    "night": ((8, 12, 42), (48, 92, 148), (248, 155, 147)),
    "dusk": ((34, 28, 75), (144, 78, 126), (255, 169, 87)),
    "dawn": ((52, 65, 125), (187, 126, 159), (255, 211, 137)),
    "day": ((25, 90, 149), (85, 161, 203), (216, 234, 208)),
    "indoors": ((20, 15, 33), (45, 31, 45), (55, 33, 35)),
    "underground": ((6, 7, 18), (11, 21, 42), (17, 41, 54)),
}


def samples(view):
    """Yield (x, y, RGB, room for a star, reveal delay) in half-cell coordinates."""
    w, h = view.width, 2 * view.height
    scene = view.scene
    zenith, mid, horizon = SKIES[scene.environment.time]
    orbs = [(e, *view.orb(e)) for e in scene.elements if e.kind in ("moon", "sun")]
    radius = max(3, min(h * 0.112, w * 0.059))
    clouds = next(
        (e for e in scene.elements if e.kind == "clouds" and not e.animated), None
    )
    cx, cy = clouds.anchor(w, h // 2, w // 2, h // 6) if clouds else (0, 0)
    for y in range(view.ground * 2):
        v = y / h
        sky = mix(zenith, mid, v * 2.3)
        if v > 0.43:
            sky = mix(sky, horizon, (v - 0.43) * 5)
        for x in range(w):
            c, clear, start = sky, True, 0.0
            band = y + 0.62 * sin(0.4 * x) + 1.3 * sin(0.13 * x)
            cloudy = (
                clouds
                and abs(band - (h * 0.33 if clouds.position == "auto" else cy * 2))
                < 1.3
                and (clouds.position == "auto" or abs(x - cx) < 18)
                and sin(0.17 * x) + sin(0.05 * x) > 0.28
            )
            for element, mx, my in orbs:
                d = hypot(x - mx, y - my) / radius
                sun = element.kind == "sun"
                clear = clear and d > 1.4
                c = mix(
                    c, (255, 180, 72) if sun else (99, 229, 243), 0.85 * exp(-0.48 * d)
                )
                if cloudy:
                    c = mix(c, (165, 171, 221), 0.32)
                    start = clouds.start
                if d < 1 and (
                    sun
                    or hypot(x - mx - radius * 0.42, y - my + radius * 0.27)
                    > radius * 0.87
                ):
                    c = mix(
                        (255, 253, 214),
                        (255, 163, 56) if sun else (177, 242, 253),
                        d * 0.6,
                    )
                    start = element.start
            if cloudy and not orbs:
                c = mix(c, (165, 171, 221), 0.32)
                start = clouds.start
            yield x, y, c, clear, start


def moving_clouds(view, now, elapsed):
    """Only touch the thin cloud bands so moving clouds need no sky rebuild."""
    w, h = view.width, view.height
    speed = WINDS[view.scene.environment.wind]
    for e in view.scene.elements:
        if e.kind != "clouds" or not e.animated or elapsed < e.start:
            continue
        cx, cy = e.anchor(w, h, w // 2, h // 6)
        for x in range(w):
            u = x - cx - now * 0.85 * speed
            k = sin(u * 0.17) + sin(u * 0.05) - 0.28
            if e.position != "auto":
                k *= max(0, 1 - abs(x - cx) / 22)
            if k <= 0:
                continue
            band = 2 * cy + 0.62 * sin(0.4 * u) + 1.3 * sin(0.13 * u)
            for y in range(round(band) - 2, round(band) + 3):
                alpha = 0.24 * min(1, k) * max(0, 1 - abs(y - band) * 0.44)
                if alpha and 0 <= y < 2 * view.ground:
                    yield x, y, alpha
