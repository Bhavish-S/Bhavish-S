#!/usr/bin/env python3
"""Draw the profile's panels, project cards and header network.

    python tools/profile_art.py      redraw every panel and project card
    activity(...)                    the live numbers panel (called by refresh_stats.py)

The network in the header is real: tools/train_network.py trains it, network.json holds
its weights, and every activation drawn comes from a forward pass.
Type is outlined from Geist and Geist Mono (SIL Open Font License 1.1).
"""
import base64
import json
import math
import random
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets' / 'profile'
KIT = json.loads(Path(__file__).with_name('type.json').read_text(encoding='utf-8'))
NET = json.loads(Path(__file__).with_name('network.json').read_text(encoding='utf-8'))
NAME = json.loads(Path(__file__).with_name('diffusion.json').read_text(encoding='utf-8'))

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


PROJECTS = {
    'route': ('Route Resilience', 'ISRO BAH 2026 finalist', 'Models which roads a flood will cut, then finds the evacuation routes that survive.', 'Python, GeoPandas, NetworkX',
              [['satellite', 'road data'], ['graph', 'flood risk'], ['safe route']], 'safe route'),
    'leafcure': ('LeafCure', 'Computer vision', 'Diagnoses crop disease from a photo of the leaf and recommends a treatment.', 'Python, TensorFlow, JavaScript',
                 [['leaf photo'], ['vision model'], ['disease', 'treatment']], 'vision model'),
    'claim': ('Claim_Ai', 'Applied AI', 'Reads insurance documents, triages the claim and flags what breaks policy.', 'TypeScript, Next.js, AI APIs',
              [['claim', 'documents'], ['OCR', 'triage'], ['decision', 'anomaly']], 'triage'),
    'uniconv': ('UniConv', 'Live', 'Converts files inside the browser with AES-256 encryption. Nothing is kept on a server.', 'React, Supabase',
                [['any file'], ['WebAssembly'], ['PDF', 'image', 'more']], 'WebAssembly'),
    'acadops': ('AcadOps ERP', 'Live', 'Runs academic operations with fine-grained roles, faculty workloads and policy tracking.', 'Next.js, Express, PostgreSQL',
                [['admin', 'faculty', 'student'], ['access roles'], ['workload', 'policy']], 'access roles'),
    'placepro': ('MITM PlacePro', 'In use on campus', 'Runs placement drives: who is eligible, who applied, who got hired.', 'Next.js, NestJS, PostgreSQL',
                 [['students', 'companies'], ['eligibility'], ['drives', 'offers']], 'eligibility'),
    'nodue': ('NoDue Portal', 'In use on campus', 'Replaced paper signatures for student clearance across every department.', 'Next.js, PostgreSQL',
              [['student'], ['library', 'labs', 'accounts'], ['cleared']], 'cleared'),
    'jnanashodha': ('Jnanashodha', 'Live', 'Takes doctoral candidates from admission through to thesis evaluation.', 'React, Tailwind CSS',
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


# ───────────────────────────── the header ─────────────────────────────

def hero(c, mobile=False):
    """Random points become a name. Every curve is one point's path through a real diffusion sampler."""
    spec = NAME['phone' if mobile else 'wide']
    v = Canvas(480 if mobile else 1000, 620 if mobile else 580, 'Bhavish S, AI and software engineer. I build intelligent software, and I secure what I build. '
               f'Animation: {len(spec["paths"]):,} points of random noise are denoised into the name.')
    v.panel(c)
    W_, H_ = v.width, v.height
    groups = [''] * 8
    for i, p in enumerate(spec['paths']):
        d = f'M{p[0][0]} {p[0][1]}' + 'l' + ' '.join(f'{b[0] - a[0]} {b[1] - a[1]}' for a, b in zip(p, p[1:]))
        groups[i % 8] += f'<path d="{d}" pathLength="100"/>'
    v.add(f'<clipPath id="k"><rect x="2" y="2" width="{W_ - 4}" height="{H_ - 4}" rx="15"/></clipPath><radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".2"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient>'
          f'<linearGradient id="fd" x2="0" y2="1"><stop stop-color="{c["bg"]}" stop-opacity="0"/><stop offset=".6" stop-color="{c["bg"]}" stop-opacity=".9"/><stop offset="1" stop-color="{c["bg"]}"/></linearGradient>'
          f'<g clip-path="url(#k)"><ellipse cx="{W_ / 2}" cy="{spec["y"] - spec["size"] * .3:.0f}" rx="{W_ * .5}" ry="{H_ * .42:.0f}" fill="url(#gl)"/>'
          f'<g fill="none" stroke-linecap="round" stroke-linejoin="round"><g id="q" stroke="{c["blue"]}" stroke-width=".8" stroke-opacity="{.2 if c["bg"] < "#8" else .26}">'
          + ''.join(f'<g id="q{i}">{g}</g>' for i, g in enumerate(groups)) + '</g></g>')
    fade = 400 if not mobile else 330
    v.add(f'<rect y="{fade}" width="{W_}" height="{H_ - fade}" fill="url(#fd)"/><g class="nm">')
    v.text(spec['x'], spec['y'], 'Bhavish S', spec['size'], c['ink'], 'bold')
    dot = 4.2 if not mobile else 3
    v.add('</g><g fill="none" stroke-linecap="round">')
    # The same curves again, drawn as one round dot each that travels from noise to name.
    for i, g in enumerate(groups):
        v.add(f'<g class="dt" style="animation-delay:{i * .09:.2f}s" stroke="{c["warm"] if i == 3 else c["blue"]}" stroke-width="{dot}">{g}</g>')
    v.add('</g></g>')
    # 13 seconds: gather, hold the solid name, scatter.
    v.css = ('.dt{stroke-dasharray:0 200;stroke-dashoffset:-99.6;opacity:0;animation:dt 13s infinite backwards}'
             '@keyframes dt{0%{stroke-dashoffset:0;opacity:1;animation-timing-function:cubic-bezier(.45,0,.15,1)}34%{stroke-dashoffset:-99.6;opacity:1}40%{opacity:0}89%{stroke-dashoffset:-99.6;opacity:0}91%{stroke-dashoffset:-99.6;opacity:1;animation-timing-function:cubic-bezier(.6,0,.6,1)}100%{stroke-dashoffset:0;opacity:1}}'
             '.nm{animation:nm 13s infinite backwards}@keyframes nm{0%,28%{opacity:.07}38%,89%{opacity:1}94%,100%{opacity:.07}}')
    count = f'{len(spec["paths"]):,}'
    if mobile:
        v.text(30, 420, 'AI and software engineer', 29, c['blue'], 'bold')
        v.wrap(30, 460, 'I build intelligent software, and I secure what I build.', 21, c['soft'], 420, 29)
        v.wrap(30, 550, f'{count} points of random noise, denoised into a name by a real diffusion sampler', 14.5, c['dim'], 420, 21, 'mono')
        return v.render()
    v.text(66, 452, 'AI and software engineer', 36, c['blue'], 'bold')
    v.text(67, 490, 'I build intelligent software, and I secure what I build.', 21, c['soft'])
    v.add(f'<path d="M66 520H934" stroke="{c["line"]}"/>')
    v.text(66, 548, f'{count} points of random noise, denoised into a name', 14, c['soft'], 'mono')
    v.text(934, 548, 'real diffusion sampler', 14, c['dim'], 'mono', 'end')
    return v.render()


def chapter(c, number, heading, line, mobile=False):
    """A numbered divider with interfering waves; every chapter has its own frequencies."""
    W_, H_ = (480, 104) if mobile else (1000, 128)
    v = Canvas(W_, H_, f'Chapter {number}. {heading}. {line}')
    left, mid, k = (318, 34, .5) if mobile else (520, H_ / 2, 1)
    a, b = 1.2 + number * .37, 2.9 + (number * 1.7) % 2.3
    v.add(f'<linearGradient id="w"><stop stop-color="{c["blue"]}" stop-opacity="0"/><stop offset=".55" stop-color="{c["blue"]}"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity=".25"/></linearGradient>')
    for i in range(18):
        pts = []
        for n in range(25):
            t = n / 24
            swell = math.sin(math.pi * min(1, t * 1.05)) ** 1.4
            y = mid + k * swell * (math.sin(t * a * math.pi * 2 + i * .13) * 24 + math.sin(t * b * math.pi + i * .24) * (i - 8.5) * 2.7)
            pts.append((left + t * (W_ - left - 6), y))
        d = f'M{pts[0][0]:.0f} {pts[0][1]:.1f}' + ''.join(f'L{x:.0f} {y:.1f}' for x, y in pts[1:])
        v.add(f'<path d="{d}" fill="none" stroke="url(#w)" stroke-width="1.1" opacity=".5"/>' + (f'<path class="s" style="animation-delay:{i * .21:.2f}s" d="{d}" pathLength="100" fill="none" stroke="{c["warm"] if i == 9 else c["blue"]}" stroke-width="2.2" stroke-linecap="round"/>' if i % 3 == 0 else ''))
    v.css = '.s{stroke-dasharray:5 195;stroke-dashoffset:5;animation:s 4.2s linear infinite backwards}@keyframes s{to{stroke-dashoffset:-100}}'
    size = 58 if mobile else 78
    v.text(2, H_ - (30 if mobile else 32), f'0{number}', size, c['blue'], 'bold')
    x = 88 if mobile else 122
    v.text(x, H_ - (54 if mobile else 64), heading, 25 if mobile else 35, c['ink'], 'bold')
    v.text(x + 1, H_ - (30 if mobile else 34), line, 14.5 if mobile else 18, c['soft'])
    v.add(f'<path d="M0 {H_ - 1}H{W_}" stroke="{c["line"]}" stroke-width="1.5"/>')
    return v.render()


CHAPTERS = [
    ('Who I am', 'Engineer, founder-side operator, student'),
    ('The route so far', 'From a first commit to a national final'),
    ('AI systems', 'Three problems, opened up layer by layer'),
    ('Products in use', 'Shipped with Vovalyx, for real people'),
    ('How I build', 'Security sits inside the pipeline'),
    ('Toolkit', 'What I reach for, and where it is used'),
    ('Live activity', 'Redrawn from GitHub every six hours'),
    ('Recognition', 'Credentials you can check'),
]

FACTS = [
    ('Role', 'AI and software engineer', ''),
    ('Company', 'CFO, CRO and Security Lead', 'Vovalyx, custom software studio'),
    ('Degree', 'B.E. Computer Science', 'MIT Mysore, 2023 to 2027'),
    ('Focus', 'Applied AI, full-stack, security', 'From model to hardened deployment'),
    ('Based in', 'Mysore, India', 'Open to roles and collaboration'),
]


def whoami(c, mobile=False):
    title = 'About Bhavish S. ' + ' '.join(f'{a}: {b}. {d}' for a, b, d in FACTS)
    boards = sample_game()
    art, css, _ = network(c, boards, *((24, 16, 432, 290, 70) if mobile else (520, 36, 460, 410, 150)))
    v = Canvas(480, 760, title, css) if mobile else Canvas(1000, 520, title, css)
    v.panel(c)
    if not mobile:
        v.add(f'<radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".18"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient><ellipse cx="745" cy="240" rx="250" ry="235" fill="url(#gl)"/>')
    v.add(art)
    v.text(*((240, 336) if mobile else (745, 482)), f'A working network: {NET["parameters"]:,} trained parameters', 15, c['soft'], 'sans', 'middle')
    y, x = (386, 28) if mobile else (68, 46)
    for i, (label, main_, sub) in enumerate(FACTS):
        if i:
            v.add(f'<path d="M{x} {y - 32}H{452 if mobile else 480}" stroke="{c["line"]}"/>')
        v.text(x, y, label, 15.5, c['warm'])
        v.text(x + 104, y, main_, 20.5, c['ink'], 'bold')
        if sub:
            v.text(x + 104, y + 25, sub, 16, c['soft'])
        y += (62 if not sub else 88) + (6 if not mobile else -4)
    return v.render()


# ───────────────────────────── systems, taken apart ─────────────────────────────

def plate(c, kind, seed):
    """The surface of one layer, drawn flat in a 200 x 200 square."""
    r, out = random.Random(seed), ''
    if kind == 'pixels':
        for i in range(12):
            for j in range(12):
                level = .5 + .5 * math.sin(i * .55 + seed) * math.cos(j * .5 + i * .2)
                out += f'<rect x="{10 + i * 15}" y="{10 + j * 15}" width="13.6" height="13.6" fill="{c["blue"]}" opacity="{max(.06, min(.95, level * .75 + r.uniform(-.14, .14))):.2f}"/>'
    elif kind == 'matrix':
        for i in range(12):
            for j in range(i + 1):
                if i == j or r.random() < .34:
                    tone = c['ink'] if i == j else c['blue']
                    for a, b in {(i, j), (j, i)}:
                        out += f'<circle cx="{17 + a * 15}" cy="{17 + b * 15}" r="{4.6 if i == j else 5.4}" fill="{tone}" opacity="{.5 if i == j else .95}"/>'
    elif kind == 'heat':
        spots = [(r.uniform(40, 160), r.uniform(40, 160), r.uniform(26, 44)) for _ in range(3)]
        for i in range(12):
            for j in range(12):
                x, y = 17 + i * 15, 17 + j * 15
                heat = max(math.exp(-((x - a) ** 2 + (y - b) ** 2) / (q * q)) for a, b, q in spots)
                out += f'<rect class="p" style="animation-delay:{(i + j) * .07:.2f}s" x="{x - 6.8}" y="{y - 6.8}" width="13.6" height="13.6" rx="2" fill="{c["warm"] if heat > .35 else c["blue"]}" opacity="{max(.13, heat):.2f}"/>'
    elif kind == 'text':
        for i in range(10):
            x = 16
            while x < 170:
                w = r.choice((14, 22, 30, 44))
                w = min(w, 184 - x)
                hot = r.random() < .16
                out += f'<rect x="{x}" y="{18 + i * 17}" width="{w}" height="8" rx="3" fill="{c["warm"] if hot else c["blue"]}" opacity="{.95 if hot else .5}"/>'
                x += w + 7
    elif kind == 'features':
        for a in range(3):
            for b in range(3):
                f, g = r.uniform(.4, 1.5), r.uniform(.4, 1.5)
                for i in range(5):
                    for j in range(5):
                        out += f'<rect x="{12 + a * 60 + i * 11}" y="{12 + b * 60 + j * 11}" width="10" height="10" fill="{c["blue"]}" opacity="{.12 + .8 * abs(math.sin(i * f + a) * math.cos(j * g + b)):.2f}"/>'
    elif kind == 'bars':
        for i in range(8):
            h = 150 * (1 if i == 5 else r.uniform(.12, .5))
            out += f'<rect x="{17 + i * 21.5}" y="{182 - h:.0f}" width="15" height="{h:.0f}" rx="3" fill="{c["warm"] if i == 5 else c["blue"]}" opacity="{1 if i == 5 else .7}"/>'
    elif kind == 'answer':
        out = f'<circle cx="100" cy="100" r="76" fill="none" stroke="{c["warm"]}" stroke-width="2" opacity=".5"/><circle class="p" cx="100" cy="100" r="58" fill="{c["warm"]}" opacity=".25"/><circle cx="100" cy="100" r="40" fill="{c["warm"]}"/><path d="M90 110L110 116L98 74" fill="none" stroke="{c["bg"]}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>'
    return out


# Layers run from what goes in (bottom of the stack) to what comes out (top).
SYSTEMS = {
    'route': ('Satellites see the roads. This finds the ones that survive.',
              'Built for the ISRO Bharatiya Antariksh Hackathon 2026, where it reached the final. It treats a road network as a graph, scores how exposed each link is to flooding, and recalculates evacuation routes as links fail.',
              [('Satellite imagery', 'Raw road and terrain data', 'pixels'), ('Road graph', 'Junctions and links as a matrix', 'matrix'), ('Flood exposure', 'Risk scored link by link', 'heat'), ('Evacuation plan', 'The safest path still open', 'answer')]),
    'leafcure': ('A photo goes in. A treatment plan comes out.',
                 'Plant disease costs farmers harvests because diagnosis comes late. LeafCure runs a photo through a vision model, identifies the disease and recommends what to do about it.',
                 [('Photo', 'Taken in the field', 'pixels'), ('Feature maps', 'Texture, colour and edges', 'features'), ('Diagnosis', 'Each disease gets a probability', 'bars'), ('Treatment', 'What to do next', 'answer')]),
    'claim': ('It reads the paperwork, so people can make the call.',
              'Insurance claims arrive as stacks of documents. Claim_Ai extracts the facts with OCR, checks them against the policy and surfaces what looks wrong, so reviewers spend their time on judgement and not on reading.',
              [('Documents', 'Forms, bills and reports', 'text'), ('Extracted facts', 'Read by OCR and structured', 'matrix'), ('Anomaly check', 'Compared with the policy', 'heat'), ('Triage', 'Ready for a decision', 'answer')]),
}


def system(c, slug, mobile=False):
    """An exploded view: the layers of a system lifted apart, with data rising through them."""
    name, status, _, built, *_ = PROJECTS[slug]
    head, about, layers = SYSTEMS[slug]
    title = f'{name}. {status}. {head} {about} Built with {built}. Layers: ' + ', '.join(f'{a} ({b.lower()})' for a, b, _ in layers) + '.'
    v = Canvas(480, 900, title) if mobile else Canvas(1000, 560, title)
    v.panel(c)
    k, gap = (.84, 82) if mobile else (.98, 103)
    ax, ay = .866 * k, .46 * k
    cx, top = (160, 40) if mobile else (608, 40)
    half = 200 * ay
    v.add(f'<radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".2"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient><ellipse cx="{cx}" cy="{top + half + gap * 1.5:.0f}" rx="{230 * k:.0f}" ry="{250 * k:.0f}" fill="url(#gl)"/>')
    at = lambda level: top + (3 - level) * gap
    for level, (label, sub, kind) in enumerate(layers):
        y, last = at(level), level == 3
        tone = c['warm'] if last else c['blue']
        if level:  # signals rising from the layer below
            for n, (a, b) in enumerate(((.18, .18), (.5, .5), (.82, .82), (.18, .82), (.82, .18), (.35, .6), (.65, .35))):
                px, py = cx + (a - b) * 200 * ax, (a + b) * 200 * ay
                v.add(f'<path d="M{px:.0f} {at(level - 1) + py:.0f}V{y + py:.0f}" stroke="{c["blue"]}" stroke-width="1" opacity=".35"/><path class="u" style="animation-delay:{(n * .37 + level * .3) % 1.8:.2f}s" d="M{px:.0f} {at(level - 1) + py:.0f}V{y + py:.0f}" pathLength="100" stroke="{tone}" stroke-width="3" stroke-linecap="round"/>')
        corner = lambda a, b: f'{cx + (a - b) * 200 * ax:.1f} {y + (a + b) * 200 * ay:.1f}'
        v.add(f'<g class="fl" style="animation-delay:{-level * .9:.1f}s"><path d="M{corner(0, 1)}L{corner(1, 1)}L{corner(1, 0)}v7L{cx} {y + 2 * half + 7:.1f}L{cx - 200 * ax:.1f} {y + half + 7:.1f}z" fill="{tone}" opacity=".5"/>'
              f'<path d="M{corner(0, 0)}L{corner(1, 0)}L{corner(1, 1)}L{corner(0, 1)}z" fill="{c["panel"]}" fill-opacity=".93" stroke="{tone}" stroke-width="1.6" stroke-linejoin="round"/>'
              f'<g transform="matrix({ax:.3f} {ay:.3f} {-ax:.3f} {ay:.3f} {cx} {y})">{plate(c, kind, level + len(slug))}</g></g>')
        lx, ly = cx + 200 * ax, y + half
        tx = lx + (22 if mobile else 44)
        v.add(f'<path d="M{lx + 5:.0f} {ly:.0f}H{tx - 8:.0f}" stroke="{tone}" stroke-width="1.4"/>')
        v.text(tx, ly + 1, label, 15 if mobile else 18, c['warm'] if last else c['ink'], 'bold')
        v.wrap(tx, ly + (20 if mobile else 23), sub, 12.5 if mobile else 14.5, c['soft'], 130 if mobile else 146, 16 if mobile else 19)
    v.css = ('.u{stroke-dasharray:9 191;stroke-dashoffset:9;animation:u 1.8s linear infinite backwards}@keyframes u{to{stroke-dashoffset:-100}}'
             '.fl{animation:fl 5s ease-in-out infinite alternate}@keyframes fl{from{transform:translateY(3px)}to{transform:translateY(-5px)}}')
    tx, ty, tw = (28, 520, 424) if mobile else (40, 78, 336)
    v.text(tx, ty, name, 34, c['ink'], 'bold')
    v.text(tx + 1, ty + 29, status, 17, c['warm'])
    end = v.wrap(tx, ty + 76, head, 23, c['ink'], tw, 30, 'bold')
    v.wrap(tx, end + 10, about, 17, c['soft'], tw, 25.5)
    v.text(tx, v.height - 34, built, 14.5, c['blue'], 'mono')
    x, y = (438, ty - 8) if mobile else (356, 70)
    v.add(f'<path d="M{x - 6} {y}l14-14m-12 0h12v12" fill="none" stroke="{c["soft"]}" stroke-width="2.2"/>')
    return v.render()


# ───────────────────────────── shipped products ─────────────────────────────

SHIPPED = {
    'uniconv': ('Universal file converter', 'Converts, extracts and cleans files in the browser, with AI watermark removal, PDF table extraction and AES-256 encryption.', 'React, Supabase, AI tools'),
    'acadops': ('Academic operations', 'Governance-first ERP for a campus: ten access roles, separation of duties and an audit log that cannot be edited.', 'Next.js, Express, PostgreSQL'),
    'placepro': ('Campus placements', 'Three portals, for admins, students and companies, with placement drives scheduled automatically.', 'Next.js, NestJS, Neon Postgres'),
    'nodue': ('Student clearance', 'Replaced paper signatures at MIT Mysore with a six-stage clearance flow and online fee payment.', 'Next.js, PostgreSQL, HDFC gateway'),
    'jnanashodha': ('Doctoral research', 'Takes Ph.D. candidates from an eight-stage application through to thesis, with a dashboard for each of five roles.', 'React, Tailwind CSS'),
    'petcommunity': ('Pet platform', 'One home for pet parents: matchmaking, a verified vet network and an encyclopedia of breeds.', 'A Vovalyx product'),
}


def product(c, slug):
    """A real screenshot, floating in perspective above the layers that hold it up."""
    kind, about, built = SHIPPED[slug]
    name = PROJECTS[slug][0]
    v = Canvas(560, 560, f'{name}. {kind}. {about} {built}.')
    v.panel(c)
    shot = base64.b64encode((Path(__file__).with_name('shots') / f'{slug}.jpg').read_bytes()).decode()
    v.add(f'<clipPath id="k"><path d="M1.5 316V17A15.5 15.5 0 0 1 17 1.5H543A15.5 15.5 0 0 1 558.5 17V316z"/></clipPath><clipPath id="r"><rect y="-40" width="640" height="492" rx="16"/></clipPath>'
          f'<radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".34"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient>'
          f'<g clip-path="url(#k)"><path d="M0 0H560V320H0z" fill="{c["panel"]}"/><ellipse cx="280" cy="170" rx="290" ry="190" fill="url(#gl)"/>')
    tilt = lambda dx, dy: f'matrix(.62 -.13 .2 .47 {40 + dx} {92 + dy})'
    for n in (2, 1):
        v.add(f'<g class="fl" style="animation-delay:{-n * .7:.1f}s"><rect transform="{tilt(-n * 13, n * 21)}" width="640" height="490" rx="16" fill="{c["bg"]}" fill-opacity=".7" stroke="{c["blue"]}" stroke-width="2" opacity="{.75 - n * .2:.2f}"/></g>')
    v.add(f'<g class="fl"><g transform="{tilt(0, 0)}"><rect y="6" x="-6" width="652" height="496" rx="18" fill="#000" opacity=".28"/><rect width="640" height="490" rx="16" fill="{c["bg"]}"/>'
          f'<circle cx="22" cy="19" r="6" fill="{c["dim"]}"/><circle cx="42" cy="19" r="6" fill="{c["dim"]}"/><circle cx="62" cy="19" r="6" fill="{c["dim"]}"/><rect x="190" y="9" width="260" height="20" rx="10" fill="{c["line"]}"/>'
          f'<g transform="translate(0 38)" clip-path="url(#r)"><image width="640" height="480" href="data:image/jpeg;base64,{shot}"/></g><rect width="640" height="490" rx="16" fill="none" stroke="{c["blue"]}" stroke-width="2.4"/></g></g></g><path d="M1 316H559" stroke="{c["line"]}" stroke-width="1.5"/>')
    v.css = '.fl{animation:fl 6s ease-in-out infinite alternate}@keyframes fl{from{transform:translateY(4px)}to{transform:translateY(-6px)}}'
    v.text(32, 368, name, 32, c['ink'], 'bold')
    v.text(33, 396, kind, 17.5, c['warm'])
    v.wrap(32, 432, about, 18.5, c['soft'], 498, 26)
    v.text(32, 532, built, 15, c['blue'], 'mono')
    v.add(f'<path d="M508 362l16-16m-14 0h14v14" fill="none" stroke="{c["soft"]}" stroke-width="2.4"/>')
    return v.render()


def studio(c, mobile=False):
    services = [('Web apps', 'Built around the workflow'), ('ERP systems', 'For campuses and companies'), ('Mobile apps', 'One product, every screen'), ('Automation', 'Less copying, fewer errors')]
    v = Canvas(480, 540, 'Vovalyx, a custom software studio. Visit vovalyx.in') if mobile else Canvas(1000, 400, 'Vovalyx, a custom software studio. Visit vovalyx.in')
    v.panel(c)
    W_, H_ = v.width, v.height
    v.add(f'<clipPath id="k"><rect x="2" y="2" width="{W_ - 4}" height="{H_ - 4}" rx="15"/></clipPath><g clip-path="url(#k)" fill="none" stroke="{c["blue"]}">')
    # Falling chevrons, for the initial.
    ox, arm, first, gap = (404, 62, -60, 20) if mobile else (748, 190, -160, 22)
    for i in range(10 if mobile else 16):
        y = first + i * gap
        near = i / (9 if mobile else 15)
        v.add(f'<path class="vv" style="animation-delay:{i * .13:.2f}s" d="M{ox - arm} {y - arm * .1:.0f}L{ox} {y + arm * .55 * (.6 + near * .4):.0f}L{ox + arm} {y - arm * .1:.0f}" stroke-width="{1 + near * 2.4:.1f}" stroke-linejoin="round" opacity="{.1 + near * .75:.2f}" stroke="{c["warm"] if near == 1 else c["blue"]}"/>')
    v.add('</g>')
    v.css = '.vv{animation:vv 2.6s ease-in-out infinite alternate}@keyframes vv{from{opacity:.3}}'
    m = 28 if mobile else 46
    v.text(m, 100 if mobile else 106, 'Vovalyx', 58 if mobile else 74, c['ink'], 'bold')
    v.text(m + 2, 140 if mobile else 148, 'Engineer your vision.', 23, c['blue'], 'bold')
    v.wrap(m + 2, 182, 'A custom software studio. I look after its finances, its growth and the security of everything it ships.', 18, c['soft'], 424 if mobile else 470, 26)
    for i, (a, b) in enumerate(services):
        x, y = (m + (i % 2) * 218, 312 + (i // 2) * 74) if mobile else (m + i * 232, 336)
        v.add(f'<path d="M{x} {y - 22}h26" stroke="{c["warm"]}" stroke-width="3"/>')
        v.text(x, y + 4, a, 18, c['ink'], 'bold')
        v.text(x, y + 26, b, 14, c['soft'])
    if mobile:
        v.add(f'<rect x="28" y="456" width="180" height="46" rx="10" fill="{c["blue"]}"/>')
        v.text(118, 485, 'Visit vovalyx.in', 17, c['bg'], 'bold', 'middle')
    else:
        v.text(m + 2, 258, 'vovalyx.in', 18, c['blue'], 'bold')
        v.add(f'<path d="M{m + 100} 257l13-13m-11 0h11v11" fill="none" stroke="{c["blue"]}" stroke-width="2.2"/>')
    return v.render()


# ───────────────────────────── how I build ─────────────────────────────

GATES = [('Push', 'Small, focused changes', 0), ('Static scan', 'Lint, SAST, secrets', 1), ('Build', 'A clean container', 0), ('Live scan', 'DAST and image CVEs', 1), ('Staging', 'Checked by a person', 0), ('Production', 'Logged and monitored', 0)]
RULES = [('Recon first, code second', 'Understand the system and the people in it before changing either.'), ('Test everything, trust nothing', 'Every input is hostile until something proves it is not.'),
         ('Clear beats clever', 'Code gets read far more often than it gets written.'), ('Security is not a phase', 'It is reviewed before the merge, not after the incident.')]


def pipeline(c, mobile=False):
    title = 'How I build. Pipeline: ' + ', '.join(f'{a} ({b.lower()})' for a, b, _ in GATES) + '. Findings at either scan reject the build. Principles: ' + ' '.join(f'{a}. {b}' for a, b in RULES)
    v = Canvas(480, 1010, title) if mobile else Canvas(1000, 500, title)
    v.panel(c)
    pts = [(62, 62 + i * 88) for i in range(6)] if mobile else [(92 + i * 163, 110) for i in range(6)]
    a, b = pts[0], pts[-1]
    main_ = f'M{a[0]} {a[1]}L{b[0]} {b[1]}'
    v.add(f'<path d="{main_}" stroke="{c["line"]}" stroke-width="3"/>')
    for n in range(4):
        v.add(f'<path class="go" style="animation-delay:{n * 1.5:.1f}s" d="{main_}" pathLength="100" stroke="{c["blue"]}" stroke-width="7" stroke-linecap="round"/>')
    for i, (x, y) in enumerate(pts):
        name, sub, gate = GATES[i]
        last = i == 5
        if gate:  # the reject path
            d = f'M{x} {y}H{x + 330}' if mobile else f'M{x} {y}V{y + 122}'
            d = f'M{x} {y}q0 46 40 46H{x + 330}' if mobile else d
            v.add(f'<path d="{d}" fill="none" stroke="{c["warm"]}" stroke-width="1.6" stroke-dasharray="3 6"/><path class="no" style="animation-delay:{i * .9:.1f}s" d="{d}" fill="none" pathLength="100" stroke="{c["warm"]}" stroke-width="7" stroke-linecap="round"/>')
            v.text(*((x + 338, y + 51) if mobile else (x + 14, y + 118)), 'rejected', 14.5, c['warm'], 'mono')
        r = 21
        if gate:
            v.add(f'<path d="M{x} {y - 26}l22 8v16q0 18-22 28q-22-10-22-28v-16z" fill="{c["bg"]}" stroke="{c["warm"]}" stroke-width="2.4" stroke-linejoin="round"/><path d="M{x - 9} {y}l6 7 12-14" fill="none" stroke="{c["warm"]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>')
        else:
            v.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c["blue"] if last else c["bg"]}" stroke="{c["blue"]}" stroke-width="2.4"/><circle cx="{x}" cy="{y}" r="6" fill="{c["bg"] if last else c["blue"]}"/>')
        if mobile:
            v.text(x + 44, y - 2, name, 19, c['ink'], 'bold')
            v.text(x + 44, y + 20, sub, 15, c['soft'])
        else:
            v.text(x, y - 50, name, 18, c['ink'], 'bold', 'middle')
            v.add(f'<rect x="{x - v.measure(sub, 14) / 2 - 5:.0f}" y="{y + 38}" width="{v.measure(sub, 14) + 10:.0f}" height="22" fill="{c["bg"]}"/>')
            v.text(x, y + 54, sub, 14, c['soft'], 'sans', 'middle')
    v.css = ('.go{stroke-dasharray:0 200;stroke-dashoffset:0;opacity:0;animation:go 6s linear infinite}@keyframes go{0%{opacity:1}100%{stroke-dashoffset:-100;opacity:1}}'
             '.no{stroke-dasharray:0 200;opacity:0;animation:no 5.4s ease-in infinite}@keyframes no{0%{stroke-dashoffset:0;opacity:0}10%{opacity:1}45%{stroke-dashoffset:-100;opacity:1}55%,100%{stroke-dashoffset:-100;opacity:0}}')
    y0 = 604 if mobile else 268
    v.add(f'<path d="M{28 if mobile else 46} {y0}H{452 if mobile else 954}" stroke="{c["line"]}"/>')
    for i, (head, text) in enumerate(RULES):
        x, y = (28, y0 + 46 + i * 90) if mobile else (46 + (i % 2) * 476, y0 + 52 + (i // 2) * 98)
        v.text(x, y, str(i + 1), 30, c['blue'], 'bold')
        v.text(x + 40, y - 4, head, 20, c['ink'], 'bold')
        v.wrap(x + 40, y + 22, text, 16.5, c['soft'], 384, 23)
    return v.render()


# ───────────────────────────── toolkit ─────────────────────────────

TOOLKIT = [
    ('Intelligence', [('Python', 'python'), ('TensorFlow', None), ('AI APIs', None), ('NetworkX', None), ('GeoPandas', None)]),
    ('Languages', [('TypeScript', 'typescript'), ('JavaScript', 'javascript'), ('Go', 'go'), ('Bash', 'bash')]),
    ('Applications', [('React', 'react'), ('Next.js', 'next-js'), ('Express', 'express'), ('Node.js', None), ('Tailwind CSS', 'tailwind'), ('Vite', 'vite')]),
    ('Platform', [('PostgreSQL', 'postgresql'), ('Supabase', 'supabase'), ('Firebase', 'firebase'), ('Docker', 'docker'), ('Linux', 'linux'), ('Git', 'git'), ('GitHub Actions', 'github-actions'), ('Vercel', 'vercel')]),
    ('Security', [('Burp Suite', 'burp-suite'), ('Metasploit', 'metasploit'), ('Wireshark', 'wireshark'), ('Nmap', 'nmap'), ('Splunk', 'splunk'), ('ELK', None), ('Kali Linux', 'kalilinux')]),
]


def logo(slug, theme):
    s = (ROOT / 'assets' / 'badges' / f'{slug}.{theme}.svg').read_text(encoding='utf-8')
    return re.search(r'<g transform="translate[^>]*>(.*?)</g>', s, re.S)[1]


def stack(c, mobile=False):
    theme = 'dark' if c is THEMES['dark'] else 'light'
    title = 'Toolkit. ' + ' '.join(f'{k}: {", ".join(n for n, _ in t)}.' for k, t in TOOLKIT)
    W_, m = (480, 28) if mobile else (1000, 46)
    body, y = [], 34 if mobile else 30
    v = Canvas(W_, 100, title)
    for row, (group, tools) in enumerate(TOOLKIT):
        x0 = m if mobile else 212
        if row:
            v.add(f'<path d="M{m} {y - 14}H{W_ - m}" stroke="{c["line"]}"/>')
        v.text(m, y + (14 if mobile else 32), group, 19, c['ink'], 'bold')
        y += 32 if mobile else 6
        x = x0
        for name, slug in tools:
            w = v.measure(name, 16) + 58
            if x + w > W_ - m:
                x, y = x0, y + 50
            v.add(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="42" rx="9" fill="{c["panel"]}" stroke="{c["line"]}" stroke-width="1.4"/>')
            if slug:
                v.add(f'<g transform="translate({x + 13:.1f} {y + 11}) scale(.84)">{logo(slug, theme)}</g>')
            else:  # libraries without a logo on file get a small network mark
                v.add(f'<g transform="translate({x + 20:.1f} {y + 21})" fill="{c["blue"]}"><path d="M-5-6L6 0L-5 6" fill="none" stroke="{c["blue"]}" stroke-width="1.6"/><circle cx="-5" cy="-6" r="3"/><circle cx="6" r="3"/><circle cx="-5" cy="6" r="3"/></g>')
            v.text(x + 43, y + 27, name, 16, c['ink'])
            x += w + 9
        y += 42 + 30
    v.height = y - 12
    body, v.body = v.body, []
    v.panel(c)
    v.body += body
    return v.render()


# ───────────────────────────── recognition ─────────────────────────────

AWARDS = [
    ('Finalist', 'ISRO Bharatiya Antariksh Hackathon 2026', 'National final with Route Resilience, a satellite road network platform.', 'M-26 14Q0 -34 26 -30Q30 -4 -14 26zM4 -8a6 6 0 1 0 .1 0M-26 14l-10 2 12-16M-14 26l-2 10 16-12M-30 30l-8 8'),
    ('Commended', 'Letter of Appreciation, MIT Mysore', 'From the Principal, Dr. Murali S., for ERP platforms the campus adopted. Ref. MITM/2026/128.', 'M-24 -30H12L24 -18V30H-24zM12 -30V-18H24M-12 -6H12M-12 6H12M-12 18H2'),
    ('Certified', 'Google Cybersecurity Professional', 'Completed 11 February 2026 on Coursera. Credential I4I0BFTGQ6G2.', 'M0 -34L28 -24V0Q28 24 0 36Q-28 24 -28 0V-24zM-12 0L-3 10L14 -10'),
]


# ───────────────────────────── the map ─────────────────────────────

def connections(c, mobile=False):
    """Every tool on the left, every project on the right, joined where one uses the other."""
    skip = {'petcommunity'}  # its stack is not listed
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

def recognition(c, mobile=False):
    title = 'Recognition. ' + ' '.join(f'{a}: {b}. {d}.' for a, b, d, _ in AWARDS)
    v = Canvas(480, 562, title) if mobile else Canvas(1000, 292, title)
    v.panel(c)
    for i, (kind, head, text, icon) in enumerate(AWARDS):
        if mobile:
            y = 24 + i * 182
            v.add(f'<path d="M28 {y + 166}H452" stroke="{c["line"]}"/>' if i < 2 else '', f'<g transform="translate(66 {y + 58}) scale(.9)"><circle r="56" fill="{c["deep"]}" opacity=".4"/><path d="{icon}" fill="none" stroke="{c["blue"]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/></g>')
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
        for name, draw in (('hero', hero), ('whoami', whoami), ('journey', journey), ('studio', studio), ('pipeline', pipeline), ('stack', stack), ('map', connections), ('recognition', recognition), ('closing', closing)):
            files[f'{name}.{theme}.svg'], files[f'{name}-mobile.{theme}.svg'] = draw(c), draw(c, True)
        for n, (heading, line) in enumerate(CHAPTERS, 1):
            files[f'chapter-{n}.{theme}.svg'], files[f'chapter-{n}-mobile.{theme}.svg'] = chapter(c, n, heading, line), chapter(c, n, heading, line, True)
        for slug in SYSTEMS:
            files[f'system-{slug}.{theme}.svg'], files[f'system-{slug}-mobile.{theme}.svg'] = system(c, slug), system(c, slug, True)
        files.update({f'product-{slug}.{theme}.svg': product(c, slug) for slug in SHIPPED})
        files.update({f'project-{slug}.{theme}.svg': card(c, slug) for slug in PROJECTS if slug not in SYSTEMS and slug not in SHIPPED})
    write(OUT, files)
    print(f'Drew {len(files)} panels.')


if __name__ == '__main__':
    main()
