#!/usr/bin/env python3
"""Draw the profile's panels, project cards and header network.

    python tools/profile_art.py      redraw every panel and project card
    activity(...)                    the live numbers panel (called by refresh_stats.py)

The network in the header is real: tools/train_network.py trains it, network.json holds
its weights, and every activation drawn comes from a forward pass.
Type is outlined from Geist and Geist Mono (SIL Open Font License 1.1).
"""
import json
import math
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


def activity(numbers, languages, mobile=False, theme='dark'):
    """numbers: [(value, label)] x4; languages: [(name, share)], shares summing to 1."""
    c = THEMES[theme]
    title = ', '.join(f'{v} {k}' for v, k in numbers) + '. Code by language: ' + ', '.join(f'{n} {100 * s:.1f}%' for n, s in languages) + '.'
    width, cols, m = (480, 2, 28) if mobile else (1000, 4, 46)
    v = Canvas(width, 376 if mobile else 240, title)
    v.panel(c)
    for i, (value, label) in enumerate(numbers):
        x, y = m + (i % cols) * (width - 2 * m) / cols, (74 if mobile else 82) + (i // cols) * 100
        v.text(x, y, value, 48, c['ink'], 'bold')
        v.text(x + 2, y + 27, label, 16, c['soft'])
    y = 262 if mobile else 160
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
        ly = y + 48 + row * 28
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


# ───────────────────────────── output ─────────────────────────────

def write(folder, files):
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')


def live(numbers, languages):
    return {f'activity{"-mobile" if m else ""}.{t}.svg': activity(numbers, languages, m, t) for t in THEMES for m in (False, True)}


def main():
    files = {}
    for theme, c in THEMES.items():
        for name, draw in (('hero', hero), ('journey', journey), ('stack', stack)):
            files[f'{name}.{theme}.svg'], files[f'{name}-mobile.{theme}.svg'] = draw(c), draw(c, True)
        files.update({f'project-{slug}.{theme}.svg': card(c, slug) for slug in PROJECTS})
    write(OUT, files)
    print(f'Drew {len(files)} panels.')


if __name__ == '__main__':
    main()
