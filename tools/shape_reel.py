"""Work out how one swarm of points becomes six shapes. Needs numpy and scipy; the page itself only reads reel.json.

Every shape holds the same number of blue and amber points. Between two shapes, each point is given its
destination by optimal transport: the exact assignment with the least total squared travel.
"""
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

import profile_art as art

BLUE, AMBER = 620, 140
rng = np.random.default_rng(7)


def along(lines, n, jitter=.9):
    """n points spaced evenly along polylines."""
    parts = [(np.array(a, float), np.array(b, float)) for line in lines for a, b in zip(line, line[1:])]
    ends = np.cumsum([np.linalg.norm(b - a) for a, b in parts])
    out = []
    for d in (np.arange(n) + .5) * ends[-1] / n:
        i = int(np.searchsorted(ends, d))
        a, b = parts[i]
        size = np.linalg.norm(b - a)
        out.append(a + (b - a) * (d - ends[i] + size) / size)
    return np.array(out) + rng.normal(0, jitter, (n, 2))


def disc(x, y, r, n):
    """n points filling a disc in a sunflower pattern."""
    k = np.arange(n) + .5
    a = k * math.pi * (3 - math.sqrt(5))
    return np.stack([x + r * np.sqrt(k / n) * np.cos(a), y + r * np.sqrt(k / n) * np.sin(a)], 1)


def ring(x, y, r):
    return [(x + r * math.cos(t), y + r * math.sin(t)) for t in np.linspace(0, math.tau, 33)]


def rounded(x, y, w, h, r):
    corner = lambda cx, cy, a: [(cx + r * math.cos(a + t), cy + r * math.sin(a + t)) for t in np.linspace(0, math.pi / 2, 7)]
    line = corner(x + w - r, y + r, -math.pi / 2) + corner(x + w - r, y + h - r, 0) + corner(x + r, y + h - r, math.pi / 2) + corner(x + r, y + r, math.pi)
    return line + line[:1]


def network():
    layers = [[(-185 + 123 * i, (j - (n - 1) / 2) * 62) for j in range(n)] for i, n in enumerate((4, 6, 6, 3))]
    path = [layers[0][1], layers[1][3], layers[2][2], layers[3][1]]
    nodes = [p for layer in layers for p in layer if p not in path]
    links = [[a, b] for left, right in zip(layers, layers[1:]) for a in left for b in right if abs(a[1] - b[1]) < 70 and not (a in path and b in path)]
    dots = np.concatenate([disc(*p, 12, 17) for p in nodes])
    return np.concatenate([dots, along(links, BLUE - len(dots), .4)]), np.concatenate([disc(*p, 15, 20) for p in path] + [along([path], AMBER - 80, .4)])


def route():
    at, roads, cut, _, _, safe = art.town()
    spot = lambda k: ((at[k][0] - 100) * 2.05, (at[k][1] - 100) * 1.95)
    on = {frozenset(e) for e in zip(safe, safe[1:])}
    dry = [[spot(a), spot(b)] for a, b in roads if (a, b) not in cut and frozenset((a, b)) not in on]
    a, b = spot(safe[0]), spot(safe[-1])
    return along(dry, BLUE, .5), np.concatenate([along([[spot(k) for k in safe]], AMBER - 44, .5), disc(*a, 13, 22), disc(*b, 13, 22)])


def leaf():
    t = np.linspace(0, 1, 40)
    half = lambda s: [(-175 + 350 * u, s * 118 * math.sin(math.pi * u ** .82) ** .85) for u in t]
    veins = [[(-175 + 350 * u, 0), (-175 + 350 * min(.97, u + .17), s * 100 * math.sin(math.pi * min(.97, u + .17) ** .82) ** .85)] for u in (.12, .26, .4, .54, .68) for s in (1, -1)]
    a = -.62
    turn = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
    blue = along([half(1), half(-1), half(1), half(-1), [(-215, 0), (175, 0)], *veins], BLUE, 1.1)
    amber = np.concatenate([disc(-52, 42, 25, 52), disc(48, -40, 29, 62), disc(82, 32, 16, 26)])
    return blue @ turn, amber @ turn


def claim():
    page = [(-120, -180), (70, -180), (125, -125), (125, 180), (-120, 180), (-120, -180)]
    lines = [[(-90, y), (x, y)] for y, x in ((-140, 10), (-112, 40), (-66, 95), (-40, 95), (-14, 60), (32, 95), (58, 80), (84, 95))]
    blue = along([page, page, [(70, -180), (70, -125), (125, -125)], *lines, *lines], BLUE, .8)
    return blue, np.concatenate([along([ring(80, 140, 42)] * 2, 74, .5), along([[(58, 140), (74, 157), (103, 122)]] * 3, 66, 1.3)])


def product():
    frame = rounded(-200, -145, 400, 290, 18)
    blocks = [rounded(-172, -72, 104, 182, 9), rounded(-44, 62, 98, 48, 8), rounded(74, 62, 98, 48, 8)]
    blue = np.concatenate([along([frame, frame, [(-200, -102), (200, -102)], *blocks], BLUE - 24, .6), *(disc(-176 + 24 * i, -124, 6, 8) for i in range(3))])
    code = [[(20, -58), (-20, -14), (20, 30)], [(108, -58), (148, -14), (108, 30)], [(82, -66), (46, 38)]]
    return blue, along([*code, *code], AMBER, 1.6)


def shield():
    def edge(k):
        side = [(k * 150 * math.cos(u) ** .62, k * (-105 + 285 * math.sin(u) ** 1.25)) for u in np.linspace(0, math.pi / 2, 30)]
        top = [(0, -178 * k), (k * 62, -140 * k), (k * 150, -122 * k)]
        right = top + side
        return right + [(-x, y) for x, y in right[::-1]]
    blue = np.concatenate([along([edge(1), edge(1), edge(.8)], BLUE - 130, .8), along([edge(.58), edge(.36)], 130, 1.5)])
    return blue, along([[(-62, -8), (-16, 42), (70, -58)]] * 3, AMBER, 4)


def main():
    shapes = [f() for f in (network, route, leaf, claim, product, shield)]
    order = [np.concatenate(shapes[0])]
    moved = direct = 0
    for blue, amber in shapes[1:]:
        goal = np.empty_like(order[0])
        for here, target in ((slice(0, BLUE), blue), (slice(BLUE, None), amber)):
            cost = ((order[-1][here][:, None] - target[None]) ** 2).sum(2)
            row, col = linear_sum_assignment(cost)
            goal[here] = target[col]
            moved += cost[row, col].sum()
            direct += np.trace(cost)
        order.append(goal)
    print(f'{BLUE + AMBER} points, six shapes. Transport cost is {100 * moved / direct:.0f}% of the unmatched one.')
    points = np.stack(order, 1).round().astype(int).tolist()
    Path(__file__).with_name('reel.json').write_text(json.dumps({'blue': BLUE, 'points': points}, separators=(',', ':')) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
