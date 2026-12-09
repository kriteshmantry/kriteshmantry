#!/usr/bin/env python3
"""Generates the animated SVGs in assets/ used by the profile README.

    python3 scripts/build_assets.py

Everything is drawn from code: no external fonts, images or scripts, because
GitHub shows README SVGs as plain <img> elements. Motion is CSS only, so it
stops for anyone who has asked their system for reduced motion, and the
un-animated state of every file is its finished picture.
"""

import math
import random
from pathlib import Path

from silkscreen import Silkscreen, width

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

# ---------------------------------------------------------------- palette
MASK_HI = "#14482f"      # solder mask, lit centre
MASK_LO = "#0b2c1e"      # solder mask, board edge
TRACE = "#1d5d42"        # copper seen through the mask
TRACE_DIM = "#174f37"
GOLD = "#d4ab55"         # ENIG pads
GOLD_DK = "#9c7a35"
TIN = "#c3c7cc"          # component leads
SILK = "#eceee2"         # silkscreen
PULSE = "#ffe3a3"        # a signal moving along copper
PULSE_GLOW = "#ffb347"
LED_ON = "#ff3b22"       # 16-segment display
LED_HOT = "#ffe0c2"
LED_OFF = "#21100d"
BODY = "#121214"         # black epoxy packages
MARK = "#6f7178"         # laser marking on packages


def f(v):
    """Compact number formatting for SVG attributes."""
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def pts(points):
    return " ".join(f"{f(x)},{f(y)}" for x, y in points)


def path_d(points):
    return "M" + " L".join(f"{f(x)} {f(y)}" for x, y in points)


