#!/usr/bin/env python3
"""Draw the profile's panels, project cards and header network.

    python tools/profile_art.py      redraw every panel and project card
    activity(...)                    the live numbers panel (called by refresh_stats.py)

The network in the header is real: tools/train_network.py trains it, network.json holds
its weights, and every activation drawn comes from a forward pass.
Type is outlined from Geist and Geist Mono (SIL Open Font License 1.1).
"""
import heapq
import json
import math
import random
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets' / 'profile'
KIT = json.loads(Path(__file__).with_name('type.json').read_text(encoding='utf-8'))
NET = json.loads(Path(__file__).with_name('network.json').read_text(encoding='utf-8'))

THEMES = {
    'dark': dict(bg='#0B1018', panel='#111824', line='#243044', ink='#EEF3FB', soft='#9AA8BD', dim='#5F6E85', blue='#6EA0FF', deep='#23427F', warm='#FFB454',
                 shades=['#6EA0FF', '#4672C9', '#33538F', '#2A3F67', '#223049']),
    'light': dict(bg='#FAFBFE', panel='#FFFFFF', line='#D5DDEA', ink='#121A28', soft='#516078', dim='#8592A8', blue='#1F56E0', deep='#BFD0F7', warm='#C2610C',
                  shades=['#1F56E0', '#5D86EA', '#93AEF1', '#BFD0F7', '#DCE5FB']),
}
CSS = (
    '.f{stroke-dasharray:3 9;animation:f 1.6s linear infinite}@keyframes f{to{stroke-dashoffset:-24}}'
    '.p{animation:p 2.6s ease-in-out infinite}@keyframes p{50%{opacity:.35}}'
)


class Canvas:
    def __init__(self, width, height, title, css=''):
        self.width, self.height, self.title, self.css, self.body, self.used = width, height, title, css, [], {}

    def add(self, *markup):
        self.body.extend(markup)

    @staticmethod
    def measure(value, size, font='sans'):
        kit = KIT[font]
        return size / 1000 * sum((kit['space'] if ch == ' ' else kit['glyphs'][ch][0]) + kit['kern'].get(value[i:i + 2], 0) for i, ch in enumerate(value))

    def text(self, x, y, value, size, fill, font='sans', anchor='start'):
        x -= {'start': 0, 'middle': .5, 'end': 1}[anchor] * self.measure(value, size, font)
        kit, pen, out = KIT[font], 0, []
        for i, ch in enumerate(value):
            if ch == ' ':
                pen += kit['space']
                continue
            ref = f'{font[0]}{ord(ch):x}'
            self.used[ref] = kit['glyphs'][ch][1]
            out.append(f'<use href="#{ref}" x="{pen}"/>')
            pen += kit['glyphs'][ch][0] + kit['kern'].get(value[i:i + 2], 0)
        self.add(f'<g transform="translate({x:.1f} {y:.1f}) scale({size / 1000:g})" fill="{fill}">{"".join(out)}</g>')

    def wrap(self, x, y, value, size, fill, width, leading, font='sans'):
        line = ''
        for word in value.split():
            if line and self.measure(f'{line} {word}', size, font) > width:
                self.text(x, y, line, size, fill, font)
                line, y = '', y + leading
            line = f'{line} {word}'.strip()
        self.text(x, y, line, size, fill, font)
        return y + leading

    def panel(self, c, radius=16):
        self.add(f'<rect x=".75" y=".75" width="{self.width - 1.5}" height="{self.height - 1.5}" rx="{radius}" fill="{c["bg"]}" stroke="{c["line"]}" stroke-width="1.5"/>')

    def render(self):
        defs = ''.join(f'<path id="{k}" d="{d}"/>' for k, d in sorted(self.used.items()))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" viewBox="0 0 {self.width} {self.height}" role="img" '
                f'aria-labelledby="t"><title id="t">{escape(self.title)}</title><style>{CSS}{self.css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
                f'<defs>{defs}</defs>{"".join(self.body)}</svg>\n')


# ───────────────────────────── the network ─────────────────────────────

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def winner(b):
    return next((b[i] for i, j, k in LINES if b[i] and b[i] == b[j] == b[k]), 0)


def put(b, i, p):
    return b[:i] + (p,) + b[i + 1:]


def think(board):
    """One forward pass. Returns every layer's activations, the last as probabilities over free squares."""
    x = [float(v == 1) for v in board] + [float(v == 2) for v in board]
    acts = [x]
    for n, layer in enumerate(NET['layers']):
        x = [sum(a * row[j] for a, row in zip(x, layer['w']) if a) + bias for j, bias in enumerate(layer['b'])]
        if n < 2:
            x = [math.tanh(v) for v in x]
        acts.append(x)
    top = max(v for v, sq in zip(x, board) if not sq)
    e = [0 if sq else math.exp(v - top) for v, sq in zip(x, board)]
    acts[-1] = [v / sum(e) for v in e]
    return acts


def reply(board):
    return max(range(9), key=lambda j: think(board)[-1][j])


# Each layer is a tilted sheet of neurons: (columns, rows).
SHEETS = [(6, 3), (4, 8), (4, 8), (3, 3)]


def sheet_points(cx, cy, cols, rows, gap, slant=.5):
    return [(cx + (i - (cols - 1) / 2) * gap * .5, cy + (j - (rows - 1) / 2) * gap + (i - (cols - 1) / 2) * gap * slant) for j in range(rows) for i in range(cols)]


def layout(x, y, w, h):
    gaps = [h / 8.6, h / 10.2, h / 10.2, h / 7.4]
    pts = [sheet_points(x + w * f, y + h / 2, *SHEETS[n], gaps[n]) for n, f in enumerate((.1, .4, .67, .89))]
    # The input sheet shows the X plane and the O plane side by side.
    grid = sheet_points(x + w * .1, y + h / 2, 6, 3, gaps[0])
    pts[0] = [grid[r * 6 + col + 3 * plane] for plane in (0, 1) for r in range(3) for col in range(3)]
    return pts, gaps


def outline(c, points, gap, cols, rows, slant=.5):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    cx, cy, hw, hh = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (cols / 2 + .15) * gap * .5, (rows / 2 + .12) * gap
    skew = (cols / 2 + .15) * gap * slant
    return (f'<path d="M{cx - hw:.1f} {cy - hh - skew:.1f}L{cx + hw:.1f} {cy - hh + skew:.1f}V{cy + hh + skew:.1f}L{cx - hw:.1f} {cy + hh - skew:.1f}z" '
            f'fill="{c["panel"]}" fill-opacity=".72" stroke="{c["line"]}" stroke-width="1.3" stroke-linejoin="round"/>')


