"""Draw a name as a kolam: one unbroken line around a grid of dots.

Each letter becomes five bits (A is 00001). Every bit sits on a link between two neighbouring dots, and on its three
quarter turns, so the figure looks the same from all four sides. A 0 lets the line cross there and a 1 makes it turn.
Most choices of turn leave several separate loops, so this searches for the ones where a single line passes everywhere.

    python tools/kolam.py            search, check and write tools/kolam.json
    python tools/kolam.py --decode   read the name back from the saved line

Only the standard library is used.
"""
import argparse
import json
import random
from pathlib import Path

OUT = Path(__file__).with_name('kolam.json')
NAME, SIZE = 'BHAVISH', 9  # with quarter-turn symmetry, tests on even grids never gave a single line
CROSS, WALL, JOIN = 0, 1, 2  # the line crosses; turns between the dots; turns along the link


def links(w, h):
    """Midpoints between neighbouring dots, on a grid where dots have odd coordinates."""
    return [(x, y) for y in range(1, 2 * h) for x in range(1, 2 * w) if (x + y) % 2]


def trace(w, h, rule):
    """Follow the line from the top edge until it closes. Returns [(x, y, dx, dy, turn axis)]."""
    x, y, dx, dy, path = 1, 0, 1, 1, []
    while True:
        edge_x, edge_y = x in (0, 2 * w), y in (0, 2 * h)
        kind = None if edge_x or edge_y else rule[x, y]
        axis = ''
        if edge_x or kind and (x % 2 == 0) == (kind == WALL):
            axis = 'x'
        elif edge_y or kind:
            axis = 'y'
        before = dx, dy
        if axis == 'x':
            dx = -dx if path or edge_x else dx
        elif axis == 'y':
            dy = -dy if path else dy
        path.append((x, y, *before, axis))
        x, y = x + dx, y + dy
        if (x, y) == (1, 0):
            path[0] = (1, 0, dx, dy, 'y')
            return path


def whole(w, h, path):
    """One line covers the figure when it passes every link twice and every edge point once."""
    return len(path) == 2 * len(links(w, h)) + 2 * (w + h)


def orbits(n):
    """Links grouped by quarter turn, from the centre outwards."""
    seen, groups = set(), []
    for x, y in sorted(links(n, n), key=lambda p: ((p[0] - n) ** 2 + (p[1] - n) ** 2, p)):
        if (x, y) not in seen:
            group = [(x, y)]
            for _ in range(3):
                x, y = 2 * n - y, x
                group.append((x, y))
            seen.update(group)
            groups.append(group)
    return groups


def bits(name):
    return [int(b) for letter in name for b in f'{ord(letter) - 64:05b}']


def search(name, n, seed):
    groups, code, rng = orbits(n), bits(name), random.Random(seed)
    assert len(code) <= len(groups), 'The grid is too small for this name'
    while True:
        rule = {}
        for i, group in enumerate(groups):
            kind = CROSS if (i < len(code) and not code[i]) or (i >= len(code) and rng.random() < .55) else rng.choice((WALL, WALL, JOIN))
            rule.update((p, kind) for p in group)
        path = trace(n, n, rule)
        if whole(n, n, path):
            return path


def border(w, h, seed):
    """A strip for the chapter headings, also one line, with a few random turns."""
    rng = random.Random(seed)
    while True:
        path = trace(w, h, {p: CROSS if rng.random() < .68 else rng.choice((WALL, JOIN)) for p in links(w, h)})
        if whole(w, h, path):
            return path


def decode(path, n, letters):
    """Read the name back from the line alone."""
    turns = {(x, y): bool(axis) for x, y, _, _, axis in path}
    code = ''.join(str(int(turns[group[0]])) for group in orbits(n))
    return ''.join(chr(64 + int(code[i:i + 5], 2)) for i in range(0, 5 * letters, 5))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--decode', action='store_true')
    parser.add_argument('--seed', type=int, default=1)
    args = parser.parse_args()
    if not args.decode:
        data = {'name': NAME, 'size': SIZE, 'path': search(NAME, SIZE, args.seed), 'borders': [{'wide': border(15, 2, k), 'phone': border(7, 2, k)} for k in range(1, 9)]}
        OUT.write_text(json.dumps(data, separators=(',', ':')) + '\n')
    data = json.loads(OUT.read_text())
    assert whole(SIZE, SIZE, data['path'])
    print(f'{len(data["path"])} steps in one closed line. It reads: {decode(data["path"], SIZE, len(data["name"]))}')


if __name__ == '__main__':
    main()