def length(points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


class Timeline:
    """Turns absolute times on one loop of `period` seconds into CSS keyframes."""

    EPS = 0.0008  # seconds; a step change is a ramp this short

    def __init__(self, period):
        self.period = period
        self.rules = []

    def pct(self, t):
        return f"{max(0.0, min(100.0, t / self.period * 100)):.3f}".rstrip("0").rstrip(".") + "%"

    def frames(self, name, frames):
        """frames: list of (time, css declarations); interpolated linearly."""
        body = "".join(f"{self.pct(t)}{{{css}}}" for t, css in frames)
        self.rules.append(f"@keyframes {name}{{{body}}}")

    def steps(self, name, initial, changes):
        """A property that jumps between values at the given times."""
        frames = [(0, initial)]
        cur = initial
        for t, css in changes:
            frames.append((t - self.EPS, cur))
            frames.append((t, css))
            cur = css
        frames.append((self.period, cur))
        self.frames(name, frames)

    def travel(self, name, start, end, dash, total):
        """A dash of length `dash` crossing a path of length `total`."""
        self.frames(name, [
            (0, f"stroke-dashoffset:{f(dash)}"),
            (start, f"stroke-dashoffset:{f(dash)}"),
            (end, f"stroke-dashoffset:{f(-total)}"),
            (self.period, f"stroke-dashoffset:{f(-total)}"),
        ])

    def css(self):
        return "".join(self.rules)


def document(w, h, title, desc, style, defs, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-labelledby="t d">'
        f'<title id="t">{title}</title><desc id="d">{desc}</desc>'
        f"<style>{style}"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        f"</style><defs>{defs}</defs>{body}</svg>\n"
    )


# ------------------------------------------------------------ board parts
def board(w, h, holes, inset=6, radius=24):
    """Solder-masked FR4 with plated mounting holes you can see through."""
    defs = (
        f'<radialGradient id="mask" cx="50%" cy="42%" r="75%">'
        f'<stop offset="0" stop-color="{MASK_HI}"/><stop offset="1" stop-color="{MASK_LO}"/></radialGradient>'
        f'<mask id="drill"><rect width="{w}" height="{h}" fill="#fff"/>'
        + "".join(f'<circle cx="{f(x)}" cy="{f(y)}" r="5.2" fill="#000"/>' for x, y in holes)
        + "</mask>"
    )
    body = (
        f'<rect x="{inset}" y="{inset}" width="{w - 2 * inset}" height="{h - 2 * inset}" rx="{radius}" '
        f'fill="url(#mask)" mask="url(#drill)"/>'
        f'<rect x="{inset + .75}" y="{inset + .75}" width="{w - 2 * inset - 1.5}" height="{h - 2 * inset - 1.5}" '
        f'rx="{radius - .75}" fill="none" stroke="#3f7a5c" stroke-opacity=".55" stroke-width="1.5" mask="url(#drill)"/>'
    )
    rings = "".join(
        f'<circle cx="{f(x)}" cy="{f(y)}" r="8.4" fill="none" stroke="{GOLD}" stroke-width="6.4" mask="url(#drill)"/>'
        f'<circle cx="{f(x)}" cy="{f(y)}" r="11.6" fill="none" stroke="{GOLD_DK}" stroke-opacity=".6" stroke-width=".8"/>'
        for x, y in holes
    )
    return defs, body, rings


EPOXY = ('<linearGradient id="epoxy" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#222226"/>'
         '<stop offset="1" stop-color="#121214"/></linearGradient>')


def led_gradient(gid, color):
    return (f'<radialGradient id="{gid}"><stop offset="0" stop-color="{color}" stop-opacity=".9"/>'
            f'<stop offset=".35" stop-color="{color}" stop-opacity=".35"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')


def led_light(x, y, color, gid, style, opacity=1, r=15):
    """The lit die of a chip LED plus the light it throws on the board."""
    return (f'<g opacity="{opacity}" style="{style}"><circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="url(#{gid})"/>'
            f'<rect x="{f(x - 3.5)}" y="{f(y - 3)}" width="7" height="6" rx="1" fill="{color}"/>'
            f'<rect x="{f(x - 1.8)}" y="{f(y - 1.5)}" width="3.6" height="3" rx=".6" fill="#fff" opacity=".85"/></g>')


def via(x, y, r=3.2):
    return (f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{GOLD}"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r * .42)}" fill="#08140e"/>')


def smd(x, y, w, h, body, rot=0):
    """A two-terminal chip part (resistor, capacitor, LED) centred on x, y."""
    e = w * .26
    g = f'<g transform="translate({f(x)} {f(y)}) rotate({rot})">'
    g += f'<rect x="{f(-w / 2 - 1.5)}" y="{f(-h / 2 - 1.5)}" width="{f(e + 2)}" height="{f(h + 3)}" fill="{GOLD}"/>'
    g += f'<rect x="{f(w / 2 - e - .5)}" y="{f(-h / 2 - 1.5)}" width="{f(e + 2)}" height="{f(h + 3)}" fill="{GOLD}"/>'
    g += f'<rect x="{f(-w / 2)}" y="{f(-h / 2)}" width="{f(w)}" height="{f(h)}" rx=".8" fill="{TIN}"/>'
    g += f'<rect x="{f(-w / 2 + e)}" y="{f(-h / 2)}" width="{f(w - 2 * e)}" height="{f(h)}" fill="{body}"/>'
    return g + "</g>"


# ------------------------------------------------------- 16-segment display
SEG_T = 6.4      # segment thickness
SEG_GAP = 1.15   # gap between neighbouring segments
CELL_W, CELL_H = 44.0, 70.0


def _hexbar(p0, p1):
    (x0, y0), (x1, y1) = p0, p1
    L = math.dist(p0, p1)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    h = SEG_T / 2
    ax, ay = x0 + ux * SEG_GAP, y0 + uy * SEG_GAP
    bx, by = x1 - ux * SEG_GAP, y1 - uy * SEG_GAP
    return [(ax, ay), (ax + ux * h + nx * h, ay + uy * h + ny * h), (bx - ux * h + nx * h, by - uy * h + ny * h),
            (bx, by), (bx - ux * h - nx * h, by - uy * h - ny * h), (ax + ux * h - nx * h, ay + uy * h - ny * h)]


def segment_shapes():
    h = SEG_T / 2
    xl, xc, xr = h, CELL_W / 2, CELL_W - h
    yt, ym, yb = h, CELL_H / 2, CELL_H - h
    s = {
        "a1": _hexbar((xl, yt), (xc, yt)), "a2": _hexbar((xc, yt), (xr, yt)),
        "g1": _hexbar((xl, ym), (xc, ym)), "g2": _hexbar((xc, ym), (xr, ym)),
        "d1": _hexbar((xl, yb), (xc, yb)), "d2": _hexbar((xc, yb), (xr, yb)),
        "f": _hexbar((xl, yt), (xl, ym)), "e": _hexbar((xl, ym), (xl, yb)),
        "b": _hexbar((xr, yt), (xr, ym)), "c": _hexbar((xr, ym), (xr, yb)),
        "i": _hexbar((xc, yt), (xc, ym)), "l": _hexbar((xc, ym), (xc, yb)),
    }
    # diagonals fill the four quadrants between the bars
    pad = h + SEG_GAP * 1.25
    x0, x1 = xl + pad, xc - pad
    y0, y1 = yt + pad, ym - pad
    dw, dh = 4.6, 7.2
    diag = [(x0, y0), (x0 + dw, y0), (x1, y1 - dh), (x1, y1), (x1 - dw, y1), (x0, y0 + dh)]
    s["h"] = diag
    s["j"] = [(CELL_W - x, y) for x, y in diag]
    s["k"] = [(x, CELL_H - y) for x, y in diag]
    s["m"] = [(CELL_W - x, CELL_H - y) for x, y in diag]
    return s


SEG_FONT = {
    "K": "f e g1 j m", "R": "a1 a2 b f e g1 g2 m", "I": "a1 a2 i l d1 d2", "T": "a1 a2 i l",
    "E": "a1 a2 f e g1 d1 d2", "S": "a1 a2 f g1 g2 c d1 d2", "H": "f e b c g1 g2",
    "M": "f e b c h j", "A": "a1 a2 b c f e g1 g2", "N": "f e b c h m", "Y": "h j l",
    "0": "a1 a2 b c d1 d2 e f j k", "1": "b c j", "2": "a1 a2 b g1 g2 e d1 d2",
    "3": "a1 a2 b g2 c d1 d2", "4": "f g1 g2 b c", "5": "a1 a2 f g1 m d1 d2",
    "6": "a1 a2 f e d1 d2 c g1 g2", "7": "a1 a2 j k", "8": "a1 a2 b c d1 d2 e f g1 g2",
    "9": "a1 a2 b c d1 d2 f g1 g2", "B": "a1 a2 b c d1 d2 i l g2", "C": "a1 a2 f e d1 d2",
    "D": "a1 a2 b c d1 d2 i l", "F": "a1 a2 f e g1", "*": "g1 g2 h i j k l m",
    "$": "a1 a2 f g1 g2 c d1 d2 i l", "+": "g1 g2 i l", "X": "h j k m", "Z": "a1 a2 j k d1 d2",
    "/": "j k", "<": "j m", ">": "h k", "%": "a1 f g1 i j k l g2 c d2",
}
NOISE = "0123456789ABCDF*$+XZ/<>%"


def seg_defs(chars):
    shapes = segment_shapes()
    out = "".join(f'<polygon id="q{n}" points="{pts(p)}"/>' for n, p in shapes.items())
    out += '<g id="q88">' + "".join(f'<use href="#q{n}"/>' for n in shapes)
    out += f'<circle cx="{f(CELL_W + 5.5)}" cy="{f(CELL_H - 3.4)}" r="3.3"/></g>'
    for ch in sorted(chars):
        out += f'<g id="c{ord(ch):x}">' + "".join(f'<use href="#q{n}"/>' for n in SEG_FONT[ch].split()) + "</g>"
    return out


# ------------------------------------------------------------------- hero
def hero():
    W, H, T = 1000, 420, 16.0
    tl = Timeline(T)
    silk = Silkscreen()
    rnd = random.Random(1307)
    holes = [(34, 34), (W - 34, 34), (34, H - 34), (W - 34, H - 34)]
    bdefs, bbody, rings = board(W, H, holes)

    words = ["KRITESH", "MANTRY"]
    S = 1.02                     # digit scale
    DW, DH = CELL_W * S, CELL_H * S
    PITCH = DW + 10
    PAD_L, PAD_R, PAD_Y = 20, 27, 20
    MOD_Y = 96
    GAP = 22
    mod_w = [PAD_L + len(wd) * DW + (len(wd) - 1) * (PITCH - DW) + PAD_R for wd in words]
    x = (W - sum(mod_w) - GAP) / 2
    modules = []
    for wd, mw in zip(words, mod_w):
        modules.append((x, wd, mw))
        x += mw + GAP
    mod_h = DH + 2 * PAD_Y

    # every character position, left to right
    digits = []
    for mx, wd, _ in modules:
        for i, ch in enumerate(wd):
            dx = mx + PAD_L + i * PITCH
            digits.append({"ch": ch, "x": dx, "y": MOD_Y + PAD_Y, "cx": dx + DW / 2})
    n = len(digits)
    mid = (n - 1) / 2

    # ---- driver chip U3 (pins along the top feed the display)
    U3_X, U3_Y, U3_W, U3_H = 412, 304, 176, 46
    pin_pitch = 11
    pin_x = [W / 2 + (p - mid) * pin_pitch for p in range(n)]

    # ---- fan-out routing: display pins down to the driver, 45 degree corners
    C = 6
    left = [p for p in range(n) if digits[p]["cx"] < pin_x[p]]
    right = [p for p in range(n) if p not in left]
    level = {}
    for rank, p in enumerate(sorted(left, key=lambda p: -p)):
        level[p] = 230 + rank * 8.5
    for rank, p in enumerate(sorted(right)):
        level[p] = 230 + rank * 8.5
    routes = []
    for p in range(n):
        xd, xp, yl = digits[p]["cx"], pin_x[p], level[p]
        sgn = 1 if xp > xd else -1
        y0 = MOD_Y + mod_h - 8
        pts_ = [(xp, U3_Y - 6), (xp, yl + C), (xp - sgn * C, yl), (xd + sgn * C, yl), (xd, yl - C), (xd, y0)]
        routes.append(pts_)   # drawn from the driver towards the display

    # ---- J1 (SPI in) to the driver's left pins
    J1_X = 84
    j1_y = [312, 327, 342]
    u3_left_y = [U3_Y + 12, U3_Y + 23, U3_Y + 34]
    spi_routes = []
    for jy, uy in zip(j1_y, u3_left_y):
        d = uy - jy
        xs = U3_X - 8 - 40
        spi_routes.append([(J1_X, jy), (xs - abs(d), jy), (xs, uy), (U3_X - 7, uy)])

    traces = ""
    for r in routes + spi_routes:
        traces += f'<path d="{path_d(r)}"/>'
    # bottom pins drop to ground vias
    misc_traces = ""
    misc_vias = ""
    for k in range(5):
        bx = W / 2 + (k - 2) * 22
        misc_traces += f'<path d="M{f(bx)} {U3_Y + U3_H + 6} V{U3_Y + U3_H + 20}"/>'
        misc_vias += via(bx, U3_Y + U3_H + 22, 3)
    # crystal Y1 on the driver's right pins
    y1x, y1y = 632, U3_Y + 23
    rx0 = U3_X + U3_W + 7
    misc_traces += (f'<path d="M{rx0} {U3_Y + 12} H{y1x - 34} L{y1x - 23} {y1y}"/>'
                    f'<path d="M{rx0} {U3_Y + 34} H{y1x + 12} L{y1x + 23} {y1y}"/>')
    traces_svg = (f'<g fill="none" stroke="{TRACE}" stroke-width="2.4" stroke-linecap="round" '
                  f'stroke-linejoin="round">{traces}{misc_traces}'
                  f'<rect x="34" y="34" width="{W - 68}" height="{H - 68}" stroke="{TRACE_DIM}" stroke-width="2"/></g>')

    # ---- timeline
    T_PWR, T_OFF = 0.25, 15.1
    SPEED = 560.0
    spi_start = 0.55
    arrive = [2.15 + p * 0.085 for p in range(n)]
    scramble_len, flick = 0.5, 0.055
    lock = [a + scramble_len for a in arrive]
    glitch = {3: 9.2, 10: 9.45}        # a later refresh re-decodes two characters

    # pulses up the fan-out
    pulses = ""
    DASH = 22
    for p, r in enumerate(routes):
        L = length(r)
        start = arrive[p] - L / SPEED
        tl.travel(f"p{p}", start, arrive[p], DASH, L)
        d = path_d(r)
        common = f'd="{d}" stroke-dasharray="{DASH} {f(L + 60)}" stroke-dashoffset="{DASH}" style="animation:p{p} {T}s linear infinite"'
        pulses += f'<path {common} stroke="{PULSE_GLOW}" stroke-opacity=".35" stroke-width="7"/>'
        pulses += f'<path {common} stroke="{PULSE}" stroke-width="2.4"/>'

    # SPI: a clock train, the bits of "KM" on MOSI, and chip-select held active
    spi_svg = ""
    cell = 6.0
    bits = "".join(f"{ord(c):08b}" for c in "KM")
    runs, cur, cnt = [], "0", 0
    for b in bits:
        if b == cur:
            cnt += 1
        else:
            runs.append(cnt * cell)
            cur, cnt = b, 1
    runs.append(cnt * cell)
    if bits[0] == "0":
        mosi = [0] + runs           # dash arrays start with a dash
    else:
        mosi = runs
    trains = {
        0: [cell / 2, cell / 2] * 16,     # sck
        1: mosi,                          # mosi
        2: [len(bits) * cell],            # cs: one long frame
    }
    for k, r in enumerate(spi_routes):
        L = length(r)
        pattern = trains[k]
        plen = sum(pattern)
        arr = list(pattern)
        if len(arr) % 2:
            arr.append(L + 40)
        else:
            arr[-1] += L + 40
        t0 = spi_start + k * 0.04
        tl.travel(f"s{k}", t0, t0 + (L + plen) / SPEED * 1.25, plen, L)
        spi_svg += (f'<path d="{path_d(r)}" stroke="{PULSE}" stroke-width="2.4" stroke-linecap="butt" '
                    f'stroke-dasharray="{" ".join(f(v) for v in arr)}" stroke-dashoffset="{f(plen)}" '
                    f'style="animation:s{k} {T}s linear infinite"/>')
    spi_end = spi_start + (length(spi_routes[0]) + 200) / SPEED * 1.25

    # ---- 16-segment digits
    used = set(d["ch"] for d in digits)
    ghost, lit, halos, noise = "", "", "", ""
    def place(x, y):
        return f"translate({f(x)} {f(y + DH)}) scale({S}) skewX(-6) translate(0 {-CELL_H})"

    for p, dg in enumerate(digits):
        tf = place(dg["x"], dg["y"])
        ghost += f'<use href="#q88" transform="{tf}"/>'
        # scramble: a run of random glyphs, each shown for one flicker
        flashes = []
        t = arrive[p]
        while t < lock[p] - 1e-6:
            flashes.append(t)
            t += flick
        if p in glitch:
            g0 = glitch[p]
            t = g0
            while t < g0 + 0.33:
                flashes.append(t)
                t += flick
        prev = dg["ch"]
        for t in flashes:
            ch = rnd.choice([c for c in NOISE if c not in (prev, dg["ch"])])
            prev = ch
            used.add(ch)
            noise += (f'<use href="#c{ord(ch):x}" transform="{tf}" class="n" '
                      f'style="animation-delay:{t:.3f}s"/>')
        # the real character: off, hot when it locks, cooling to red
        on_frames = [(0, "opacity:0;fill:" + LED_HOT)]
        def lit_at(t0):
            on_frames.extend([(t0 - Timeline.EPS, "opacity:0;fill:" + LED_HOT), (t0, "opacity:1;fill:" + LED_HOT),
                              (t0 + .38, "opacity:1;fill:" + LED_ON)])
        lit_at(lock[p])
        if p in glitch:
            g0 = glitch[p]
            on_frames.extend([(g0 - Timeline.EPS, "opacity:1;fill:" + LED_ON), (g0, "opacity:0;fill:" + LED_HOT)])
            lit_at(g0 + 0.33)
        on_frames.extend([
            (T_OFF - Timeline.EPS, "opacity:1;fill:" + LED_ON), (T_OFF, "opacity:0;fill:" + LED_ON),
            (T_OFF + .08 - Timeline.EPS, "opacity:0;fill:" + LED_ON), (T_OFF + .08, "opacity:.6;fill:" + LED_ON),
            (T_OFF + .14 - Timeline.EPS, "opacity:.6;fill:" + LED_ON), (T_OFF + .14, "opacity:0;fill:" + LED_ON),
            (T, "opacity:0;fill:" + LED_ON),
        ])
        tl.frames(f"l{p}", on_frames)
        lit += f'<use href="#c{ord(dg["ch"]):x}" transform="{tf}" style="animation:l{p} {T}s linear infinite"/>'
        # light bleeding into the diffuser behind the lit character
        hx, hy = dg["x"] + DW / 2 + 4, dg["y"] + DH / 2
        tl.steps(f"h{p}", "opacity:0", [(arrive[p], "opacity:.45"), (lock[p], "opacity:1"),
                                        (lock[p] + .4, "opacity:.62"), (T_OFF, "opacity:0")])
        halos += (f'<ellipse cx="{f(hx)}" cy="{f(hy)}" rx="{f(DW * .95)}" ry="{f(DH * .72)}" fill="url(#halo)" '
                  f'opacity=".62" style="animation:h{p} {T}s linear infinite"/>')

    flick_pct = flick / T * 100
    tl.rules.append(f"@keyframes fl{{0%{{opacity:1}}{flick_pct:.3f}%{{opacity:1}}{flick_pct + .001:.3f}%{{opacity:0}}100%{{opacity:0}}}}")

    # ---- display modules
    mods = ""
    for k, (mx, wd, mw) in enumerate(modules):
        mods += (f'<rect x="{f(mx - 5)}" y="{f(MOD_Y - 5)}" width="{f(mw + 10)}" height="{f(mod_h + 10)}" rx="3" '
                 f'fill="none" class="silkline"/>')
        mods += f'<circle cx="{f(mx - 11)}" cy="{f(MOD_Y + mod_h + 5)}" r="1.6" fill="{SILK}"/>'
        mods += (f'<rect x="{f(mx)}" y="{MOD_Y}" width="{f(mw)}" height="{f(mod_h)}" rx="4" fill="{BODY}"/>'
                 f'<rect x="{f(mx + 6)}" y="{MOD_Y + 6}" width="{f(mw - 12)}" height="{f(mod_h - 12)}" rx="2" fill="url(#face)"/>')
        mods += silk.text(f"U{k + 1}", mx - 4, MOD_Y - 11, 8)

    # ---- U3 driver
    u3 = ""
    for p in range(n):
        u3 += f'<rect x="{f(pin_x[p] - 3)}" y="{U3_Y - 12}" width="6" height="13" fill="{GOLD}"/>'
        u3 += f'<rect x="{f(pin_x[p] - 2)}" y="{U3_Y - 9}" width="4" height="10" fill="{TIN}"/>'
    for yy in u3_left_y:
        u3 += f'<rect x="{U3_X - 12}" y="{f(yy - 3)}" width="13" height="6" fill="{GOLD}"/>'
        u3 += f'<rect x="{U3_X - 9}" y="{f(yy - 2)}" width="10" height="4" fill="{TIN}"/>'
    for yy in (U3_Y + 12, U3_Y + 34):
        u3 += f'<rect x="{U3_X + U3_W - 1}" y="{f(yy - 3)}" width="13" height="6" fill="{GOLD}"/>'
        u3 += f'<rect x="{U3_X + U3_W - 1}" y="{f(yy - 2)}" width="10" height="4" fill="{TIN}"/>'
    for k in range(5):
        bx = W / 2 + (k - 2) * 22
        u3 += f'<rect x="{f(bx - 3)}" y="{U3_Y + U3_H - 1}" width="6" height="13" fill="{GOLD}"/>'
        u3 += f'<rect x="{f(bx - 2)}" y="{U3_Y + U3_H - 1}" width="4" height="10" fill="{TIN}"/>'
    u3 += f'<rect x="{U3_X}" y="{U3_Y}" width="{U3_W}" height="{U3_H}" rx="3" fill="url(#epoxy)"/>'
    u3 += f'<circle cx="{U3_X + 9}" cy="{U3_Y + U3_H - 9}" r="3" fill="#0a0a0b"/>'
    u3 += silk.text("KM16-SEG", U3_X + U3_W / 2, U3_Y + 21, 10, "middle", cls="mark")
    u3 += silk.text("2650  RKL", U3_X + U3_W / 2, U3_Y + 36, 7, "middle", cls="mark")
    u3 += silk.text("U3", U3_X - 4, U3_Y - 19, 8, "end")

    # ---- J1 header, LEDs, crystal, passives
    parts = ""
    parts += f'<rect x="{J1_X - 10}" y="{j1_y[0] - 10}" width="20" height="{j1_y[-1] - j1_y[0] + 20}" fill="none" class="silkline"/>'
    for k, jy in enumerate(j1_y):
        parts += (f'<rect x="{J1_X - 6}" y="{jy - 6}" width="12" height="12" rx="{0 if k == 0 else 6}" fill="{GOLD}"/>'
                  f'<rect x="{J1_X - 2.4}" y="{jy - 2.4}" width="4.8" height="4.8" fill="#3a3a3a"/>')
    parts += silk.text("J1", J1_X, j1_y[0] - 17, 8, "middle")
    for k, name in enumerate(["sck", "mosi", "cs"]):
        parts += silk.text(name, J1_X + 22, j1_y[k] - 5, 6.5)
    # status LEDs
    led_y = 376
    parts += smd(140, led_y, 13, 7, "#d9f5df") + silk.text("pwr", 140, led_y + 18, 6.5, "middle")
    parts += smd(176, led_y, 13, 7, "#ffe2b8") + silk.text("act", 176, led_y + 18, 6.5, "middle")
    parts += led_light(140, led_y, "#7dff9a", "lg", f"animation:pw {T}s linear infinite")
    parts += led_light(176, led_y, "#ffb347", "la", f"animation:ac {T}s linear infinite", 0)
    tl.steps("pw", "opacity:0", [(T_PWR, "opacity:1"), (T_OFF + .5, "opacity:0")])
    act = []
    t = spi_start
    while t < spi_end:
        act.append((t, "opacity:1"))
        act.append((t + .05, "opacity:.15"))
        t += .11 + rnd.random() * .06
    t = 5.0
    while t < T_OFF - .5:
        act += [(t, "opacity:1"), (t + .09, "opacity:0"), (t + .22, "opacity:1"), (t + .31, "opacity:0")]
        t += 1.6
    tl.steps("ac", "opacity:0", act)
    # crystal beside the driver
    parts += (f'<rect x="{y1x - 26}" y="{y1y - 6}" width="10" height="12" fill="{GOLD}"/>'
              f'<rect x="{y1x + 16}" y="{y1y - 6}" width="10" height="12" fill="{GOLD}"/>'
              f'<rect x="{y1x - 20}" y="{y1y - 8}" width="40" height="16" rx="8" fill="{TIN}"/>'
              f'<rect x="{y1x - 16}" y="{y1y - 4.5}" width="32" height="9" rx="4.5" fill="#e4e7ea"/>')
    parts += silk.text("Y1", y1x, y1y - 15, 8, "middle")
    parts += misc_vias

    # ---- silkscreen copy
    text = ""
    text += silk.text("KM-01", 64, 64, 13)
    text += silk.text("rev A", 64 + width("KM-01", 13) + 10, 64, 8)
    text += silk.text("github.com/kriteshmantry", W - 64, 64, 8, "end")
    text += silk.text("AI architecture enthusiast", W - 66, 350, 13, "end")
    text += silk.text("B.Tech in Artificial Intelligence, NIT Rourkela", W - 66, 372, 8.5, "end")
    for p, dg in enumerate(digits):
        text += silk.text(f"{ord(dg['ch']):02X}", dg["cx"] + 6, MOD_Y + mod_h + 18, 6.5, cls="silk hex")

    style = (
        Silkscreen.style(SILK, .93)
        + f".mark{{fill:none;stroke:{MARK};stroke-width:1.25;stroke-linecap:round;stroke-linejoin:round}}"
        + f".silkline{{stroke:{SILK};stroke-opacity:.85;stroke-width:1.3}}"
        + ".hex{opacity:.6}"
        + f".n{{opacity:0;fill:{LED_ON};animation:fl {T}s linear infinite}}"
        + tl.css()
    )
    defs = (
        bdefs + silk.defs() + seg_defs(used)
        + f'<radialGradient id="halo"><stop offset="0" stop-color="{LED_ON}" stop-opacity=".26"/>'
          f'<stop offset=".55" stop-color="{LED_ON}" stop-opacity=".07"/><stop offset="1" stop-color="{LED_ON}" stop-opacity="0"/></radialGradient>'
        + '<linearGradient id="face" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1d1718"/>'
          '<stop offset=".5" stop-color="#120e0f"/><stop offset="1" stop-color="#0d0a0b"/></linearGradient>'
        + EPOXY + led_gradient("lg", "#7dff9a") + led_gradient("la", "#ffb347")
    )
    body = (
        bbody + traces_svg
        + f'<g fill="none" stroke-linecap="round">{pulses}{spi_svg}</g>'
        + rings + mods
        + f'<g fill="{LED_OFF}">{ghost}</g>'
        + f'<g>{halos}</g>'
        + f'<g fill="{LED_ON}">{lit}</g>'
        + f"<g>{noise}</g>"
        + u3 + parts + text
    )
    return document(
        W, H, "Kritesh Mantry",
        "A circuit board powers up. Data clocks in over SPI, a driver chip fans it out, and a sixteen-segment "
        "LED display decodes the name Kritesh Mantry one character at a time.",
        style, defs, body)


# --------------------------------------------------------------- pipeline
def qfn(cx, cy, size, pins_per_side, pitch):
    """A square leadless package: gold pads peeking out on all four sides."""
    h = size / 2
    out = ""
    span = (pins_per_side - 1) * pitch
    for k in range(pins_per_side):
        o = -span / 2 + k * pitch
        out += f'<rect x="{f(cx + o - 2.5)}" y="{f(cy - h - 5)}" width="5" height="9" fill="{GOLD}"/>'
        out += f'<rect x="{f(cx + o - 2.5)}" y="{f(cy + h - 4)}" width="5" height="9" fill="{GOLD}"/>'
        out += f'<rect x="{f(cx - h - 5)}" y="{f(cy + o - 2.5)}" width="9" height="5" fill="{GOLD}"/>'
        out += f'<rect x="{f(cx + h - 4)}" y="{f(cy + o - 2.5)}" width="9" height="5" fill="{GOLD}"/>'
    out += f'<rect x="{f(cx - h)}" y="{f(cy - h)}" width="{size}" height="{size}" rx="5" fill="url(#epoxy)"/>'
    out += f'<circle cx="{f(cx - h + 9)}" cy="{f(cy - h + 9)}" r="2.6" fill="#0a0a0b"/>'
    return out


def bga(cx, cy, size, lid):
    """A lidded BGA: dark substrate, a row of capacitors, a nickel heat spreader."""
    h, l = size / 2, lid / 2
    out = f'<rect x="{f(cx - h)}" y="{f(cy - h)}" width="{size}" height="{size}" rx="4" fill="#1b2a22"/>'
    out += f'<rect x="{f(cx - h + 1)}" y="{f(cy - h + 1)}" width="{size - 2}" height="{size - 2}" rx="3.5" fill="none" stroke="#2f4a3b" stroke-width="1"/>'
    for k in range(6):
        o = -l + 8 + k * (lid - 16) / 5
        out += f'<rect x="{f(cx + o - 2.5)}" y="{f(cy + l + 3)}" width="5" height="3" fill="{GOLD}"/>'
        out += f'<rect x="{f(cx + o - 1.5)}" y="{f(cy + l + 3)}" width="3" height="3" fill="#b9a27a"/>'
    out += f'<rect x="{f(cx - l)}" y="{f(cy - l)}" width="{lid}" height="{lid}" rx="5" fill="url(#lid)"/>'
    out += f'<rect x="{f(cx - l + 3)}" y="{f(cy - l + 3)}" width="{lid - 6}" height="{lid - 6}" rx="3" fill="none" stroke="#fff" stroke-opacity=".25"/>'
    out += f'<path d="M{f(cx - h + 3)} {f(cy + h - 9)} l6 6 h-6z" fill="{GOLD}"/>'
    return out


def tssop(cx, cy, bw, bh, n, pitch):
    """A narrow package with gull-wing leads down both long sides."""
    out = ""
    span = (n - 1) * pitch
    for k in range(n):
        y = cy - span / 2 + k * pitch
        for sx in (-1, 1):
            x0 = cx + sx * bw / 2 - (11 if sx < 0 else 0)
            out += f'<rect x="{f(x0)}" y="{f(y - 3)}" width="11" height="6" fill="{GOLD}"/>'
            out += f'<rect x="{f(x0 + (2 if sx < 0 else 0))}" y="{f(y - 2)}" width="9" height="4" fill="{TIN}"/>'
    out += f'<rect x="{f(cx - bw / 2)}" y="{f(cy - bh / 2)}" width="{bw}" height="{bh}" rx="3" fill="url(#epoxy)"/>'
    out += f'<circle cx="{f(cx - bw / 2 + 8)}" cy="{f(cy - bh / 2 + 8)}" r="2.4" fill="#0a0a0b"/>'
    return out


def pipeline():
    W, H, T = 1000, 330, 6.0
    tl = Timeline(T)
    silk = Silkscreen()
    rnd = random.Random(42)
    holes = [(34, 34), (W - 34, 34), (34, H - 34), (W - 34, H - 34)]
    bdefs, bbody, rings = board(W, H, holes)
    CY = 146
    xs = [176, 398, 616, 828]
    # (marking lines, caption, package, half width to the copper, half height)
    stages = [
        (["Python"], "train, quantize", "qfn", 51, 46),
        (["Ollama"], "serve locally", "bga", 59, 59),
        (["n8n"], "automate", "tssop", 43, 52),
        (["Astro", "React"], "ship as a PWA", "qfn", 51, 46),
    ]
    LANES = [-15, 0, 15]

    traces, packets, chips, leds, text = "", "", "", "", ""
    SPEED = 230.0
    hop = [0.0, 1.0, 2.0]
    for i in range(3):
        x0, x1 = xs[i] + stages[i][3], xs[i + 1] - stages[i + 1][3]
        for li, dy in enumerate(LANES):
            r = [(x0, CY + dy), (x1, CY + dy)]
            L = length(r)
            traces += f'<path d="{path_d(r)}"/>'
            # a short burst of bits per lane
            bits = [rnd.choice([3, 5, 8]) for _ in range(rnd.choice([3, 4]))]
            arr = []
            for b in bits:
                arr += [b, 4]
            plen = sum(arr)
            arr[-1] += L + 40
            start = hop[i] + li * 0.06
            name = f"b{i}{li}"
            tl.travel(name, start, start + (L + plen) / SPEED, plen, L)
            packets += (f'<path d="{path_d(r)}" stroke-dasharray="{" ".join(f(v) for v in arr)}" '
                        f'stroke-dashoffset="{f(plen)}" style="animation:{name} {T}s linear infinite"/>')

    # feedback: from the shipped product back to the model, around the outside
    c, fy, fl, fr = 14, 270, 84, 916
    fb = [(xs[3] + stages[3][3], CY), (fr - c, CY), (fr, CY + c), (fr, fy - c), (fr - c, fy),
          (fl + c, fy), (fl, fy - c), (fl, CY + c), (fl + c, CY), (xs[0] - stages[0][3], CY)]
    L = length(fb)
    traces += f'<path d="{path_d(fb)}"/>'
    fb_start = 3.0
    fb_end = fb_start + L / 520.0
    tl.travel("fb", fb_start, fb_end, 28, L)
    common = (f'd="{path_d(fb)}" stroke-dasharray="28 {f(L + 60)}" stroke-dashoffset="28" '
              f'style="animation:fb {T}s linear infinite"')
    packets += f'<path {common} stroke="{PULSE_GLOW}" stroke-opacity=".35" stroke-width="7"/>'
    packets += f'<path {common} stroke-width="2.4"/>'
    text += silk.text("feedback", W / 2, fy + 18, 8, "middle")

    # each chip's status LED flashes as a burst lands
    arrivals = [fb_end, hop[0] + .62, hop[1] + .62, hop[2] + .62]
    cap_y = CY + 92
    for i, (marking, caption, pkg, hw, hh) in enumerate(stages):
        cx = xs[i]
        if pkg == "qfn":
            chips += qfn(cx, CY, 92, 7, 10.5)
            mark_cls = "markhi"
        elif pkg == "bga":
            chips += bga(cx, CY, 118, 90)
            mark_cls = "lidmark"
        else:
            chips += tssop(cx, CY, 64, 104, 8, 12)
            mark_cls = "markhi"
        if len(marking) == 1:
            chips += silk.text(marking[0], cx, CY + 5, 12.5, "middle", cls=mark_cls)
            chips += silk.text("2650", cx, CY + 22, 6.5, "middle", cls="mark" if pkg != "bga" else "lidmark2")
        else:
            chips += silk.text(marking[0], cx, CY - 4, 12, "middle", cls=mark_cls)
            chips += silk.text(marking[1], cx, CY + 14, 12, "middle", cls=mark_cls)
            chips += silk.text("2650", cx, CY + 30, 6.5, "middle", cls="mark")
        chips += silk.text(f"U{i + 1}", cx - hw + 3, CY - hh - 13, 8)
        text += silk.text(caption, cx, cap_y, 10.5, "middle")
        lx, ly = cx + hw - 10, CY - hh - 17
        chips += smd(lx, ly, 12, 6, "#ffe2b8")
        t0 = arrivals[i]
        tl.steps(f"d{i}", "opacity:0", [(t0, "opacity:1"), (t0 + .12, "opacity:.25"), (t0 + .2, "opacity:1"),
                                       (t0 + .45, "opacity:0")])
        leds += led_light(lx, ly, "#ffb347", "la", f"animation:d{i} {T}s linear infinite", 0)

    text += silk.text("KM-02", 64, 62, 13) + silk.text("rev A", 64 + width("KM-02", 13) + 10, 62, 8)
    text += silk.text("model to product", W - 64, 62, 8, "end")

    style = (Silkscreen.style(SILK, .93)
             + f".mark{{fill:none;stroke:{MARK};stroke-width:1.25;stroke-linecap:round;stroke-linejoin:round}}"
             + ".markhi{fill:none;stroke:#a9acb3;stroke-width:1.35;stroke-linecap:round;stroke-linejoin:round}"
             + ".lidmark,.lidmark2{fill:none;stroke:#3b3f45;stroke-width:1.4;stroke-linecap:round;stroke-linejoin:round}"
             + ".lidmark2{stroke:#666b72}"
             + tl.css())
    defs = (bdefs + silk.defs() + EPOXY + led_gradient("la", "#ffb347")
            + '<linearGradient id="lid" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#d9dde1"/>'
              '<stop offset=".55" stop-color="#b4b9bf"/><stop offset="1" stop-color="#9aa0a7"/></linearGradient>')
    body = (bbody
            + f'<g fill="none" stroke="{TRACE}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">{traces}</g>'
            + f'<g fill="none" stroke="{PULSE}" stroke-width="2.4" stroke-linecap="butt">{packets}</g>'
            + rings + chips + leds + text)
    return document(W, H, "From model to product",
                    "Four chips on a circuit board, wired left to right: Python trains and quantizes a model, "
                    "Ollama serves it locally, n8n automates the workflow around it, and Astro with React ships it "
                    "as a progressive web app. Bursts of data hop from chip to chip, and a feedback line carries "
                    "what was learned back to the start.",
                    style, defs, body)


# ------------------------------------------------------------ tech stack
def stack():
    W, H, P = 1000, 450, 5.6
    silk = Silkscreen()
    holes = [(34, 34), (W - 34, 34), (34, H - 34), (W - 34, H - 34)]
    bdefs, bbody, rings = board(W, H, holes)

    CX, CY, SIZE = 500, 238, 196
    N, PITCH = 14, 12.4
    h = SIZE / 2
    span = (N - 1) * PITCH
    pin_off = [-span / 2 + k * PITCH for k in range(N)]

    groups_l = [("languages", ["C++", "Python", "JavaScript"]),
                ("frontend", ["Astro", "React", "Tailwind CSS"])]
    groups_r = [("self-hosting", ["Ollama", "n8n", "Linux"]),
                ("hardware, design", ["Xilinx Vivado", "Figma"]),
                ("everyday", ["Git", "VS Code"])]

    def layout(groups):
        rows, y = [], 0.0
        for gi, (gname, items) in enumerate(groups):
            if gi:
                y += 22
            for k, it in enumerate(items):
                rows.append((gi, gname, it, y, k == 0, k == len(items) - 1))
                y += 30
        total = y - 30
        return [(gi, gn, it, CY - total / 2 + yy, first, last) for gi, gn, it, yy, first, last in rows]

    # pins in chase order: top L->R, right T->B, bottom R->L, left B->T
    pins = []
    for o in pin_off:
        pins.append(("t", CX + o, CY - h))
    for o in pin_off:
        pins.append(("r", CX + h, CY + o))
    for o in reversed(pin_off):
        pins.append(("b", CX + o, CY + h))
    for o in reversed(pin_off):
        pins.append(("l", CX - h, CY + o))
    NP = len(pins)

    def pin_index(side, y):
        cands = [i for i, p in enumerate(pins) if p[0] == side]
        return min(cands, key=lambda i: abs(pins[i][2] - y))

    traces, shots, labels, leads, glints, decor = "", "", "", "", "", ""
    LEAD = 13
    taken = set()
    for side, groups, sgn in (("l", groups_l, -1), ("r", groups_r, 1)):
        rows = layout(groups)
        lab_x = CX + sgn * (h + 118)
        widest = max(width(it, 13) for _, items in groups for it in items)
        bracket_x = lab_x + sgn * (widest + 22)
        for gi, gname, item, y, first, last in rows:
            pi = pin_index(side, y)
            while pi in taken:
                pi += 1
            taken.add(pi)
            _, px, py = pins[pi]
            x0 = px + sgn * LEAD
            jog = y - py
            xa = CX + sgn * (h + 46)
            xb = xa + sgn * abs(jog)
            end = lab_x - sgn * 14
            route = [(x0, py), (xa, py), (xb, y), (end, y)]
            traces += f'<path d="{path_d(route)}"/>'
            delay = pi / NP * P - P
            shots += (f'<path d="{path_d(route)}" pathLength="100" stroke-dasharray="16 200" stroke-dashoffset="16" '
                      f'style="animation-delay:{delay:.3f}s"/>')
            decor += via(end, y, 4)
            glints += (f'<circle cx="{f(end)}" cy="{f(y)}" r="12" fill="url(#ping)" class="ping" '
                       f'style="animation-delay:{delay:.3f}s"/>')
            anchor = "end" if sgn < 0 else "start"
            labels += silk.text(item, lab_x, y + 6.5, 13, anchor)
        # group names sit outside a bracket that spans the group
        for gi, (gname, items) in enumerate(groups):
            ys = [y for g, _, _, y, _, _ in rows if g == gi]
            y0, y1 = ys[0] - 10, ys[-1] + 10
            tick = -sgn * 6
            decor += (f'<path d="M{f(bracket_x + tick)} {f(y0)} H{f(bracket_x)} V{f(y1)} H{f(bracket_x + tick)}" '
                      f'class="silkline" fill="none"/>')
            labels += silk.text(gname, bracket_x + sgn * 10, (y0 + y1) / 2 + 3.5, 7.5,
                                "start" if sgn > 0 else "end", cls="silk dim")

    # unbonded pins on top and bottom run to vias, like decoupling and ground
    for i, (side, px, py) in enumerate(pins):
        if side in "tb" and i % 2 == 0:
            d = -1 if side == "t" else 1
            y1 = py + d * (LEAD + 16)
            traces += f'<path d="M{f(px)} {f(py + d * LEAD)} V{f(y1)}"/>'
            decor += via(px, y1 + d * 3, 3)

    for i, (side, px, py) in enumerate(pins):
        horiz = side in "lr"
        d = {"t": -1, "l": -1, "b": 1, "r": 1}[side]
        if horiz:
            x0 = px if d > 0 else px - LEAD
            leads += f'<rect x="{f(x0 - (1 if d > 0 else 0))}" y="{f(py - 3.4)}" width="{LEAD + 1}" height="6.8" fill="{GOLD}"/>'
            leads += f'<rect x="{f(x0 + (0 if d > 0 else 2))}" y="{f(py - 2)}" width="{LEAD - 2}" height="4" fill="{TIN}"/>'
            glow = f'<rect x="{f(x0 + (0 if d > 0 else 2))}" y="{f(py - 2)}" width="{LEAD - 2}" height="4"'
        else:
            y0 = py if d > 0 else py - LEAD
            leads += f'<rect x="{f(px - 3.4)}" y="{f(y0 - (1 if d > 0 else 0))}" width="6.8" height="{LEAD + 1}" fill="{GOLD}"/>'
            leads += f'<rect x="{f(px - 2)}" y="{f(y0 + (0 if d > 0 else 2))}" width="4" height="{LEAD - 2}" fill="{TIN}"/>'
            glow = f'<rect x="{f(px - 2)}" y="{f(y0 + (0 if d > 0 else 2))}" width="4" height="{LEAD - 2}"'
        dl = f"animation-delay:{i / NP * P - P:.3f}s"
        tip_x = px + (d * LEAD / 2 if horiz else 0)
        tip_y = py + (0 if horiz else d * LEAD / 2)
        glints += (f'<g class="chase" style="{dl}"><circle cx="{f(tip_x)}" cy="{f(tip_y)}" r="11" fill="url(#ping)"/>'
                   + glow + f' fill="{PULSE}"/></g>')

    chip = f'<rect x="{CX - h}" y="{CY - h}" width="{SIZE}" height="{SIZE}" rx="6" fill="url(#epoxy)"/>'
    chip += f'<circle cx="{CX - h + 16}" cy="{CY - h + 16}" r="5" fill="#0b0b0c"/>'
    chip += silk.text("KM2026", CX, CY - 4, 24, "middle", cls="markhi")
    chip += silk.text("AI architecture", CX, CY + 22, 9, "middle", cls="mark")
    chip += silk.text("2650  RKL", CX, CY + 40, 7.5, "middle", cls="mark")
    chip += silk.text("U1", CX - h - 4, CY - h - LEAD - 6, 9, "end")

    text = silk.text("KM-03", 64, 62, 13) + silk.text("rev A", 64 + width("KM-03", 13) + 10, 62, 8)
    text += silk.text("pinout", W - 64, 62, 8, "end")

    chase_pct = 0.9 / P * 100
    style = (Silkscreen.style(SILK, .93)
             + f".mark{{fill:none;stroke:{MARK};stroke-width:1.25;stroke-linecap:round;stroke-linejoin:round}}"
             + ".markhi{fill:none;stroke:#a9acb3;stroke-width:1.4;stroke-linecap:round;stroke-linejoin:round}"
             + f".silkline{{stroke:{SILK};stroke-opacity:.6;stroke-width:1.2}}"
             + ".dim{opacity:.62}"
             + f".chase{{opacity:0;animation:ch {P}s linear infinite}}"
             + f"@keyframes ch{{0%{{opacity:1}}{chase_pct * .4:.2f}%{{opacity:.55}}{chase_pct:.2f}%{{opacity:0}}100%{{opacity:0}}}}"
             + f"#shots path{{animation:sh {P}s linear infinite}}"
             + f"@keyframes sh{{0%{{stroke-dashoffset:16}}12%{{stroke-dashoffset:-100}}100%{{stroke-dashoffset:-100}}}}"
             + f".ping{{opacity:0;animation:pg {P}s linear infinite}}"
             + "@keyframes pg{0%,9%{opacity:0}12%{opacity:1}26%{opacity:0}100%{opacity:0}}")
    defs = (bdefs + silk.defs() + EPOXY
            + f'<radialGradient id="ping"><stop offset="0" stop-color="{PULSE}" stop-opacity=".95"/>'
              f'<stop offset=".4" stop-color="{PULSE_GLOW}" stop-opacity=".35"/>'
              f'<stop offset="1" stop-color="{PULSE_GLOW}" stop-opacity="0"/></radialGradient>')
    body = (bbody
            + f'<g fill="none" stroke="{TRACE}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">{traces}</g>'
            + f'<g id="shots" fill="none" stroke="{PULSE}" stroke-width="2.6" stroke-linecap="round">{shots}</g>'
            + rings + decor + leads + chip + glints + labels + text)
    return document(W, H, "Tech stack",
                    "A square chip drawn as a pinout. Its labelled pins are the tools I use: C++, Python and "
                    "JavaScript; Astro, React and Tailwind CSS; Ollama, n8n and Linux for self-hosting; Xilinx "
                    "Vivado and Figma; Git and VS Code. A light runs around the pins and fires a pulse out to each "
                    "label as it passes.",
                    style, defs, body)


# ------------------------------------------------------------ redstone
def footer():
    PX = 5                      # one texture pixel
    B = 8 * PX                  # one block
    COLS, ROWS = 25, 3
    W, H, T = COLS * B, ROWS * B, 7.0
    tl = Timeline(T)
    rnd = random.Random(7)

    # smooth stone: a flat face inside a slightly darker rim
    cells = ""
    for yy in range(8):
        for xx in range(8):
            if xx in (0, 7) or yy in (0, 7):
                v = rnd.choice(["#858585", "#8b8b8b", "#808080"])
            else:
                v = rnd.choice(["#a2a2a2"] * 6 + ["#9b9b9b", "#a8a8a8", "#9f9f9f"])
            cells += f'<rect x="{xx}" y="{yy}" width="1" height="1" fill="{v}"/>'
    stone = (f'<pattern id="stone" width="{B}" height="{B}" patternUnits="userSpaceOnUse">'
             f'<g transform="scale({PX})">{cells}</g></pattern>')
    floor = f'<rect width="{W}" height="{H}" fill="url(#stone)"/>'

    row_y = B                   # the circuit runs along the middle row
    LEVER, REP, LAMP = 0, 15, 24
    dust_cols = [c for c in range(1, LAMP) if c != REP]

    # where every block gets its power from, and how strong it is
    t_on0, hold = 0.6, 4.0
    strength, t_on = {}, {}
    s, t = 15, t_on0 + .05
    for c in range(1, REP):
        strength[c], t_on[c] = s, t
        s -= 1
        t += .035
    t_rep = t + .3                       # a repeater set to three ticks
    t = t_rep + .03
    s = 15
    for c in range(REP + 1, LAMP):
        strength[c], t_on[c] = s, t
        s -= 1
        t += .035
    t_lamp = t + .02

    def dust_color(level, lit):
        """(speckle, core): unpowered dust is maroon, powered dust brightens with signal strength."""
        if not lit:
            return "#3e0805", "#5a0f09"
        k = .45 + .55 * level / 15
        r, g, b = int(110 + 145 * k), int(6 + 26 * k * k), int(4 + 10 * k)
        return f"#{int(r * .62):02x}{int(g * .5):02x}{int(b * .5):02x}", f"#{r:02x}{g:02x}{b:02x}"

    def dust_pixels(seed, col_dark, col_light):
        # a two-pixel line with a ragged edge, like dust laid on a block
        rr = random.Random(seed)
        px = f'<rect x="0" y="3" width="8" height="2" fill="{col_light}"/>'
        for xx in range(8):
            if rr.random() < .18:
                px += f'<rect x="{xx}" y="{rr.choice((3, 4))}" width="1" height="1" fill="{col_dark}"/>'
            if rr.random() < .3:
                px += f'<rect x="{xx}" y="{rr.choice((2, 5))}" width="1" height="1" fill="{col_dark}"/>'
        return px

    blocks = ""
    for c in dust_cols:
        x = c * B
        off_s, off_c = dust_color(0, False)
        on_s, on_c = dust_color(strength[c], True)
        blocks += f'<g transform="translate({x} {row_y}) scale({PX})">{dust_pixels(c, off_s, off_c)}</g>'
        blocks += (f'<g transform="translate({x} {row_y}) scale({PX})" class="rs" '
                   f'style="animation-delay:{t_on[c] - T:.3f}s">{dust_pixels(c, on_s, on_c)}</g>')
    hold_pct = hold / T * 100
    tl.rules.append(f"@keyframes rs{{0%{{opacity:1}}{hold_pct:.2f}%{{opacity:1}}{hold_pct + .01:.2f}%{{opacity:0}}100%{{opacity:0}}}}")

    # particles drift up off powered dust
    parts = ""
    for c in dust_cols:
        for k in range(2):
            st = t_on[c] + .2 + rnd.random() * (hold - 1.2)
            px_ = c * B + rnd.randint(1, 6) * PX
            py_ = row_y + rnd.choice((2, 5)) * PX
            parts += (f'<rect x="{px_}" y="{py_}" width="{PX}" height="{PX}" fill="#ff5a3c" class="pt" '
                      f'style="animation-delay:{st - T:.3f}s"/>')
    tl.rules.append("@keyframes pt{0%{opacity:.95;transform:translateY(0)}9%{opacity:0;transform:translateY(-22px)}"
                    "100%{opacity:0;transform:translateY(-22px)}}")

    # lever: cobblestone base, handle thrown one way or the other
    lx, ly = LEVER * B, row_y
    lever = (f'<g transform="translate({lx} {ly}) scale({PX})">'
             '<rect x="2" y="1" width="4" height="6" fill="#5f5f5f"/><rect x="2" y="1" width="4" height="1" fill="#777"/>'
             '<rect x="2" y="1" width="1" height="6" fill="#6e6e6e"/><rect x="5" y="2" width="1" height="5" fill="#4a4a4a"/>'
             '<rect x="2" y="6" width="4" height="1" fill="#444"/><rect x="3" y="3" width="2" height="2" fill="#3a3a3a"/></g>')
    lever += (f'<g transform="translate({lx} {ly}) scale({PX})" class="lv-off">'
              '<rect x="3" y="0" width="2" height="4" fill="#8a6536"/><rect x="4" y="0" width="1" height="4" fill="#6b4c28"/>'
              '<rect x="3" y="0" width="2" height="1" fill="#4f381e"/></g>')
    lever += (f'<g transform="translate({lx} {ly}) scale({PX})" class="lv-on" opacity="0">'
              '<rect x="3" y="4" width="2" height="4" fill="#8a6536"/><rect x="4" y="4" width="1" height="4" fill="#6b4c28"/>'
              '<rect x="3" y="7" width="2" height="1" fill="#4f381e"/></g>')
    tl.steps("lvon", "opacity:0", [(t_on0, "opacity:1"), (t_on0 + hold, "opacity:0")])
    tl.steps("lvoff", "opacity:1", [(t_on0, "opacity:0"), (t_on0 + hold, "opacity:1")])

    # repeater: smooth slab, a line of dust, and two torches set three ticks apart
    rx = REP * B
    rep = (f'<g transform="translate({rx} {row_y}) scale({PX})">'
           '<rect width="8" height="8" fill="#a7a7a7"/><rect width="8" height="1" fill="#b8b8b8"/>'
           '<rect y="7" width="8" height="1" fill="#949494"/>'
           '<rect x="0" y="3.5" width="8" height="1" fill="#4a0d08"/>'
           '<rect x="1" y="3" width="2" height="2" fill="#5a1a10"/><rect x="5" y="3" width="2" height="2" fill="#5a1a10"/></g>')
    rep += (f'<g transform="translate({rx} {row_y}) scale({PX})" class="rp" opacity="0">'
            '<rect x="0" y="3.5" width="8" height="1" fill="#e5281a"/>'
            '<rect x="1" y="3" width="2" height="2" fill="#ff4a26"/><rect x="5" y="3" width="2" height="2" fill="#ff4a26"/>'
            '<rect x="1.5" y="3.5" width="1" height="1" fill="#ffd2a8"/><rect x="5.5" y="3.5" width="1" height="1" fill="#ffd2a8"/></g>')
    tl.steps("rp", "opacity:0", [(t_rep, "opacity:1"), (t_rep + hold, "opacity:0")])

    # lamp: dark glass that lights warm, throwing light on its neighbours
    mx = LAMP * B
    lamp_off = ""
    lamp_on = ""
    for yy in range(8):
        for xx in range(8):
            edge = xx in (0, 7) or yy in (0, 7)
            grid = xx in (3, 4) or yy in (3, 4)
            if edge:
                a, b2 = "#3b2614", "#6d4a26"
            elif grid:
                a, b2 = "#4a3018", "#e8b04a"
            else:
                a = rnd.choice(["#6a4421", "#7a5228", "#5d3a1b"])
                b2 = rnd.choice(["#ffe9a8", "#ffd77a", "#fff4cf"])
            lamp_off += f'<rect x="{xx}" y="{yy}" width="1" height="1" fill="{a}"/>'
            lamp_on += f'<rect x="{xx}" y="{yy}" width="1" height="1" fill="{b2}"/>'
    lamp = f'<g transform="translate({mx} {row_y}) scale({PX})">{lamp_off}</g>'
    lamp += (f'<g class="lp" opacity="0"><rect x="{mx - 3 * B}" y="0" width="{4 * B}" height="{H}" fill="url(#lampglow)"/>'
             f'<g transform="translate({mx} {row_y}) scale({PX})">{lamp_on}</g></g>')
    tl.steps("lp", "opacity:0", [(t_lamp, "opacity:1"), (t_rep + hold + .2, "opacity:0")])

    style = ("svg{shape-rendering:crispEdges}"
             f".rs{{opacity:0;animation:rs {T}s linear infinite}}"
             f".pt{{opacity:0;animation:pt {T}s linear infinite}}"
             f".lv-on{{animation:lvon {T}s linear infinite}}.lv-off{{animation:lvoff {T}s linear infinite}}"
             f".rp{{animation:rp {T}s linear infinite}}.lp{{animation:lp {T}s linear infinite}}"
             + tl.css())
    # the un-animated picture is the circuit switched on
    style += ("@media (prefers-reduced-motion:reduce){.rs,.rp,.lp,.lv-on{opacity:1!important}"
              ".lv-off,.pt{opacity:0!important}}")
    defs = (stone + f'<clipPath id="round"><rect width="{W}" height="{H}" rx="14"/></clipPath>'
            '<radialGradient id="lampglow" cx="75%" cy="50%" r="60%"><stop offset="0" stop-color="#ffd77a" stop-opacity=".55"/>'
            '<stop offset="1" stop-color="#ffd77a" stop-opacity="0"/></radialGradient>')
    body = f'<g clip-path="url(#round)">{floor}{blocks}{rep}{lever}{lamp}{parts}</g>'
    return document(W, H, "A redstone line",
                    "Pixel art of a redstone circuit seen from above. A lever is thrown, the dust lights up block "
                    "by block and dims as the signal weakens, a repeater restores it after a three-tick delay, "
                    "and a redstone lamp at the end switches on.",
                    style, defs, body)


def main():
    OUT.mkdir(exist_ok=True)
    files = {"hero.svg": hero(), "pipeline.svg": pipeline(), "stack.svg": stack(), "redstone.svg": footer()}
    for name, svg in files.items():
        (OUT / name).write_text(svg)
        print(f"assets/{name}  {len(svg) / 1024:.1f} KiB")


if __name__ == "__main__":
    main()