def network(c, boards, x, y, w, h, edges=150, sparks_per_layer=9):
    """Draw the network thinking about one board, or looping through several."""
    runs = [think(b) for b in boards]
    pts, gaps = layout(x, y, w, h)
    out, css = [], []
    # Edges, strongest signals first: activation x weight, averaged over the boards shown.
    for n, layer in enumerate(NET['layers']):
        flow = [(sum(abs(r[n][i]) for r in runs) / len(runs) * abs(v), i, j) for i, row in enumerate(layer['w']) for j, v in enumerate(row)]
        flow.sort(reverse=True)
        peak = flow[0][0] or 1
        # Bundling edges into five strengths keeps each picture small.
        bundles, sparks = [''] * 5, []
        for rank, (f, i, j) in enumerate(flow[:edges]):
            if f <= 0:
                break
            (x0, y0), (x1, y1) = pts[n][i], pts[n + 1][j]
            mx = (x0 + x1) / 2
            d = f'M{x0:.0f} {y0:.0f}C{mx:.0f} {y0:.0f} {mx:.0f} {y1:.0f} {x1:.0f} {y1:.0f}'
            bundles[min(4, int(5 * f / peak))] += d
            if rank < sparks_per_layer:
                sparks.append(f'<path class="s" style="animation-delay:{n * .55 + rank * .07:.2f}s" d="{d}" pathLength="100"/>')
        out.append(f'<g fill="none" stroke="{c["blue"]}">' + ''.join(f'<path d="{d}" stroke-width="{.7 + b * .22:.1f}" opacity="{.2 + .1 * b:.2f}"/>' for b, d in enumerate(bundles) if d)
                   + f'<g stroke-width="2.4" stroke-linecap="round">{"".join(sparks)}</g></g>')
    for n, points in enumerate(pts):
        out.append(outline(c, points, gaps[n], *SHEETS[n]))
        radius = gaps[n] * (.21 if n < 3 else .24)
        tone = c['warm'] if n == 3 else c['blue']
        out.append(f'<g fill="{c["bg"]}" stroke="{c["line"]}" stroke-width="1.2">' + ''.join(f'<circle cx="{px:.0f}" cy="{py:.0f}" r="{radius:.1f}"/>' for px, py in points) + f'</g><g fill="{tone}">')
        for i, (px, py) in enumerate(points):
            levels = [abs(r[n][i]) for r in runs]
            if max(levels) < .03:
                continue
            k = ''
            if len(runs) > 1:
                k, step = f'n{n}_{i}', 100 / len(runs)
                css.append(f'.{k}{{animation:{k} {len(runs) * 2.4:.1f}s {n * .45:.2f}s infinite both}}@keyframes {k}{{'
                           + ''.join(f'{t * step:.1f}%,{(t + .82) * step:.1f}%{{opacity:{v:.2f}}}' for t, v in enumerate(levels)) + f'100%{{opacity:{levels[0]:.2f}}}}}')
            out.append(f'<circle{f" class={chr(34)}{k}{chr(34)}" if k else ""} cx="{px:.0f}" cy="{py:.0f}" r="{radius:.1f}" opacity="{levels[0]:.2f}"/>')
        out.append('</g>')
    css.append('.s{stroke-dasharray:7 193;stroke-dashoffset:7;animation:s 2.4s cubic-bezier(.4,0,.5,1) infinite backwards}@keyframes s{to{stroke-dashoffset:-100}}')
    return ''.join(out), ''.join(css), pts


def sample_game():
    """The boards the network faces in one real game, X playing 0, 8, 1 or the next free square."""
    board, seen = (0,) * 9, []
    for want in (0, 8, 1, 6, 5):
        free = [i for i in range(9) if not board[i]]
        if not free or winner(board):
            break
        board = put(board, want if want in free else free[0], 1)
        if winner(board) or 0 not in board:
            break
        seen.append(board)
        board = put(board, reply(board), 2)
    return seen


# ───────────────────────────── panels ─────────────────────────────

def hero(c, mobile=False):
    title = (f'Bhavish S, AI and software engineer. Behind the name, a neural network with {NET["parameters"]:,} parameters fires layer by layer.')
    boards = sample_game()
    if mobile:
        art, css, pts = network(c, boards, 24, 262, 432, 290, 70)
        v = Canvas(480, 640, title, css)
        v.panel(c)
        v.text(28, 92, 'Bhavish S', 66, c['ink'], 'bold')
        v.text(30, 136, 'AI and software engineer', 27, c['blue'], 'bold')
        v.wrap(30, 176, 'I build intelligent software, and I secure what I build.', 21, c['soft'], 420, 29)
        v.add(art)
        for n, label in enumerate(('input', '32', '32', 'output')):
            v.text(24 + 432 * (.1, .4, .67, .89)[n], 588, label, 16, c['soft'], 'mono', 'middle')
        v.text(240, 616, 'A real network, drawn from its weights', 16, c['soft'], 'sans', 'middle')
        return v.render()
    art, css, pts = network(c, boards, 500, 44, 476, 420, 150)
    v = Canvas(1000, 540, title, css)
    v.panel(c)
    v.add(f'<radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".2"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient><ellipse cx="730" cy="254" rx="262" ry="250" fill="url(#gl)"/>',
          ''.join(f'<path d="M{x} 2V538" stroke="{c["line"]}" stroke-width="1" opacity=".35"/>' for x in range(50, 1000, 50)), ''.join(f'<path d="M2 {y}H998" stroke="{c["line"]}" stroke-width="1" opacity=".35"/>' for y in range(40, 540, 50)))
    v.add(art)
    v.text(46, 210, 'Bhavish S', 80, c['ink'], 'bold')
    v.text(50, 266, 'AI and software engineer', 30, c['blue'], 'bold')
    v.wrap(50, 312, 'I build intelligent software, and I secure what I build.', 21, c['soft'], 330, 30)
    for n, (label, sub) in enumerate((('input', '18 values'), ('layer 1', '32 neurons'), ('layer 2', '32 neurons'), ('output', '9 values'))):
        x = 500 + 476 * (.1, .4, .67, .89)[n]
        v.text(x, 490, label, 14, c['ink'], 'mono', 'middle')
        v.text(x, 509, sub, 12.5, c['soft'], 'mono', 'middle')
    v.text(50, 490, f'{NET["parameters"]:,} parameters', 14, c['ink'], 'mono')
    v.text(50, 509, 'drawn from real weights and activations', 12.5, c['soft'], 'mono')
    return v.render()


