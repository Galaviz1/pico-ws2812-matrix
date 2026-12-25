"""Fire animations for the WS2812B display: three patterns.

    ./run_on_pico.sh fire.py            run them on the panel (Ctrl-C stops)
    python3 preview.py fire             render all three to docs/fire.gif
    python3 preview.py fire candles     render one pattern to docs/fire-candles.gif

The patterns:
  campfire  a heat simulation: a flickering fuel bed under the bottom row,
            heat rising and cooling row by row, so flames lick up and break
            off in deep red, orange and yellow
  candles   one candle per 8x8 panel, each flame swaying, stretching and
            flickering on its own above a wax body
  tree      the channel's tree icon catches fire at the base, the fire climbs
            through it throwing sparks, and it burns down to glowing embers

Set PATTERN to play just one of them in a loop instead of all three in turn.
Sized from config, like sign.py: one 8x8 panel or two side by side as 16x8.
frames() only computes colours, so preview.py shows exactly what the panel will.
"""

import random

import config

W = config.WIDTH
H = config.HEIGHT
OFF = (0, 0, 0)

PATTERN = None            # None = all three in turn, or "campfire", "candles", "tree"

# None uses config.BRIGHTNESS. At 0.03 each channel only has about 8 visible
# steps, so orange and yellow blur into red. 0.08 or more shows the gradient.
# MAX_MA still caps the current, whatever this is set to.
BRIGHTNESS = None

CAMPFIRE_STEPS = 160      # x CAMPFIRE_MS: ~8 s
CAMPFIRE_MS = 50
COOLING = 46              # most heat a cell loses per row it rises: higher = shorter flames

CANDLE_STEPS = 130        # x CANDLE_MS: ~8 s
CANDLE_MS = 60

TREE_MS = 60
TREE_HOLD = 18            # frames the green tree stands before it catches
GROUND_RAMP = 15          # frames for the ground fire to flare up, and to die down

# Same tree as sign.py, copied so this file runs without sign.py on the board.
TREE = [
    "..####..",
    ".######.",
    "########",
    "########",
    ".######.",
    "...##...",
    "..####..",
    "########",
]
MINT = (40, 230, 140)


def _make_palette():
    """Heat 0-255 -> colour: off, deep red, red, orange, yellow, hot yellow-white.

    Everything below 40 is off, and the darkest red is already 110, because
    dim values vanish at low BRIGHTNESS (0.03 x 30 rounds down to 0).
    """
    pal = []
    for h in range(256):
        if h < 40:
            c = OFF
        elif h < 110:
            t = (h - 40) / 70
            c = (int(110 + 145 * t), 0, 0)
        elif h < 190:
            t = (h - 110) / 80
            c = (255, int(190 * t), 0)
        else:
            t = (h - 190) / 65
            c = (255, int(190 + 50 * t), int(120 * t))
        pal.append(c)
    return pal


PAL = _make_palette()


def _scale(c, f):
    return (int(c[0] * f), int(c[1] * f), int(c[2] * f))


def _fade_out(px, steps=10, ms=50):
    for i in range(steps - 1, -1, -1):
        f = i / steps
        yield [_scale(c, f) for c in px], ms


def _rise(heat):
    """Move heat up one row, spread it sideways a little, and cool it.

    heat has H + 1 rows; row H is the fuel bed below the visible panel. Rows are
    worked from the top down, so each reads the row under it as it was last
    frame, and heat climbs exactly one row per frame.
    """
    for y in range(H):
        src, row = heat[y + 1], heat[y]
        for x in range(W):
            left = src[x - 1] if x else src[x]
            right = src[x + 1] if x < W - 1 else src[x]
            v = (left + 2 * src[x] + right) // 4 - random.randint(0, COOLING)
            row[x] = v if v > 0 else 0


# --- 1. Campfire ------------------------------------------------------------

def _bed_fuel():
    """Peak heat of the fuel bed per column: hottest in the middle, so it reads
    as one fire, not a wall."""
    mid = (W - 1) / 2
    return [int(255 - 175 * abs(x - mid) / (W / 2)) for x in range(W)]


def _stoke(bed, fuel, level=1.0):
    """Refill the fuel bed for one frame, scaled by level (0 = out, 1 = full).
    A few cold gaps each frame make the flames break up."""
    for x in range(W):
        if random.random() < 0.85:
            bed[x] = int(random.randint(fuel[x] * 2 // 3, fuel[x]) * level)
        else:
            bed[x] = 0


def campfire(steps=CAMPFIRE_STEPS):
    """A fuel bed flickering under the bottom row, its heat rising as flames."""
    heat = [[0] * W for _ in range(H + 1)]
    fuel = _bed_fuel()
    px = [OFF] * (W * H)
    for _ in range(steps):
        _stoke(heat[H], fuel)
        _rise(heat)
        px = [PAL[heat[y][x]] for y in range(H) for x in range(W)]
        yield px, CAMPFIRE_MS
    yield from _fade_out(px)


# --- 2. Candles -------------------------------------------------------------

WAX = (150, 150, 175)         # a white candle, cool so it never reads as flame
WAX_LIT = (210, 190, 170)     # top of the wax, warmed by the flame
FLAME = [                     # from the base of the flame up to its tip
    (255, 235, 150),          # hot core
    (255, 170, 0),            # yellow-orange
    (255, 90, 0),             # orange
    (210, 25, 0),             # red tip
]
GLOW = (120, 35, 0)           # faint light beside the base of the flame


def candles(steps=CANDLE_STEPS):
    """One 2-wide candle centred on each 8x8 panel, flames moving independently."""
    xs = [x0 + 3 for x0 in range(0, W - 7, 8)] or [W // 2 - 1]
    base = H - 4              # the flame's bottom row; the wax is the 3 rows below
    state = [[3, 0] for _ in xs]   # per candle: flame height, sway (-1, 0, +1)
    px = [OFF] * (W * H)
    for _ in range(steps):
        px = [OFF] * (W * H)

        def put(x, y, c):
            if 0 <= x < W and 0 <= y < H:
                px[y * W + x] = c

        for i, cx in enumerate(xs):
            s = state[i]
            s[0] = random.choice((2, 3, 3, 4, 4, 4))
            if random.random() < 0.25:
                s[1] = random.choice((-1, 0, 0, 1))
            height, sway = s
            level = 0.8 + 0.2 * random.random()
            for y in range(base + 1, H):
                c = WAX_LIT if y == base + 1 else WAX
                put(cx, y, c)
                put(cx + 1, y, c)
            for d in range(height):
                c = _scale(FLAME[d], level)
                y = base - d
                if d < 2:
                    put(cx, y, c)                 # wide part of the flame
                    put(cx + 1, y, c)
                else:
                    tip = cx + (1 if sway > 0 else 0)
                    if d == 3:
                        tip += sway               # the tip leans furthest
                    put(tip, y, c)
            if random.random() < 0.7:
                put(cx - 1, base, GLOW)
                put(cx + 2, base, GLOW)
        yield px, CANDLE_MS
    yield from _fade_out(px)


# --- 3. The tree burns ------------------------------------------------------

def burning_tree(hold=TREE_HOLD, ground=0):
    """The tree catches at the base, burns up and down, and leaves embers.

    hold: frames the green tree stands first (0 when sign.py has just shown it).
    ground: once the last of the tree has caught and burnt, keep a fire going
    from the bottom of the panel for this many frames (it flares up over the
    embers, holds, then dies down), so the fire doesn't stop with the tree.
    """
    xoff = (W - len(TREE[0])) // 2
    tree = {}                 # (x, y) -> -1 standing, >0 frames of fuel left, 0 burnt
    for y, row in enumerate(TREE):
        for x, ch in enumerate(row):
            if ch == "#":
                tree[(xoff + x, y)] = -1
    ember = {}                # burnt cell -> glow 0-255, dying away
    sparks = []               # [x, y] rising one row per frame
    heat = [[0] * W for _ in range(H + 1)]
    fuel = _bed_fuel()
    after = -1                # frames since the tree finished burning
    green = _scale(MINT, 0.8)

    def draw():
        px = [OFF] * (W * H)
        for y in range(H):
            for x in range(W):
                h = heat[y][x]
                state = tree.get((x, y))
                if h >= 40:
                    px[y * W + x] = PAL[h]
                elif state == -1:
                    px[y * W + x] = green
                elif ember.get((x, y), 0) > 30:
                    e = ember[(x, y)]
                    px[y * W + x] = (e, e // 10, 0)
        for x, y in sparks:
            if 0 <= x < W and 0 <= y < H:
                px[y * W + x] = (255, 200, 60)
        return px

    for _ in range(hold):
        yield draw(), TREE_MS

    mid = xoff + 3
    tree[(mid, H - 1)] = random.randint(6, 12)        # the first flame, at the base
    tree[(mid + 1, H - 1)] = random.randint(6, 12)
    px = draw()
    for _ in range(400):                              # cap; normally ends after ~180 frames
        burning = [p for p, f in tree.items() if f > 0]
        standing = [p for p, f in tree.items() if f == -1]
        if not burning and standing:
            # The flames died before reaching every branch: a flare-up lights
            # one that's left, so the tree always burns down completely.
            burning = [random.choice(standing)]
            tree[burning[0]] = random.randint(6, 12)
        # Catch: fire climbs fast, spreads sideways slower, creeps down slowest.
        for (x, y), f in list(tree.items()):
            if f != -1:
                continue
            chance = 0.0
            for dx, dy, p in ((0, 1, 0.14), (-1, 1, 0.09), (1, 1, 0.09),
                              (-1, 0, 0.10), (1, 0, 0.10), (0, -1, 0.04)):
                n = (x + dx, y + dy)
                if tree.get(n, 0) > 0:
                    chance += p
                elif n in ember:
                    chance += p / 4       # embers still light what they touch
            if heat[y][x] > 200:
                chance += 0.04
            if random.random() < chance:
                tree[(x, y)] = random.randint(6, 12)
        if not burning and not standing:
            after += 1
        if ground and after >= 0:
            if after < ground:
                _stoke(heat[H], fuel, min(1.0, (after + 1) / GROUND_RAMP))
            else:
                _stoke(heat[H], fuel, max(0.0, 1 - (after - ground) / GROUND_RAMP))
        _rise(heat)
        for x, y in burning:
            heat[y][x] = max(heat[y][x], random.randint(180, 255))
            tree[(x, y)] -= 1
            if tree[(x, y)] == 0:
                ember[(x, y)] = random.randint(150, 200)
            if random.random() < 0.06:
                sparks.append([x, y - 1])
        for k in list(ember):
            ember[k] -= random.randint(1, 5)
            if ember[k] <= 0:
                del ember[k]
        for s in sparks:
            s[1] -= 1
            s[0] += random.choice((-1, 0, 0, 1))
        sparks[:] = [s for s in sparks if s[1] >= 0]
        px = draw()
        yield px, TREE_MS
        if not burning and not standing and not ember and not sparks \
                and (not ground or after >= ground + GROUND_RAMP) \
                and max(max(r) for r in heat) < 40:
            break
    yield [OFF] * (W * H), 600


PATTERNS = {"campfire": campfire, "candles": candles, "tree": burning_tree}


def frames(pattern=None):
    """One cycle: the named pattern, or all three in turn."""
    pattern = pattern or PATTERN
    names = [pattern] if pattern else ["campfire", "candles", "tree"]
    for name in names:
        yield from PATTERNS[name]()


def main():
    import time
    from matrix import Matrix

    m = Matrix(brightness=BRIGHTNESS if BRIGHTNESS is not None else config.BRIGHTNESS)
    print("Fire running (%s). Ctrl-C to stop." % (PATTERN or "all three patterns"))
    try:
        while True:
            for px, ms in frames():
                m.frame(px)
                m.show()
                time.sleep_ms(ms)
    except KeyboardInterrupt:
        pass
    finally:
        m.clear()
        m.show()
        print("stopped, panel cleared")


if __name__ == "__main__":
    main()