def activity(numbers, languages, weeks, mobile=False, theme='dark'):
    """numbers: [(value, label)] x4; languages: [(name, share)] summing to 1; weeks: [(first day, contributions)]."""
    c = THEMES[theme]
    title = (', '.join(f'{v} {k}' for v, k in numbers) + f'. Weekly contributions peak at {max(n for _, n in weeks)}. Code by language: '
             + ', '.join(f'{n} {100 * s:.1f}%' for n, s in languages) + '.')
    width, cols, m = (480, 2, 28) if mobile else (1000, 4, 46)
    v = Canvas(width, 640 if mobile else 506, title)
    v.panel(c)
    for i, (value, label) in enumerate(numbers):
        x, y = m + (i % cols) * (width - 2 * m) / cols, (74 if mobile else 82) + (i // cols) * 100
        v.text(x, y, value, 48, c['ink'], 'bold')
        v.text(x + 2, y + 27, label, 16, c['soft'])
    # Weekly contributions, as an area with its peak marked.
    top, tall = (296, 150) if mobile else (194, 150)
    base, peak = top + tall, max(1, max(n for _, n in weeks))
    v.text(m, top - 34, 'Contributions per week', 16, c['ink'], 'bold')
    X = lambda i: m + i * (width - 2 * m) / max(1, len(weeks) - 1)
    Y = lambda n: base - tall * n / peak
    tick = next(t for t in (5, 10, 20, 50, 100, 200, 500, 1000, 10 ** 6) if peak / t <= 3.5)
    for n in range(0, peak + 1, tick):
        v.add(f'<path d="M{m} {Y(n):.1f}H{width - m}" stroke="{c["line"]}" stroke-width="1"/>')
        if n:
            v.text(m, Y(n) - 5, str(n), 12.5, c['soft'], 'mono')
    points = [(X(i), Y(n)) for i, (_, n) in enumerate(weeks)]
    d = f'M{points[0][0]:.1f} {points[0][1]:.1f}' + ''.join(f'C{(a[0] + b[0]) / 2:.1f} {a[1]:.1f} {(a[0] + b[0]) / 2:.1f} {b[1]:.1f} {b[0]:.1f} {b[1]:.1f}' for a, b in zip(points, points[1:]))
    v.add(f'<linearGradient id="ar" x2="0" y2="1"><stop stop-color="{c["blue"]}" stop-opacity=".45"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity=".02"/></linearGradient>'
          f'<path d="{d}L{width - m} {base}H{m}z" fill="url(#ar)"/><path d="{d}" fill="none" stroke="{c["blue"]}" stroke-width="2.6" stroke-linejoin="round"/>')
    k = max(range(len(weeks)), key=lambda i: weeks[i][1])
    px, py = points[k]
    note = f'{weeks[k][1]} in the week of {weeks[k][0].day} {weeks[k][0]:%b}'
    end = px > width * .5
    v.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="{c["bg"]}" stroke="{c["warm"]}" stroke-width="3"/>')
    v.text(px + (-14 if end else 14), py + 5, note, 14.5, c['warm'], 'sans', 'end' if end else 'start')
    last, shown = None, -99
    for i, (day, _) in enumerate(weeks):
        if day.month != last and X(i) - shown > (62 if mobile else 50) and X(i) < width - m - 20:
            v.text(X(i), base + 22, f'{day:%b}', 13, c['soft'], 'mono')
            shown = X(i)
        last = day.month
    y = base + (68 if mobile else 62)
    v.text(m, y, 'Code by language', 16, c['ink'], 'bold')
    y += 16
    x, span = m, width - 2 * m - 4 * (len(languages) - 1)
    for i, (_, share) in enumerate(languages):
        v.add(f'<rect x="{x:.1f}" y="{y}" width="{span * share:.1f}" height="14" rx="3" fill="{c["shades"][i]}"/>')
        x += span * share + 4
    x, row = m, 0
    for i, (name, share) in enumerate(languages):
        label = f'{name} {100 * share:.1f}%'
        w = v.measure(label, 15.5) + 20
        if x + w > width - m:
            x, row = m, row + 1
        ly = y + 44 + row * 28
        v.add(f'<rect x="{x:.1f}" y="{ly - 11}" width="11" height="11" rx="2.5" fill="{c["shades"][i]}"/>')
        v.text(x + 20, ly, label, 15.5, c['soft'])
        x += w + 28
    return v.render()


STEPS = [
    ('2022', 'First commit', 'Linux, Python automation and networking'),
    ('2023', 'Computer Science', 'B.E. at Maharaja Institute of Technology, Mysore'),
    ('2024', 'Security practice', 'SOC work, penetration testing, reverse engineering'),
    ('2025', 'Vovalyx', 'CFO, CRO and Security Lead. ERP and SaaS in production'),
    ('2026', 'ISRO BAH finalist', 'Google certified. Commended by the Principal of MIT Mysore'),
]


def journey(c, mobile=False):
    title = 'Timeline. ' + ' '.join(f'{y}: {a}. {b}.' for y, a, b in STEPS)
    if mobile:
        v = Canvas(480, 560, title)
        v.panel(c)
        v.add(f'<path d="M40 48V500" stroke="{c["line"]}" stroke-width="2"/><path class="f" d="M40 48V500" stroke="{c["blue"]}" stroke-width="2"/>')
        for i, (year, head, text) in enumerate(STEPS):
            y = 52 + i * 104
            v.add(f'<circle cx="40" cy="{y}" r="8" fill="{c["bg"]}" stroke="{c["warm"] if i == 4 else c["blue"]}" stroke-width="3"/>')
            v.text(66, y + 6, year, 17, c['warm'] if i == 4 else c['blue'], 'mono')
            v.text(122, y + 7, head, 21, c['ink'], 'bold')
            v.wrap(66, y + 34, text, 16.5, c['soft'], 380, 22)
        return v.render()
    v = Canvas(1000, 236, title)
    v.panel(c)
    v.add(f'<path d="M54 62H946" stroke="{c["line"]}" stroke-width="2"/><path class="f" d="M54 62H946" stroke="{c["blue"]}" stroke-width="2"/>')
    for i, (year, head, text) in enumerate(STEPS):
        x, tone = 54 + i * 184, c['warm'] if i == 4 else c['blue']
        v.add(f'<circle cx="{x}" cy="62" r="8" fill="{c["bg"]}" stroke="{tone}" stroke-width="3"/>')
        v.text(x - 8, 106, year, 15, tone, 'mono')
        v.text(x - 8, 134, head, min(18.5, 18.5 * 166 / v.measure(head, 18.5, 'bold')), c['ink'], 'bold')
        v.wrap(x - 8, 160, text, 14.5, c['soft'], 164, 20)
    return v.render()


STACK = [
    ('Intelligence', ['Python', 'TensorFlow', 'AI APIs', 'NetworkX', 'GeoPandas']),
    ('Applications', ['TypeScript', 'React', 'Next.js', 'Express', 'Tailwind CSS', 'Vite']),
    ('Data and platform', ['PostgreSQL', 'Supabase', 'Docker', 'Linux', 'GitHub Actions', 'Vercel']),
    ('Security', ['Burp Suite', 'Metasploit', 'Wireshark', 'Nmap', 'Splunk', 'Kali Linux']),
]


def stack(c, mobile=False):
    title = 'Technical stack. ' + ' '.join(f'{k}: {", ".join(v)}.' for k, v in STACK)
    width, m = (480, 24) if mobile else (1000, 40)
    size, pad, tall = (17, 13, 38) if mobile else (15.5, 14, 36)
    v = Canvas(width, 10, title)
    rows, y = [], 30
    for name, items in STACK:
        left = m if mobile else 250
        x, top = left, y + (34 if mobile else 0)
        chips = []
        for item in items:
            w = v.measure(item, size) + 2 * pad
            if x + w > width - m:
                x, top = left, top + tall + 9
            chips.append((x, top, w, item))
            x += w + 9
        rows.append((name, y, chips))
        y = top + tall + (30 if mobile else 34)
    v.height = y - (6 if mobile else 6)
    v.panel(c)
    for i, (name, top, chips) in enumerate(rows):
        if i:
            v.add(f'<path d="M{m} {top - 17}H{width - m}" stroke="{c["line"]}"/>')
        v.text(m, top + (18 if mobile else 25), name, 19, c['ink'], 'bold')
        for x, cy, w, item in chips:
            v.add(f'<rect x="{x:.1f}" y="{cy}" width="{w:.1f}" height="{tall}" rx="8" fill="{c["panel"]}" stroke="{c["line"]}" stroke-width="1.2"/>')
            v.text(x + pad, cy + tall / 2 + size * .35, item, size, c['ink'] if i else c['blue'])
    return v.render()


# ───────────────────────────── project cards ─────────────────────────────

# slug: name, status, description, built with, columns of the system diagram, highlighted node
PROJECTS = {
    'route': ('Route Resilience', 'ISRO BAH 2026 finalist', 'Models which roads a flood will cut, then finds the evacuation routes that survive.', 'Python, GeoPandas, NetworkX',
              [['satellite', 'road data'], ['graph', 'flood risk'], ['safe route']], 'safe route'),
    'leafcure': ('LeafCure', 'Computer vision', 'Diagnoses crop disease from a photo of the leaf and recommends a treatment.', 'Python, TensorFlow, JavaScript',
                 [['leaf photo'], ['vision model'], ['disease', 'treatment']], 'vision model'),
    'claim': ('Claim_Ai', 'Applied AI', 'Reads insurance documents, triages the claim and flags what breaks policy.', 'TypeScript, Next.js, AI APIs',
              [['claim', 'documents'], ['OCR', 'triage'], ['decision', 'anomaly']], 'triage'),
    'uniconv': ('UniConv', 'Live', 'Converts files inside the browser with AES-256 encryption. Nothing is kept on a server.', 'Next.js, TypeScript, WebAssembly',
                [['any file'], ['WebAssembly'], ['PDF', 'image', 'more']], 'WebAssembly'),
    'acadops': ('AcadOps ERP', 'Live', 'Runs academic operations with fine-grained roles, faculty workloads and policy tracking.', 'React, Vite, Supabase',
                [['admin', 'faculty', 'student'], ['access roles'], ['workload', 'policy']], 'access roles'),
    'placepro': ('MITM PlacePro', 'In use on campus', 'Runs placement drives: who is eligible, who applied, who got hired.', 'TypeScript, React, PostgreSQL',
                 [['students', 'companies'], ['eligibility'], ['drives', 'offers']], 'eligibility'),
    'nodue': ('NoDue Portal', 'In use on campus', 'Replaced paper signatures for student clearance across every department.', 'React, Node.js, Firebase',
              [['student'], ['library', 'labs', 'accounts'], ['cleared']], 'cleared'),
    'jnanashodha': ('Jnanashodha', 'Live', 'Takes doctoral candidates from admission through to thesis evaluation.', 'Maharaja Research Foundation',
                    [['admission'], ['tracking', 'review'], ['thesis']], 'thesis'),
    'petcommunity': ('PetCommunity', 'Vovalyx product', 'Matches pets, connects verified vets and catalogues breeds.', 'Consumer platform',
                     [['owners', 'vets'], ['matching'], ['care', 'breeds']], 'matching'),
    'liltwise': ('Liltwise', 'Applied AI', 'Generates text and audio together for faster content work.', 'TypeScript, React, AI APIs',
                 [['prompt'], ['model'], ['text', 'audio']], 'model'),
    'inklly': ('Inklly', 'Publishing', 'A fast home for technical writing and Markdown documentation.', 'Next.js, TypeScript, Tailwind CSS',
               [['Markdown'], ['renderer'], ['blog', 'docs']], 'renderer'),
    'budget': ('Budget Allocator', 'Finance', 'Simulates zero-based budgets so every amount has a purpose before it is spent.', 'TypeScript, React',
               [['income'], ['allocator'], ['needs', 'savings', 'goals']], 'allocator'),
    'paws': ('Paws & Polish', 'Booking SaaS', 'Bookings, schedules and reminders for professional pet groomers.', 'TypeScript, Tailwind CSS',
             [['booking'], ['schedule'], ['staff', 'reminder']], 'schedule'),
    'siem': ('SIEM Dashboard', 'Private repository', 'Correlates logs, tunes alert thresholds and supports incident triage.', 'Splunk, ELK, Python, Bash',
             [['syslog', 'auth logs'], ['correlate'], ['alert']], 'correlate'),
    'pentest': ('Pentest Toolkit', 'Private repository', 'Automates reconnaissance and port enumeration for authorised tests.', 'Python, Nmap, Burp Suite',
                [['scope'], ['recon', 'ports'], ['report']], 'report'),
}


def card(c, slug):
    name, status, about, built, columns, focus = PROJECTS[slug]
    v = Canvas(480, 372, f'{name}. {status}. {about} Built with {built}.')
    v.panel(c)
    v.add(f'<path d="M1.5 176V17A15.5 15.5 0 0 1 17 1.5H463A15.5 15.5 0 0 1 478.5 17V176z" fill="{c["panel"]}"/><path d="M1 176H479" stroke="{c["line"]}" stroke-width="1.5"/>')
    v.add(''.join(f'<circle cx="{x}" cy="{y}" r="1" fill="{c["line"]}"/>' for x in range(20, 470, 20) for y in range(16, 170, 20)))
    place, w, h = {}, 126, 34
    for i, column in enumerate(columns):
        for j, label in enumerate(column):
            place[label] = (24 + i * 153, 89 + (j - (len(column) - 1) / 2) * 50)
    for left, right in zip(columns, columns[1:]):
        for a in left:
            for b in right:
                (x0, y0), (x1, y1) = place[a], place[b]
                d = f'M{x0 + w} {y0}C{x0 + w + 14} {y0} {x1 - 14} {y1} {x1} {y1}'
                v.add(f'<path d="{d}" fill="none" stroke="{c["line"]}" stroke-width="1.8"/><path class="f" d="{d}" fill="none" stroke="{c["blue"]}" stroke-width="1.8"/>')
    for label, (x, y) in place.items():
        hot = label == focus
        v.add(f'<rect x="{x}" y="{y - h / 2}" width="{w}" height="{h}" rx="8" fill="{c["blue"] if hot else c["bg"]}" stroke="{c["blue"] if hot else c["line"]}" stroke-width="1.4"/>')
        v.text(x + w / 2, y + 5, label, 14.5, c['bg'] if hot else c['ink'], 'mono', 'middle')
    v.text(26, 218, name, 27, c['ink'], 'bold')
    v.add(f'<path d="M441 210l12-12m-10 0h10v10" fill="none" stroke="{c["soft"]}" stroke-width="2"/>' if 'Private' not in status else '')
    v.text(27, 243, status, 15.5, c['warm'])
    v.wrap(27, 276, about, 17, c['soft'], 428, 24)
    v.text(27, 344, built, 14, c['dim'] if c['bg'] == '#0B1018' else c['soft'], 'mono')
    return v.render()


# ───────────────────────────── case studies ─────────────────────────────
# Each scene is drawn in a 560 x 380 box. Looping scenes fade between phases; without
# animation the last phase stays on show.

def phases(count, seconds, prefix):
    step = 100 / count
    css = ''
    for i in range(count):
        a, b = i * step, (i + 1) * step
        stops = f'0%,{max(0, a - 2):.1f}%{{opacity:0}}{a:.1f}%,{b - 2:.1f}%{{opacity:1}}{b:.1f}%,100%{{opacity:0}}' if i else f'0%,{b - 2:.1f}%{{opacity:1}}{b:.1f}%,98%{{opacity:0}}100%{{opacity:1}}'
        css += f'.{prefix}{i}{{opacity:{int(i == count - 1)};animation:{prefix}{i} {count * seconds}s linear infinite}}@keyframes {prefix}{i}{{{stops}}}'
    return css


def shortest(nodes, roads, start, goal):
    best, queue = {start: (0, None)}, [(0, start)]
    while queue:
        d, a = heapq.heappop(queue)
        if a == goal:
            break
        for b in roads.get(a, ()):
            step = d + math.dist(nodes[a], nodes[b])
            if b not in best or step < best[b][0]:
                best[b] = (step, a)
                heapq.heappush(queue, (step, b))
    route, a = [], goal
    while a is not None:
        route.append(a)
        a = best[a][1]
    return best[goal][0], route[::-1]


def shore(angle, q):
    """Distance from a pool's centre to its uneven edge."""
    return q * (1 + .11 * math.sin(3 * angle + q) + .06 * math.sin(5 * angle + 2 * q) + .03 * math.sin(9 * angle))


def pool_path(x, y, q):
    pts = [(x + shore(a * math.pi / 24, q) * math.cos(a * math.pi / 24), y + shore(a * math.pi / 24, q) * math.sin(a * math.pi / 24)) for a in range(48)]
    return 'M' + 'L'.join(f'{a:.0f} {b:.0f}' for a, b in pts) + 'z'


def flood_scene(v, c, ox, oy, k):
    """A small road network. The flood grows in four steps and Dijkstra reroutes after each one."""
    r = random.Random(12)
    cols, rows = 11, 7
    P = {(i, j): (28 + i * 50 + r.uniform(-11, 11), 34 + j * 50 + r.uniform(-10, 10)) for i in range(cols) for j in range(rows)}
    links = [((i, j), (i + di, j + dj)) for i in range(cols) for j in range(rows) for di, dj in ((1, 0), (0, 1), (1, 1)) if (i + di, j + dj) in P and (di + dj < 2 or r.random() < .22)]
    links = [e for e in links if r.random() > .07]
    start, goal, out = (0, 5), (10, 1), []
    pools = [[], [(250, 210, 62)], [(250, 210, 88), (330, 130, 52)], [(245, 205, 104), (335, 130, 84), (415, 235, 46)]]
    first = None
    for n, pool in enumerate(pools):
        under = lambda px, py: any(math.dist((px, py), (x, y)) < shore(math.atan2(py - y, px - x), q) for x, y, q in pool)
        wet = lambda a, b: any(under(P[a][0] + (P[b][0] - P[a][0]) * t, P[a][1] + (P[b][1] - P[a][1]) * t) for t in (0, .2, .4, .6, .8, 1))
        open_, cut = [e for e in links if not wet(*e)], [e for e in links if wet(*e)]
        roads = {}
        for a, b in open_:
            roads.setdefault(a, []).append(b)
            roads.setdefault(b, []).append(a)
        length, route = shortest(P, roads, start, goal)
        first = first or length
        line = lambda es: ''.join(f'M{P[a][0]:.0f} {P[a][1]:.0f}L{P[b][0]:.0f} {P[b][1]:.0f}' for a, b in es)
        d = 'M' + 'L'.join(f'{P[a][0]:.0f} {P[a][1]:.0f}' for a in route)
        out.append(f'<g class="fl{n}">' + ''.join(f'<g fill="{c["blue"]}" opacity="{o}">' + ''.join(f'<path d="{pool_path(x, y, q * f)}"/>' for x, y, q in pool) + '</g>' for f, o in ((1, .2), (.8, .13), (.55, .13))) + f'<path d="{line(open_)}" stroke="{c["dim"]}" stroke-width="1.6" opacity=".75"/><path d="{line(cut)}" stroke="{c["blue"]}" stroke-width="1.4" stroke-dasharray="2 6" opacity=".8"/>'
                   f'<path d="{d}" stroke="{c["warm"]}" stroke-width="9" opacity=".22" fill="none" stroke-linejoin="round"/><path d="{d}" stroke="{c["warm"]}" stroke-width="3.6" fill="none" stroke-linejoin="round"/>'
                   f'<path class="f" d="{d}" stroke="{c["bg"]}" stroke-width="1.6" fill="none"/></g>')
        out.append((n, len(cut), length / first))
    v.add(f'<g transform="translate({ox} {oy}) scale({k})">', *[o for o in out if isinstance(o, str)])
    for a, name in ((start, 'start'), (goal, 'shelter')):
        x, y = P[a]
        v.add(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="9" fill="{c["bg"]}" stroke="{c["warm"]}" stroke-width="4"/>')
    for n, cut, ratio in (o for o in out if not isinstance(o, str)):
        v.add(f'<g class="fl{n}">')
        v.text(20, 372, 'All roads open' if not cut else f'{cut} roads cut', 17, c['ink'], 'mono')
        v.text(540, 372, 'shortest route' if ratio < 1.001 else f'rerouted, {100 * (ratio - 1):.0f}% longer', 17, c['warm'], 'mono', 'end')
        v.add('</g>')
    v.add('</g>')
    return phases(4, 3.2, 'fl')


def leaf_scene(v, c, ox, oy, k):
    """A leaf, scanned cell by cell; warmer cells are where the lesions are."""
    r = random.Random(3)
    outline_ = 'M58 206C84 96 214 26 336 52C424 70 480 128 520 176C470 236 420 322 306 338C180 352 84 306 58 206z'
    veins = 'M20 214Q60 208 100 204Q300 186 520 176'
    small = ''
    for i in range(1, 9):
        x, y = 62 + i * 46, 208 - i * 3.6
        for side in (-1, 1):
            reach = side * 168
            tip = (x + 104, y + reach)
            veins += f'M{x} {y:.0f}Q{x + 26} {y + reach * .42:.0f} {tip[0]} {tip[1]:.0f}'
            for t in (.16, .3, .44, .58):
                u = 1 - t
                vx, vy = u * u * x + 2 * u * t * (x + 26) + t * t * tip[0], u * u * y + 2 * u * t * (y + reach * .42) + t * t * tip[1]
                small += f'M{vx:.0f} {vy:.0f}q{16} {side * 1} {27} {side * 9}M{vx:.0f} {vy:.0f}q-9 {side * 9} -10 {side * 22}'
    spots = [(212, 138, 24), (330, 232, 30), (392, 150, 17)]
    v.add(f'<g transform="translate({ox} {oy}) scale({k})"><clipPath id="lf"><path d="{outline_}"/></clipPath><path d="{outline_}" fill="{c["deep"]}" fill-opacity=".55" stroke="{c["blue"]}" stroke-width="2.4"/><path d="M20 214Q40 210 62 207" stroke="{c["blue"]}" stroke-width="5" stroke-linecap="round" fill="none"/><g clip-path="url(#lf)" fill="none" stroke="{c["blue"]}"><path d="{small}" stroke-width="1" opacity=".35"/><path d="{veins}" stroke-width="1.8" opacity=".7"/></g>')
    for x, y, q in spots:
        pts = [(x + q * r.uniform(.75, 1.15) * math.cos(a * .628), y + q * r.uniform(.75, 1.1) * math.sin(a * .628)) for a in range(10)]
        v.add(f'<path d="M{"L".join(f"{a:.0f} {b:.0f}" for a, b in pts)}z" fill="{c["warm"]}" stroke="{c["warm"]}" stroke-width="12" stroke-linejoin="round" opacity=".42"/><path d="M{"L".join(f"{x + (a - x) * .55:.0f} {y + (b - y) * .55:.0f}" for a, b in pts)}z" fill="{c["bg"]}" stroke="{c["bg"]}" stroke-width="6" stroke-linejoin="round" opacity=".5"/>')
    size, cells = 22, ''
    for gx in range(20):
        for gy in range(14):
            x, y = 58 + gx * size, 42 + gy * size
            heat = max(math.exp(-((x + 11 - sx) ** 2 + (y + 11 - sy) ** 2) / (1.3 * q * q)) for sx, sy, q in spots)
            if heat > .1:
                cells += f'<rect class="ce" style="animation-delay:{gx * .11:.2f}s" x="{x + 1}" y="{y + 1}" width="{size - 2}" height="{size - 2}" rx="3" fill="{c["warm"]}" opacity="{.12 + .7 * heat:.2f}"/>'
    v.add(f'<g clip-path="url(#lf)">{cells}</g><g class="sc"><path d="M58 26V356" stroke="{c["ink"]}" stroke-width="2"/><path d="M58 26V356" stroke="{c["blue"]}" stroke-width="16" opacity=".18"/></g>')
    for i, (x, y, q) in enumerate(spots):
        b = q * 1.55
        v.add(f'<path d="M{x - b:.0f} {y - b + 11:.0f}v-11h11M{x + b - 11:.0f} {y - b:.0f}h11v11M{x + b:.0f} {y + b - 11:.0f}v11h-11M{x - b + 11:.0f} {y + b:.0f}h-11v-11" fill="none" stroke="{c["ink"]}" stroke-width="2.4"/>')
    v.text(20, 372, 'scan', 17, c['soft'], 'mono')
    v.text(280, 372, 'locate', 17, c['soft'], 'mono', 'middle')
    v.text(540, 372, 'diagnose', 17, c['warm'], 'mono', 'end')
    v.add('</g>')
    return ('.sc{animation:sc 5s cubic-bezier(.4,0,.6,1) infinite alternate}@keyframes sc{to{transform:translateX(446px)}}'
            '.ce{animation:ce 5s ease-in-out infinite alternate}@keyframes ce{0%{opacity:.1}}')


def claim_scene(v, c, ox, oy, k):
    """Fields read from a document, checked against policy one by one."""
    v.add(f'<g transform="translate({ox} {oy}) scale({k})">')
    for i in (2, 1, 0):
        v.add(f'<rect x="{26 + i * 12}" y="{36 - i * 11}" width="214" height="306" rx="9" fill="{c["panel"]}" stroke="{c["line"]}" stroke-width="1.6"/>')
    v.add(f'<rect x="46" y="58" width="92" height="11" rx="3" fill="{c["soft"]}"/><circle cx="212" cy="66" r="13" fill="none" stroke="{c["line"]}" stroke-width="3"/>')
    fields = [('policy number', 92, 116, True), ('incident date', 146, 84, True), ('hospital bill', 200, 132, True), ('amount claimed', 276, 104, False)]
    for y in (112, 124, 166, 178, 222, 234, 246, 298, 310):
        v.add(f'<path d="M46 {y}H{180 + (y * 37) % 42}" stroke="{c["line"]}" stroke-width="5" stroke-linecap="round"/>')
    for i, (name, y, w, good) in enumerate(fields):
        tone, ty = c['blue'] if good else c['warm'], 40 + i * 78
        d = f'M{46 + w} {y + 6}C{270} {y + 6} {262} {ty + 29} 306 {ty + 29}'
        v.add(f'<rect x="42" y="{y - 5}" width="{w + 4}" height="20" rx="4" fill="{tone}" fill-opacity=".22" stroke="{tone}" stroke-width="1.6"/><path d="M50 {y + 5}h{w - 14}" stroke="{tone}" stroke-width="5" stroke-linecap="round"/>'
              f'<path d="{d}" fill="none" stroke="{c["line"]}" stroke-width="2"/><path class="f" d="{d}" fill="none" stroke="{tone}" stroke-width="2"/>'
              f'<rect x="306" y="{ty}" width="234" height="58" rx="10" fill="{c["bg"]}" stroke="{tone}" stroke-width="{1.4 if good else 2.4}"/>')
        v.text(322, ty + 25, name, 17, c['ink'], 'mono')
        v.text(322, ty + 46, 'checks out' if good else 'needs a human', 15, c['soft'] if good else c['warm'])
        mark = f'M506 {ty + 30}l7 7 12-15' if good else f'M516 {ty + 18}v14M516 {ty + 40}v1'
        v.add(f'<path class="{"" if good else "p"}" d="{mark}" fill="none" stroke="{tone}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>')
    v.text(20, 372, 'read', 17, c['soft'], 'mono')
    v.text(280, 372, 'extract', 17, c['soft'], 'mono', 'middle')
    v.text(540, 372, 'triage', 17, c['warm'], 'mono', 'end')
    v.add('</g>')
    return ''


CASES = {
    'route': (flood_scene, 'When a flood cuts the road, find the next one.',
              'Turns satellite road data into a graph, predicts which links a flood will take out, and keeps recalculating a safe way through.',
              'A road network where a flood spreads in four steps and the evacuation route is recalculated each time'),
    'leafcure': (leaf_scene, 'Photograph a leaf. Get a diagnosis.',
                 'A farmer photographs a leaf. A vision model finds the diseased tissue, names the problem and suggests a treatment.',
                 'A leaf being scanned, with the diseased areas highlighted'),
    'claim': (claim_scene, 'Reads the paperwork so people can judge.',
              'Pulls the facts out of insurance documents, checks each one against the policy, and sends only the doubtful ones to a person.',
              'A claim document with four fields extracted; three check out and one is flagged for a person'),
}


def case(c, slug, mobile=False):
    name, status, _, built, *_ = PROJECTS[slug]
    scene, head, about, alt = CASES[slug]
    title = f'{name}. {status}. {head} {about} Built with {built}. Illustration: {alt}.'
    v = Canvas(480, 640, title) if mobile else Canvas(1000, 430, title)
    v.panel(c)
    x, y, w = (28, 0, 424) if mobile else (404, 0, 0)
    if mobile:
        v.add(f'<path d="M1.5 330V17A15.5 15.5 0 0 1 17 1.5H463A15.5 15.5 0 0 1 478.5 17V330z" fill="{c["panel"]}"/><path d="M1 330H479" stroke="{c["line"]}" stroke-width="1.5"/>')
        v.css = scene(v, c, 16, 14, .8)
        tx, ty, tw = 28, 378, 424
    else:
        v.add(f'<path d="M398 1.5H983A15.5 15.5 0 0 1 998.5 17V413A15.5 15.5 0 0 1 983 428.5H398z" fill="{c["panel"]}"/><path d="M398 1V429" stroke="{c["line"]}" stroke-width="1.5"/>')
        v.css = scene(v, c, 420, 24, 1)
        tx, ty, tw = 40, 74, 326
    v.text(tx, ty, name, 34 if not mobile else 32, c['ink'], 'bold')
    v.text(tx + 1, ty + 28, status, 17, c['warm'])
    end = v.wrap(tx, ty + (76 if not mobile else 66), head, 22, c['ink'], tw, 29, 'bold')
    v.wrap(tx, end + 8, about, 17.5, c['soft'], tw, 26)
    v.text(tx, 612 if mobile else 392, built, 14.5, c['soft'], 'mono')
    ax, ay = (440, 372) if mobile else (356, 66)
    v.add(f'<path d="M{ax - 6} {ay}l14-14m-12 0h12v12" fill="none" stroke="{c["soft"]}" stroke-width="2.2"/>')
    return v.render()


# ───────────────────────────── the map ─────────────────────────────

def connections(c, mobile=False):
    """Every tool on the left, every project on the right, joined where one uses the other."""
    skip = {'petcommunity', 'jnanashodha'}  # their stack is not listed
    uses = {slug: PROJECTS[slug][3].split(', ') for slug in PROJECTS if slug not in skip}
    order, seen = list(uses), {}
    for i, slug in enumerate(order):
        for tool in uses[slug]:
            seen.setdefault(tool, []).append(i)
    tools = sorted(seen, key=lambda t: (sum(seen[t]) / len(seen[t]), t))
    W_, H_ = (480, 700) if mobile else (1000, 640)
    cx, cy, rx, ry = (236, 340, 96, 292) if mobile else (500, 306, 300, 258)
    size = 13.5 if mobile else 17
    seconds = 2.6
    v = Canvas(W_, H_, f'How {len(tools)} tools connect to {len(order)} projects. ' + ' '.join(f'{PROJECTS[s][0]}: {PROJECTS[s][3]}.' for s in order))
    v.panel(c)
    spot = lambda n, side: (lambda t: (cx + side * rx * math.sqrt(1 - (t * .93) ** 2), cy + ry * t))
    left = {t: spot(0, -1)(-.97 + 1.94 * i / (len(tools) - 1)) for i, t in enumerate(tools)}
    right = {s: spot(0, 1)(-.94 + 1.88 * i / (len(order) - 1)) for i, s in enumerate(order)}
    curve = lambda a, b: f'M{a[0]:.0f} {a[1]:.0f}C{cx - rx * .1:.0f} {a[1]:.0f} {cx + rx * .1:.0f} {b[1]:.0f} {b[0]:.0f} {b[1]:.0f}'
    v.add(f'<path d="{"".join(curve(left[t], right[s]) for s in order for t in uses[s])}" fill="none" stroke="{c["blue"]}" stroke-width="1.3" opacity=".3"/>')
    for t, (x, y) in left.items():
        v.add(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{2.5 + 1.3 * len(seen[t]):.1f}" fill="{c["blue"]}"/>')
        v.text(x - 16, y + size * .34, t, size, c['soft'], 'sans', 'end')
    for s, (x, y) in right.items():
        v.add(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="5" fill="{c["bg"]}" stroke="{c["blue"]}" stroke-width="2"/>')
        v.text(x + 16, y + size * .34, PROJECTS[s][0], size, c['soft'])
    total = len(order) * seconds
    step = 100 / len(order)
    css = f'.sp{{opacity:0;animation:sp {total:.1f}s linear infinite backwards}}@keyframes sp{{0%{{opacity:0}}1%,{step - 1:.1f}%{{opacity:1}}{step:.1f}%,100%{{opacity:0}}}}'
    for i, s in enumerate(order):
        x, y = right[s]
        d = ''.join(curve(left[t], right[s]) for t in uses[s])
        v.add(f'<g class="sp" style="animation-delay:{i * seconds:.1f}s"><path d="{d}" fill="none" stroke="{c["warm"]}" stroke-width="7" opacity=".16"/><path d="{d}" fill="none" stroke="{c["warm"]}" stroke-width="2.4"/><circle cx="{x:.0f}" cy="{y:.0f}" r="7" fill="{c["warm"]}"/>')
        v.text(x + 16, y + size * .34, PROJECTS[s][0], size, c['warm'])
        for t in uses[s]:
            tx, ty = left[t]
            v.add(f'<circle cx="{tx:.0f}" cy="{ty:.0f}" r="{3.5 + 1.3 * len(seen[t]):.1f}" fill="{c["warm"]}"/>')
            v.text(tx - 16, ty + size * .34, t, size, c['warm'], 'sans', 'end')
        v.add('</g>')
    v.css = css
    v.text(28 if mobile else 40, H_ - 24, 'tools', 15, c['dim'], 'mono')
    v.text(W_ - (28 if mobile else 40), H_ - 24, 'projects', 15, c['dim'], 'mono', 'end')
    return v.render()


# ───────────────────────────── recognition and close ─────────────────────────────

AWARDS = [
    ('Finalist', 'ISRO Bharatiya Antariksh Hackathon 2026', 'With Route Resilience', 'M-26 14Q0 -34 26 -30Q30 -4 -14 26zM4 -8a6 6 0 1 0 .1 0M-26 14l-10 2 12-16M-14 26l-2 10 16-12M-30 30l-8 8'),
    ('Commended', 'Letter of Appreciation, MIT Mysore', 'From the Principal, for ERP platforms the campus adopted', 'M-24 -30H12L24 -18V30H-24zM12 -30V-18H24M-12 -6H12M-12 6H12M-12 18H2'),
    ('Certified', 'Google Cybersecurity Professional', 'February 2026, credential I4I0BFTGQ6G2', 'M0 -34L28 -24V0Q28 24 0 36Q-28 24 -28 0V-24zM-12 0L-3 10L14 -10'),
]


def recognition(c, mobile=False):
    title = 'Recognition. ' + ' '.join(f'{a}: {b}. {d}.' for a, b, d, _ in AWARDS)
    v = Canvas(480, 516, title) if mobile else Canvas(1000, 292, title)
    v.panel(c)
    for i, (kind, head, text, icon) in enumerate(AWARDS):
        if mobile:
            y = 24 + i * 164
            v.add(f'<path d="M28 {y + 150}H452" stroke="{c["line"]}"/>' if i < 2 else '', f'<g transform="translate(66 {y + 58}) scale(.9)"><circle r="56" fill="{c["deep"]}" opacity=".4"/><path d="{icon}" fill="none" stroke="{c["blue"]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/></g>')
            v.text(136, y + 26, kind, 17, c['warm'])
            end = v.wrap(136, y + 52, head, 20, c['ink'], 318, 25, 'bold')
            v.wrap(136, end + 2, text, 16, c['soft'], 318, 21)
        else:
            x = 40 + i * 320
            v.add(f'<path d="M{x - 22} 34V258" stroke="{c["line"]}"/>' if i else '', f'<g transform="translate({x + 44} 78) scale(.82)"><circle r="56" fill="{c["deep"]}" opacity=".4"/><circle class="tu" r="56" fill="none" stroke="{c["blue"]}" stroke-width="2" stroke-dasharray="4 13"/><path d="{icon}" fill="none" stroke="{c["blue"]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/></g>')
            v.text(x + 106, 84, kind, 19, c['warm'])
            end = v.wrap(x, 160, head, 21, c['ink'], 276, 27, 'bold')
            v.wrap(x, end + 4, text, 16, c['soft'], 276, 22)
    v.css = '.tu{animation:tu 40s linear infinite}@keyframes tu{to{transform:rotate(360deg)}}'
    return v.render()


def closing(c, mobile=False):
    """Many signals converge on one point: the reply button of the profile."""
    v = Canvas(480, 300, 'Building something that has to work? Write to me.') if mobile else Canvas(1000, 250, 'Building something that has to work? Write to me.')
    v.panel(c)
    W_, H_ = v.width, v.height
    v.add(f'<clipPath id="k"><rect x="2" y="2" width="{W_ - 4}" height="{H_ - 4}" rx="15"/></clipPath><g clip-path="url(#k)" fill="none" stroke="{c["blue"]}">')
    for i in range(23):
        y = -30 + i * (H_ + 60) / 22
        for x0, mid in ((0, .2), (W_, .8)):
            edge = W_ * (.12 if mobile else .24)
            end = edge if x0 == 0 else W_ - edge
            d = f'M{x0} {y:.0f}C{W_ * mid * .5 + x0 * .5:.0f} {y:.0f} {(x0 + end) / 2:.0f} {H_ / 2:.0f} {end:.0f} {H_ / 2:.0f}'
            v.add(f'<path d="{d}" stroke-width="1.1" opacity=".32"/>' + (f'<path class="s" style="animation-delay:{(i * 7 % 23) * .13:.2f}s" d="{d}" pathLength="100" stroke-width="2.4" stroke-linecap="round"/>' if i % 2 else ''))
    v.add('</g>')
    v.css = '.s{stroke-dasharray:7 193;stroke-dashoffset:7;animation:s 3s cubic-bezier(.4,0,.5,1) infinite backwards}@keyframes s{to{stroke-dashoffset:-100}}'
    size = 27 if mobile else 33
    v.text(W_ / 2, H_ / 2 - 42, 'Building something', size, c['ink'], 'bold', 'middle')
    v.text(W_ / 2, H_ / 2 - 42 + size * 1.2, 'that has to work?', size, c['ink'], 'bold', 'middle')
    v.add(f'<rect x="{W_ / 2 - 84}" y="{H_ / 2 + 24}" width="168" height="48" rx="10" fill="{c["blue"]}"/>')
    v.text(W_ / 2, H_ / 2 + 55, 'Write to me', 20, c['bg'], 'bold', 'middle')
    return v.render()


# ───────────────────────────── output ─────────────────────────────

def write(folder, files):
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')


def live(numbers, languages, weeks):
    return {f'activity{"-mobile" if m else ""}.{t}.svg': activity(numbers, languages, weeks, m, t) for t in THEMES for m in (False, True)}


def main():
    files = {}
    for theme, c in THEMES.items():
        for name, draw in (('hero', hero), ('journey', journey), ('stack', stack), ('map', connections), ('recognition', recognition), ('closing', closing)):
            files[f'{name}.{theme}.svg'], files[f'{name}-mobile.{theme}.svg'] = draw(c), draw(c, True)
        files.update({f'project-{slug}.{theme}.svg': card(c, slug) for slug in PROJECTS if slug not in CASES})
        for slug in CASES:
            files[f'case-{slug}.{theme}.svg'], files[f'case-{slug}-mobile.{theme}.svg'] = case(c, slug), case(c, slug, True)
    write(OUT, files)
    print(f'Drew {len(files)} panels.')


if __name__ == '__main__':
    main()
