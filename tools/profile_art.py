#!/usr/bin/env python3
"""Draw the profile's panels, project cards and header network.

    python tools/profile_art.py      redraw every panel and project card
    activity(...)                    the live numbers panel (called by refresh_stats.py)

The network in the header is real: tools/train_network.py trains it, network.json holds
its weights, and every activation drawn comes from a forward pass.
Type is outlined from Geist and Geist Mono (SIL Open Font License 1.1).
"""
import heapq
import base64
import json
import math
import random
import re
from html import escape
from pathlib import Path

import kolam

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets' / 'profile'
KIT = json.loads(Path(__file__).with_name('type.json').read_text(encoding='utf-8'))
NET = json.loads(Path(__file__).with_name('network.json').read_text(encoding='utf-8'))
LOGOS = json.loads(Path(__file__).with_name('logos.json').read_text(encoding='utf-8'))
NAME = json.loads(Path(__file__).with_name('diffusion.json').read_text(encoding='utf-8'))

THEMES = {
    'dark': dict(bg='#0B1018', panel='#111824', line='#243044', ink='#EEF3FB', soft='#9AA8BD', dim='#7F8DA5', blue='#6EA0FF', deep='#23427F', warm='#FFB454',
                 shades=['#6EA0FF', '#4672C9', '#33538F', '#2A3F67', '#223049']),
    'light': dict(bg='#FAFBFE', panel='#FFFFFF', line='#D5DDEA', ink='#121A28', soft='#516078', dim='#64728A', blue='#1F56E0', deep='#BFD0F7', warm='#B4560A',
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

    @classmethod
    def lines(cls, value, size, width, font='sans'):
        """Break text into lines, evening out short blocks so that no word is left alone."""
        def fill(limit):
            rows = ['']
            for word in value.split():
                longer = f'{rows[-1]} {word}'.strip()
                if rows[-1] and cls.measure(longer, size, font) > limit:
                    rows.append(word)
                else:
                    rows[-1] = longer
            return rows
        best = fill(width)
        if len(best) == 1:
            return best
        for step in range(1, 40):
            tighter = fill(width * (1 - step * .012))
            if len(tighter) != len(best) or len(best) > 3 and ' ' in best[-1]:
                break
            best = tighter
        return best

    def wrap(self, x, y, value, size, fill, width, leading, font='sans', anchor='start'):
        for line in self.lines(value, size, width, font):
            self.text(x, y, line, size, fill, font, anchor)
            y += leading
        return y

    def panel(self, c, radius=16):
        self.add(f'<rect x=".75" y=".75" width="{self.width - 1.5}" height="{self.height - 1.5}" rx="{radius}" fill="{c["bg"]}" stroke="{c["line"]}" stroke-width="1.5"/>')

    def render(self):
        defs = ''.join(f'<path id="{k}" d="{d}"/>' for k, d in sorted(self.used.items()))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" viewBox="0 0 {self.width} {self.height}" role="img" '
                f'aria-labelledby="t"><title id="t">{escape(self.title)}</title><style>{CSS}{self.css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
                f'<defs>{defs}</defs>{"".join(self.body)}</svg>\n')


# ───────────────────────────── the reel ─────────────────────────────

REEL = json.loads(Path(__file__).with_name('reel.json').read_text(encoding='utf-8'))
ACTS = [
    ('I train models', 'Computer vision, document understanding and graph models.', 'Neural networks'),
    ('that find a way out of a flood,', 'The shortest route that is still above water.', 'Route Resilience'),
    ('that spot disease in a leaf,', 'From one photo to a diagnosis and a treatment.', 'LeafCure'),
    ('and that read the paperwork.', 'Facts pulled out, checked and flagged for a person.', 'Claim_Ai'),
    ('I turn ideas into products', 'Web apps and ERP systems, designed to be used.', 'Vovalyx'),
    ('and I secure what I ship.', 'Scanned before release and monitored after it.', 'Security'),
]


def reel(c, mobile=False):
    """One swarm of points, six shapes. Each point keeps its identity and moves by optimal transport."""
    v = Canvas(480, 676, '') if mobile else Canvas(1000, 500, '')
    v.title = 'What I do, told by one swarm of points that changes shape. ' + ' '.join(f'{a} {b}' for a, b, _ in ACTS)
    v.panel(c)
    acts, hold = len(ACTS), 4.2
    total = acts * hold
    cx, cy, k = (240, 232, .96) if mobile else (724, 256, 1.08)
    v.add(f'<radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".24"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient><ellipse cx="{cx}" cy="{cy}" rx="{270 * k:.0f}" ry="{236 * k:.0f}" fill="url(#gl)"/>')
    r = random.Random(3)
    groups = [f'<g fill="{c["blue"]}">', f'<g fill="{c["warm"]}">']
    for n, spots in enumerate(REEL['points']):
        warm = n >= REEL['blue']
        at = ';'.join(f'--{"abcdef"[i]}:{x * k:.0f}px,{y * k:.0f}px' for i, (x, y) in enumerate(spots))
        size = r.choice((2, 2.3, 2.7, 3.1)) * (1.12 if warm else 1)
        groups[warm] += f'<circle class="q" r="{size:.1f}" opacity="{1 if warm else r.choice((.6, .8, 1))}" style="{at};animation-delay:{-r.random() * .62:.2f}s"/>'
    v.add(f'<g transform="translate({cx} {cy})">{groups[0]}</g>{groups[1]}</g></g>')
    # Hold each shape, then travel to the next one.
    step = 100 / acts
    frames = ''.join(f'{i * step:.2f}%,{(i + .73) * step:.2f}%{{transform:translate(var(--{"abcdef"[i]}))}}' for i in range(acts))
    m = 28 if mobile else 46
    bar, by = ((480 - 2 * m - 5 * 6) / acts, 26) if mobile else ((372 - 5 * 7) / acts, 60)
    for i in range(acts):
        x = m + i * (bar + (6 if mobile else 7))
        v.add(f'<rect x="{x:.1f}" y="{by}" width="{bar:.1f}" height="4" rx="2" fill="{c["line"]}"/><g transform="translate({x:.1f} {by})"><rect class="pg{i}" width="{bar:.1f}" height="4" rx="2" fill="{c["blue"]}"/></g>')
    for i, (head, line, tag) in enumerate(ACTS):
        v.add(f'<g class="ac" style="animation-delay:{i * hold - (total if i else 0) - hold * .13:.2f}s" opacity="{int(i == 0)}">')
        if mobile:
            v.text(m, 486, tag, 16, c['warm'], 'mono')
            y = v.wrap(m, 526, head, 34, c['ink'], 424, 40, 'bold')
            v.wrap(m, y - 4, line, 18, c['soft'], 424, 26)
        else:
            rows = len(v.lines(head, 46, 390, 'bold'))
            y = 262 - (rows - 1) * 27
            v.text(m, y - 58, tag, 16, c['warm'], 'mono')
            y = v.wrap(m, y, head, 46, c['ink'], 390, 54, 'bold')
            v.wrap(m, y - 6, line, 19.5, c['soft'], 360, 29)
        v.add('</g>')
    note = f'{len(REEL["points"])} points, moved by optimal transport'
    v.text(m, v.height - (26 if mobile else 44), note, 14, c['dim'], 'mono')
    v.css = (f'.q{{transform:translate(var(--a));animation:q {total:.1f}s cubic-bezier(.65,0,.2,1) infinite}}@keyframes q{{{frames}100%{{transform:translate(var(--a))}}}}'
             f'.ac{{animation:ac {total:.1f}s linear infinite}}@keyframes ac{{0%{{opacity:0;transform:translateY(12px)}}{step * .09:.2f}%,{step * .88:.2f}%{{opacity:1;transform:none}}{step * .97:.2f}%,100%{{opacity:0;transform:translateY(-8px)}}}}'
             + ''.join(f'.pg{i}{{animation:pg{i} {total:.1f}s linear infinite}}@keyframes pg{i}{{0%,{i * step:.2f}%{{transform:scaleX(0)}}{(i + 1) * step - .01:.2f}%,99.9%{{transform:scaleX(1)}}100%{{transform:scaleX(0)}}}}' for i in range(acts)))
    return v.render()


# ───────────────────────────── three doors ─────────────────────────────

DOORS = {
    'hiring': ('I’m hiring', 'The 30-second brief, then my CV', 'M-17-9H17V15H-17zM-7-9V-15H7V-9M-17 1H17'),
    'code': ('I write code', 'How the projects and this page work', 'M-8-12L-20 1L-8 14M8-12L20 1L8 14'),
    'build': ('I need something built', 'What I can make, and how to start', 'M0-17L16-8V10L0 19L-16 10V-8zM-16-8L0 1L16-8M0 1V19'),
}


def door(c, slug, mobile=False):
    """A door left ajar. The light falls across the text, and a click opens what is behind it."""
    head, line, icon = DOORS[slug]
    dark = c is THEMES['dark']
    v = Canvas(480, 156, '') if mobile else Canvas(1000, 196, '')
    v.title = f'{head}. {line}. Click to open.'
    W_, H_ = v.width, v.height
    v.panel(c)
    k, ox = (.8, 16) if mobile else (1, 48)
    tone = c['warm']
    v.add(f'<clipPath id="k"><rect x="2" y="2" width="{W_ - 4}" height="{H_ - 4}" rx="15"/></clipPath><linearGradient id="be"><stop stop-color="{tone}" stop-opacity="{.5 if dark else .38}"/><stop offset=".45" stop-color="{tone}" stop-opacity=".1"/><stop offset="1" stop-color="{tone}" stop-opacity="0"/></linearGradient>'
          f'<linearGradient id="in" x2="0" y2="1"><stop stop-color="{"#FFE2B0" if dark else "#FFD9A0"}"/><stop offset="1" stop-color="{tone}"/></linearGradient><g clip-path="url(#k)">')
    floor = 172 * k
    v.add(f'<path d="M0 {floor:.0f}H{W_}" stroke="{c["line"]}" stroke-width="1.5"/><g transform="translate({ox} 0) scale({k})">'
          f'<path class="be" d="M112 22L{560 if mobile else 900} -40V260L112 172z" fill="url(#be)"/><path class="be" d="M40 172H112L300 206H60z" fill="{tone}" opacity=".3"/>'
          f'<path d="M34 16H118V172H34z" fill="{c["line"]}"/><path d="M40 22H112V172H40z" fill="url(#in)"/><path transform="translate(76 104) scale(1.15)" d="{icon}" fill="none" stroke="{"#5A3206" if dark else "#6B2F00"}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>'
          f'<g class="lf"><path d="M40 22L-10 6V190L40 172z" fill="{c["panel"]}" stroke="{c["blue"]}" stroke-width="1.8" stroke-linejoin="round"/><path d="M31 35L0 26V88L31 90zM31 104L0 104V168L31 160z" fill="{c["blue"]}" opacity=".18" stroke="{c["blue"]}" stroke-width="1.2"/><circle cx="-3" cy="97" r="3.4" fill="{tone}"/></g>')
    r = random.Random(len(slug))
    for i in range(16):
        v.add(f'<circle class="du" style="animation-delay:{-r.random() * 7:.1f}s" cx="{r.uniform(118, 168):.0f}" cy="{r.uniform(40, 160):.0f}" r="{r.uniform(1, 2.2):.1f}" fill="{tone}"/>')
    v.add('</g></g>')
    v.css = ('.lf{transform-origin:40px 97px;animation:lf 5s ease-in-out infinite alternate}@keyframes lf{from{transform:scaleX(1)}to{transform:scaleX(.62)}}'
             '.be{animation:be 5s ease-in-out infinite alternate}@keyframes be{from{opacity:.55}to{opacity:1}}'
             '.du{animation:du 7s linear infinite}@keyframes du{0%{transform:translate(-4px,10px);opacity:0}40%{opacity:.8}100%{transform:translate(16px,-26px);opacity:0}}')
    if mobile:
        v.wrap(134, 62 if v.measure(head, 25, 'bold') > 290 else 74, head, 25, c['ink'], 290, 29, 'bold')
        y = 116 if v.measure(head, 25, 'bold') > 290 else 104
        v.text(134, y, line, 15.5, c['ink'])
        v.add(f'<path d="M446 24l7 7 7-7" fill="none" stroke="{c["blue"]}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>')
    else:
        v.text(236, 96, head, 36, c['ink'], 'bold')
        v.text(237, 128, line, 19, c['ink'])
        v.add(f'<rect x="828" y="76" width="126" height="44" rx="12" fill="{c["blue"]}"/><path d="M922 95l6 6 6-6" fill="none" stroke="{c["bg"]}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>')
        v.text(850, 104.5, 'Open it', 18, c['bg'], 'bold')
    return v.render()


def brief(c, mobile=False):
    """Behind the first door: a boarding pass."""
    v = Canvas(480, 800, '') if mobile else Canvas(1000, 486, '')
    fields = [('Passenger', 'Bhavish S'), ('Role', 'AI and software engineer'), ('Studying', 'B.E. Computer Science, 2023 to 2027'), ('Based in', 'Mysore, India'), ('Boarding', 'Open to roles and collaboration')]
    carry = [('AI', 'Route Resilience, LeafCure and Claim_Ai'), ('Software', 'ERP and web products with Vovalyx'), ('Security', 'Scans in the pipeline, SIEM and pentest tools')]
    v.title = 'A boarding pass from idea to production. ' + ' '.join(f'{a}: {b}.' for a, b in fields + carry)
    W_, H_, blue = v.width, v.height, c['blue']
    cut = 452 if mobile else 620
    v.panel(c)
    if mobile:
        v.add(f'<path d="M1 17A16 16 0 0 1 17 1H463A16 16 0 0 1 479 17V112H1z" fill="{blue}"/><path d="M20 {cut}H460" stroke="{c["line"]}" stroke-width="2.4" stroke-dasharray="2 9" stroke-linecap="round"/>')
    else:
        v.add(f'<path d="M1 17A16 16 0 0 1 17 1H983A16 16 0 0 1 999 17V104H1z" fill="{blue}"/><path d="M{cut} 122V{H_ - 18}" stroke="{c["line"]}" stroke-width="2.4" stroke-dasharray="2 9" stroke-linecap="round"/>')
    m, y = (28, 70) if mobile else (46, 66)
    size = 28 if mobile else 36
    v.text(m, y, 'Idea', size, c['bg'], 'bold')
    a, end = m + v.measure('Idea', size, 'bold') + 18, (W_ - m) if mobile else 560
    b = end - v.measure('Production', size, 'bold') - 18
    v.add(f'<path d="M{a:.0f} {y - 10}H{b:.0f}" stroke="{c["bg"]}" stroke-width="2.4" stroke-dasharray="1 8" stroke-linecap="round"/><g class="pl"><path transform="translate({a:.0f} {y - 10})" d="M-9-8L13 0L-9 8L-4 0z" fill="{c["bg"]}"/></g>')
    v.text(end, y, 'Production', size, c['bg'], 'bold', 'end')
    if not mobile:
        v.text(W_ - m, y - 3, 'The 30-second brief', 18, c['bg'], 'bold', 'end')
    y = 146 if mobile else 142
    for i, (label, value) in enumerate(fields):
        v.text(m, y, label, 14.5, c['warm'])
        v.text(m, y + 25, value, 21 if mobile else 23, c['ink'], 'bold')
        y += 61 if mobile else 66
    x, y = (28, cut + 44) if mobile else (cut + 36, 142)
    v.text(x, y, 'What I bring on board', 14.5, c['warm'])
    y += 32
    for label, value in carry:
        v.text(x, y, label, 21, c['ink'], 'bold')
        y = v.wrap(x, y + 24, value, 16.5, c['soft'], 420 if mobile else 300, 23) + 18
    r, bx, by = random.Random(11), x, H_ - (56 if mobile else 62)  # a decorative code
    while bx < x + (200 if mobile else 298):
        w = r.choice((2, 2, 3, 5))
        v.add(f'<path d="M{bx} {by}h{w}v30h-{w}z" fill="{c["ink"]}" opacity=".75"/>')
        bx += w + r.choice((2, 3, 4))
    v.css = f'.pl{{animation:pl 5s ease-in-out infinite}}@keyframes pl{{0%,8%{{transform:none}}80%,100%{{transform:translateX({b - a - 6:.0f}px)}}}}'
    return v.render()


def blueprint(c, mobile=False):
    """Behind the second door: how the page is made."""
    v = Canvas(480, 700, '') if mobile else Canvas(1000, 430, '')
    steps = [('GitHub API', 'Contributions, languages', 'every 6 hours'), ('Python', 'Standard library only', 'profile_art.py'), ('SVG', 'Type drawn as outlines', 'CSS motion'), ('README', 'Dark, light and phone', 'no scripts')]
    maths = [('Diffusion', 'the closing'), ('Neural network', 'chapter 1'), ('Optimal transport', 'the six shapes')]
    v.title = 'How this page is made. ' + ' Then '.join(f'{a}: {b.lower()}, {d}.' for a, b, d in steps) + ' Worked out ahead with numpy and scipy: ' + ', '.join(f'{a} for {b}' for a, b in maths) + '.'
    v.panel(c)
    W_, H_, blue = v.width, v.height, c['blue']
    v.add(f'<path d="{"".join(f"M{x} 2V{H_ - 2}" for x in range(20, W_, 20))}{"".join(f"M2 {y}H{W_ - 2}" for y in range(20, H_, 20))}" stroke="{blue}" stroke-width=".7" opacity=".13"/>')
    m = 28 if mobile else 46
    v.text(m, 56 if mobile else 64, 'How this page is made', 26 if mobile else 30, c['ink'], 'bold')
    v.text(m + 1, 82 if mobile else 92, 'It draws itself, then redraws itself', 17, c['soft'])
    def box(x, y, w, h, tone):
        v.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{c["bg"]}" stroke="{tone}" stroke-width="1.8"/>' + ''.join(f'<path d="M{a - 5} {b}h10M{a} {b - 5}v10" stroke="{tone}" stroke-width="1.2"/>' for a in (x, x + w) for b in (y, y + h)))
    for i, (head, a, b) in enumerate(steps):
        x, y, w = (28, 116 + i * 94, 424) if mobile else (46 + i * 236, 130, 200)
        h = 70 if mobile else 116
        if i:
            d = f'M{240} {y - 24}V{y}' if mobile else f'M{x - 36} {y + 58}H{x}'
            v.add(f'<path d="{d}" stroke="{blue}" stroke-width="2" opacity=".5"/><path class="fl" style="animation-delay:{i * .3:.1f}s" d="{d}" pathLength="100" stroke="{c["warm"]}" stroke-width="5" stroke-linecap="round"/>')
        box(x, y, w, h, blue)
        v.text(x + 18, y + (30 if mobile else 38), head, 21, c['ink'], 'bold')
        v.text(x + 18, y + (54 if mobile else 66), a, 15, c['soft'])
        v.text(*((x + w - 18, y + 30) if mobile else (x + 18, y + 94)), b, 13, blue, 'mono', 'end' if mobile else 'start')
    y = 516 if mobile else 302
    v.text(m, y, 'Worked out ahead of time, with numpy and scipy', 15.5, c['warm'])
    for i, (a, b) in enumerate(maths):
        x, yy, w = (28, y + 18 + i * 50, 424) if mobile else (46 + i * 308, y + 20, 292)
        box(x, yy, w, 38 if mobile else 64, c['warm'])
        v.text(x + 18, yy + (25 if mobile else 28), a, 17.5, c['ink'], 'bold')
        v.text(*((x + w - 18, yy + 25) if mobile else (x + 18, yy + 50)), b, 15, c['soft'], 'sans', 'end' if mobile else 'start')
    v.css = '.fl{stroke-dasharray:0 200;animation:fl 1.5s linear infinite}@keyframes fl{to{stroke-dashoffset:-100}}'
    return v.render()


def start(c, mobile=False):
    """Behind the third door: a path from problem to product."""
    v = Canvas(480, 600, '') if mobile else Canvas(1000, 400, '')
    steps = [('Tell me the problem', 'Who has it, and what it costs them today.'), ('Agree on the first version', 'The smallest thing that is already useful.'), ('Watch it being built', 'Working software early, scanned as it grows.'), ('Put it to work', 'Launched, monitored and improved with use.')]
    v.title = 'How to start. ' + ' '.join(f'{i}. {a}: {b}' for i, (a, b) in enumerate(steps, 1))
    v.panel(c)
    m = 28 if mobile else 46
    v.text(m, 60 if mobile else 70, 'From a problem to a product', 26 if mobile else 30, c['ink'], 'bold')
    v.text(m + 1, 86 if mobile else 98, 'Web apps, ERP systems, mobile apps and automation', 17 if mobile else 18, c['soft'])
    at = [(58, 152 + i * 124) for i in range(4)] if mobile else [(82 + i * 236, 244 - i * 26) for i in range(4)]
    curve = f'M{at[0][0]} {at[0][1]}' + ''.join(f'C{(a[0] + b[0]) / 2} {a[1]} {(a[0] + b[0]) / 2} {b[1]} {b[0]} {b[1]}' if not mobile else f'L{b[0]} {b[1]}' for a, b in zip(at, at[1:]))
    v.add(f'<path d="{curve}" fill="none" stroke="{c["line"]}" stroke-width="5" stroke-linecap="round"/><path class="go" d="{curve}" pathLength="100" fill="none" stroke="{c["blue"]}" stroke-width="5" stroke-linecap="round"/>')
    for i, ((x, y), (head, text)) in enumerate(zip(at, steps)):
        last = i == 3
        tone = c['warm'] if last else c['blue']
        v.add(f'<circle class="p" cx="{x}" cy="{y}" r="34" fill="{tone}" opacity=".16"/><circle cx="{x}" cy="{y}" r="25" fill="{tone if last else c["bg"]}" stroke="{tone}" stroke-width="3"/>')
        v.text(x, y + 8.5, str(i + 1), 24, c['bg'] if last else tone, 'bold', 'middle')
        tx, ty = (x + 50, y - 6) if mobile else (x - 34, y + 66)
        yy = v.wrap(tx, ty, head, 20 if mobile else 19, c['ink'], 340 if mobile else 200, 24, 'bold')
        v.wrap(tx, yy + 1, text, 16, c['soft'], 340 if mobile else 196, 22)
    v.css = '.go{stroke-dasharray:100 100;stroke-dashoffset:100;animation:go 6s ease-in-out infinite}@keyframes go{0%{stroke-dashoffset:100}70%,100%{stroke-dashoffset:0}}'
    return v.render()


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

# Three hues that stay apart for every common kind of colour blindness, checked pair by pair against each panel.
# No fourth hue passes with them, so the remaining languages share a neutral "Other".
SERIES = {'dark': ('#4A7FE8', '#D9771E', '#1E9E8F'), 'light': ('#1F56E0', '#C2570C', '#00907F')}
SLOTS = {'TypeScript': 0, 'JavaScript': 1, 'Python': 2}


def language_colours(names, theme):
    """A language keeps its colour when its rank changes; a newcomer takes a free one."""
    free = [k for k in range(3) if k not in {SLOTS.get(n) for n in names}]
    return [THEMES[theme]['dim'] if n == 'Other' else SERIES[theme][SLOTS[n] if n in SLOTS else free.pop(0)] for n in names]


def column(x, base, w, h, fill, extra=''):
    """A bar that is square on the baseline and rounded at its data end."""
    r = min(4, w / 2, h)
    return f'<path d="M{x:.1f} {base}v{r - h:.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}h{w - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}V{base}z" fill="{fill}"{extra}/>'


def activity(numbers, languages, weeks, mobile=False, theme='dark'):
    """numbers: [(value, label)] x4; languages: [(name, share)] summing to 1; weeks: [(first day, contributions)]."""
    c = THEMES[theme]
    top3 = [pair for pair in languages if pair[0] != 'Other'][:3]
    rest = 1 - sum(share for _, share in top3)
    languages = top3 + ([('Other', rest)] if top3 and rest > .0005 else [])
    title = (', '.join(f'{v} {k}' for v, k in numbers) + f'. Weekly contributions peak at {max(n for _, n in weeks)}. Code by language: '
             + ', '.join(f'{n} {100 * s:.1f}%' for n, s in languages) + '.')
    width, cols, m = (480, 2, 28) if mobile else (1000, 4, 46)
    v = Canvas(width, 640 if mobile else 506, title)
    v.panel(c)
    for i, (value, label) in enumerate(numbers):
        x, y = m + (i % cols) * (width - 2 * m) / cols, (74 if mobile else 82) + (i // cols) * 100
        v.text(x, y, value, 48, c['ink'], 'bold')
        v.text(x + 2, y + 27, label, 16, c['soft'])
    # Weekly contributions, one column per week, because nothing is known between two weekly totals.
    top, tall = (308, 138) if mobile else (206, 138)
    base, peak = top + tall, max(1, max(n for _, n in weeks))
    v.text(m, top - 46, 'Contributions per week', 16, c['ink'], 'bold')
    left = m + (34 if mobile else 42)
    slot = (width - m - left) / len(weeks)
    bar = slot - (2 if mobile else 4)
    X = lambda i: left + i * slot
    Y = lambda n: base - tall * n / peak
    tick = next(t for t in (5, 10, 20, 50, 100, 200, 500, 1000, 10 ** 6) if peak / t <= 3.5)
    for n in range(0, peak + 1, tick):
        v.add(f'<path d="M{left} {Y(n):.1f}H{width - m}" stroke="{c["line"]}" stroke-width="1"/>')
        v.text(left - 10, Y(n) + 4.5, str(n), 12.5, c['soft'], 'mono', 'end')
    k = max(range(len(weeks)), key=lambda i: weeks[i][1])
    for i, (_, n) in enumerate(weeks):
        if n:
            now = i == len(weeks) - 1
            v.add(column(X(i), base, bar, max(2, tall * n / peak), c['warm'] if i == k else c['blue'], ' opacity=".5"' if now and i != k else ''))
    # A light travels along the year. It is clipped to the columns, so no height ever changes.
    v.add('<clipPath id="wk">' + ''.join(column(X(i), base, bar, max(2, tall * n / peak), '#fff') for i, (_, n) in enumerate(weeks) if n) + '</clipPath>'
          f'<linearGradient id="li"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
          f'<g clip-path="url(#wk)"><rect class="li" x="{left - 130}" y="{top}" width="130" height="{tall}" fill="url(#li)"/></g>')
    v.css += f'.li{{animation:li 7s ease-in-out infinite}}@keyframes li{{0%,10%{{transform:none}}80%,100%{{transform:translateX({width - m - left + 140:.0f}px)}}}}'
    note = f'{weeks[k][1]} in the week of {weeks[k][0].day} {weeks[k][0]:%B}'
    px, half = X(k) + bar / 2, v.measure(note, 14.5) / 2
    v.text(min(max(px, left + half), width - m - half), Y(weeks[k][1]) - 10, note, 14.5, c['ink'], 'sans', 'middle')
    if k != len(weeks) - 1 and weeks[-1][1]:
        v.text(width - m, top - 46, 'This week so far', 14, c['soft'], 'sans', 'end')
        v.add(f'<rect x="{width - m - v.measure("This week so far", 14) - 18:.1f}" y="{top - 57}" width="11" height="11" rx="2.5" fill="{c["blue"]}" opacity=".5"/>')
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
    tones = language_colours([n for n, _ in languages], theme)
    for i, (_, share) in enumerate(languages):
        v.add(f'<rect x="{x:.1f}" y="{y}" width="{span * share:.1f}" height="14" rx="3" fill="{tones[i]}"/>')
        x += span * share + 4
    x, row = m, 0
    for i, (name, share) in enumerate(languages):
        label = f'{name} {100 * share:.1f}%'
        w = v.measure(label, 15.5) + 20
        if x + w > width - m:
            x, row = m, row + 1
        ly = y + 44 + row * 28
        v.add(f'<rect x="{x:.1f}" y="{ly - 11}" width="11" height="11" rx="2.5" fill="{tones[i]}"/>')
        v.text(x + 20, ly, label, 15.5, c['soft'])
        x += w + 28
    return v.render()


# ───────────────────────────── the year ring ─────────────────────────────

def year_ring(days, mobile=False, theme='dark'):
    """One bar per day around a circle. days: [(date, contributions)], oldest first."""
    c = THEMES[theme]
    total, peak = sum(n for _, n in days), max(1, max(n for _, n in days))
    best = max(days, key=lambda d: d[1])
    months = {}
    for d, n in days:
        months[d.year, d.month] = months.get((d.year, d.month), 0) + n
    month = max(months, key=months.get)
    names = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
    week = [sum(n for d, n in days if d.weekday() == k) for k in range(7)]
    top = week.index(max(week))
    facts = [(str(best[1]), f'on the busiest day, {best[0].day} {best[0]:%B}'), (str(months[month]), f'in the busiest month, {next(d for d, _ in days if (d.year, d.month) == month):%B}'), (f'{100 * week[top] / max(1, total):.0f}%', f'of it lands on a {("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")[top]}')]
    title = f'A year as a ring, one bar per day. {total:,} contributions. ' + ' '.join(f'{a} {b}.' for a, b in facts)
    v = Canvas(480, 952, title) if mobile else Canvas(1000, 600, title)
    v.panel(c)
    cx, cy, inner, reach = (240, 246, 104, 92) if mobile else (306, 300, 134, 122)
    v.add(f'<radialGradient id="gl"><stop offset=".3" stop-color="{c["blue"]}" stop-opacity=".22"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient><circle cx="{cx}" cy="{cy}" r="{inner + reach + 26}" fill="url(#gl)"/>')
    for f in (1 / 3, 2 / 3, 1):
        v.add(f'<circle cx="{cx}" cy="{cy}" r="{inner + reach * f:.0f}" fill="none" stroke="{c["line"]}" stroke-width="1" opacity=".7"/>')
    sweep = 354  # a small gap marks where the year starts and ends
    angle = lambda i: math.radians(-90 + 3 + sweep * i / max(1, len(days) - 1))
    at = lambda a, r: f'{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}'
    bands, idle, hot = [''] * 4, '', ''
    for i, (day, n) in enumerate(days):
        a = angle(i)
        if not n:
            idle += f'M{at(a, inner)}L{at(a, inner + 3)}'
            continue
        f = math.sqrt(n / peak)
        bar = f'M{at(a, inner)}L{at(a, inner + 5 + (reach - 5) * f)}'
        if day == best[0]:
            hot += bar
        else:
            bands[min(3, int(f * 4))] += bar
    width = 3 if not mobile else 2.4
    v.add(f'<path d="{idle}" stroke="{c["dim"]}" stroke-width="1.6" opacity=".6"/>')
    for k, d in enumerate(bands):
        if d:
            v.add(f'<path class="b" style="animation-delay:{k * .18:.2f}s" d="{d}" stroke="{c["blue"]}" stroke-width="{width}" stroke-linecap="round" opacity="{.55 + k * .15:.2f}"/>')
    v.add(f'<path class="b" style="animation-delay:.8s" d="{hot}" stroke="{c["warm"]}" stroke-width="{width + .6}" stroke-linecap="round"/>')
    last = None
    for i, (day, _) in enumerate(days):
        if day.month != last and day.day == 1:
            a = angle(i)
            x, y = cx + (inner + reach + (17 if not mobile else 14)) * math.cos(a), cy + (inner + reach + (17 if not mobile else 14)) * math.sin(a)
            v.text(x, y + 5, f'{day:%b}', 13.5 if not mobile else 12.5, c['soft'], 'mono', 'middle')
        last = day.month
    hand = inner + reach
    v.add(f'<g class="ha" style="transform-origin:{cx}px {cy}px"><path d="M{cx} {cy}m0 {-inner + 6}V{cy - hand}" stroke="{c["ink"]}" stroke-width="1.4" opacity=".7"/><circle cx="{cx}" cy="{cy - hand}" r="3.4" fill="{c["ink"]}"/></g>')
    v.text(cx, cy + 8, f'{total:,}', 50 if not mobile else 42, c['ink'], 'bold', 'middle')
    v.text(cx, cy + 34, 'contributions', 16 if not mobile else 14.5, c['soft'], 'sans', 'middle')
    x, y, w = (28, 530, 424) if mobile else (640, 96, 314)
    v.text(x, y, 'One bar for every day', 23 if mobile else 27, c['ink'], 'bold')
    y += 26
    for value, label in facts:
        y += 44
        v.text(x, y, value, 36, c['ink'], 'bold')
        v.text(x + 92, y - 3, label, 16.5, c['soft'])
        y += 8
    y += 48
    v.text(x, y, 'By day of the week', 16, c['ink'], 'bold')
    y += 114
    step, tall, bar = w / 7, 74, 24
    for k, n in enumerate(week):
        h = max(2, tall * n / max(1, max(week)))
        at_x = x + k * step
        v.add(column(at_x, y, bar, h, c['warm'] if k == top else c['blue']))
        if k == top:
            v.text(at_x + bar / 2, y - h - 8, str(n), 14.5, c['ink'], 'bold', 'middle')
        v.text(at_x + bar / 2, y + 20, names[k], 13, c['soft'], 'mono', 'middle')
    v.add(f'<path d="M{x} {y}H{x + 6 * step + bar:.1f}" stroke="{c["line"]}" stroke-width="1"/>')
    v.text(x, y + 52, 'On the ring, length is the square root of the count.', 14, c['soft'])
    v.css = '.ha{animation:ha 24s linear infinite}@keyframes ha{to{transform:rotate(360deg)}}.b{animation:b 4s ease-in-out infinite alternate}@keyframes b{from{opacity:.4}}'
    return v.render()


# ───────────────────────────── links ─────────────────────────────

LINKS = {
    'portfolio': ('Portfolio', 'M-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M-9 0H9M0-9Q-8 0 0 9Q8 0 0-9'),
    'resume': ('Résumé', 'M-7-9H3L7-5V9H-7zM-3-1H3M-3 4H3'),
    'linkedin': ('LinkedIn', 'M-8-2V8M-8-7.5V-7M-2 8V-2M-2 2Q0-3 4-2Q8-1 8 3V8'),
    'email': ('Email', 'M-9-6H9V7H-9zM-9-6L0 2L9-6'),
    'vovalyx': ('Vovalyx', 'M-9-7L0 8L9-7M-3-7L0-2L3-7'),
}


def link(c, slug):
    label, icon = LINKS[slug]
    first = slug == 'portfolio'
    label = label.replace('é', 'e')  # accents are drawn by hand below
    v = Canvas(160, 48, LINKS[slug][0])
    ink = c['bg'] if first else c['ink']
    v.add(f'<rect x="1" y="1" width="158" height="46" rx="11" fill="{c["blue"] if first else c["bg"]}" stroke="{c["blue"] if first else c["line"]}" stroke-width="1.6"/>')
    w = v.measure(label, 17, 'bold')
    x = 80 - (w + 28) / 2
    v.add(f'<g transform="translate({x + 9:.1f} 24)" fill="none" stroke="{ink if first else c["blue"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="{icon}"/></g>')
    v.text(x + 28, 30, label, 17, ink, 'bold')
    if slug == 'resume':
        for n in (1, 5):
            ex = x + 28 + v.measure(label[:n], 17, 'bold') + v.measure('e', 17, 'bold') / 2
            v.add(f'<path d="M{ex - .6:.1f} 18.6l3.2-3.6" stroke="{ink}" stroke-width="2" stroke-linecap="round"/>')
    return v.render()


# ───────────────────────────── the climb ─────────────────────────────

STEPS = [
    ('2022', 'First commit', 'Linux, Python automation and networking'),
    ('2023', 'Computer Science', 'B.E. at Maharaja Institute of Technology, Mysore'),
    ('2024', 'Security practice', 'SOC work, penetration testing, reverse engineering'),
    ('2025', 'Vovalyx', 'CFO, CRO and Security Lead. ERP and SaaS in production'),
    ('2026', 'Recognised', 'Google certified. Commended by the Principal of MIT Mysore'),
]


def journey(c, mobile=False):
    """Five years as five towers, each taller than the last. Height is for effect, not a measurement."""
    v = Canvas(480, 900, 'Timeline. ' + ' '.join(f'{y}: {a}. {b}.' for y, a, b in STEPS)) if mobile else Canvas(1000, 578, 'Timeline. ' + ' '.join(f'{y}: {a}. {b}.' for y, a, b in STEPS))
    v.panel(c)
    r = random.Random(5)
    base, gap, x0, hw, hh = (392, 88, 64, 40, 21) if mobile else (400, 186, 128, 74, 38)
    heights = [34, 78, 130, 196, 280] if not mobile else [30, 76, 128, 190, 262]
    v.add(f'<radialGradient id="gl"><stop stop-color="{c["warm"]}" stop-opacity=".2"/><stop offset="1" stop-color="{c["warm"]}" stop-opacity="0"/></radialGradient><circle cx="{x0 + 4 * gap}" cy="{base - heights[4]}" r="{hw * 2.1:.0f}" fill="url(#gl)"/>'
          f'<linearGradient id="fl" x2="0" y2="1"><stop stop-color="{c["blue"]}" stop-opacity=".5"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity=".04"/></linearGradient><linearGradient id="fr" x2="0" y2="1"><stop stop-color="{c["blue"]}" stop-opacity=".26"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity=".02"/></linearGradient>'
          f'<linearGradient id="wl" x2="0" y2="1"><stop stop-color="{c["warm"]}" stop-opacity=".6"/><stop offset="1" stop-color="{c["warm"]}" stop-opacity=".04"/></linearGradient><linearGradient id="wr" x2="0" y2="1"><stop stop-color="{c["warm"]}" stop-opacity=".32"/><stop offset="1" stop-color="{c["warm"]}" stop-opacity=".02"/></linearGradient>')
    tops = []
    for i, h in enumerate(heights):
        x, y, last = x0 + i * gap, base - h, i == 4
        tone, L, R = (c['warm'], 'wl', 'wr') if last else (c['blue'], 'fl', 'fr')
        v.add(f'<path d="M{x - hw} {y}L{x} {y + hh}V{base + hh}L{x - hw} {base}z" fill="url(#{L})" stroke="{tone}" stroke-width="1.2" stroke-opacity=".6"/><path d="M{x + hw} {y}L{x} {y + hh}V{base + hh}L{x + hw} {base}z" fill="url(#{R})" stroke="{tone}" stroke-width="1.2" stroke-opacity=".6"/>')
        # Lit windows, more of them each year.
        cells = ''
        for row in range(int((h - 10) // 15)):
            for col in range(4):
                for side in (-1, 1):
                    if r.random() < .3 + i * .09:
                        a, b = hw * (col + .28) / 4, hw * (col + .74) / 4
                        ya = y + hh - a * hh / hw + 14 + row * 15
                        yb = y + hh - b * hh / hw + 14 + row * 15
                        cells += f'M{x + side * a:.1f} {ya:.1f}L{x + side * b:.1f} {yb:.1f}v6L{x + side * a:.1f} {ya + 6:.1f}z'
        v.add(f'<path d="{cells}" fill="{tone}" opacity=".7"/>')
        v.add(f'<path d="M{x} {y - hh}L{x + hw} {y}L{x} {y + hh}L{x - hw} {y}z" fill="{c["bg"]}" stroke="{tone}" stroke-width="2" stroke-linejoin="round"/><path class="p" style="animation-delay:{i * .35:.2f}s" d="M{x} {y - hh * .55:.0f}L{x + hw * .55:.0f} {y}L{x} {y + hh * .55:.0f}L{x - hw * .55:.0f} {y}z" fill="{tone}" opacity="{.9 if last else .55}"/>')
        tops.append((x, y))
    d = f'M{tops[0][0]} {tops[0][1] - 4}' + ''.join(f'C{(a[0] + b[0]) / 2:.0f} {a[1] - 40} {(a[0] + b[0]) / 2:.0f} {b[1] - 58} {b[0]} {b[1] - 4}' for a, b in zip(tops, tops[1:]))
    v.add(f'<path d="{d}" fill="none" stroke="{c["ink"]}" stroke-width="1.6" stroke-dasharray="2 7" stroke-linecap="round" opacity=".7"/><path class="go" d="{d}" fill="none" pathLength="100" stroke="{c["ink"]}" stroke-width="9" stroke-linecap="round"/>')
    fx, fy = tops[4]
    v.add(f'<path d="M{fx} {fy}V{fy - 62}" stroke="{c["warm"]}" stroke-width="3" stroke-linecap="round"/><path d="M{fx} {fy - 62}q14-8 26 0t24 0v24q-12 8-24 0t-26 0z" fill="{c["warm"]}"/>')
    v.css = '.go{stroke-dasharray:0 200;opacity:0;animation:go 6s cubic-bezier(.5,0,.3,1) infinite}@keyframes go{0%{stroke-dashoffset:0;opacity:0}8%{opacity:1}80%{stroke-dashoffset:-99.5;opacity:1}92%,100%{stroke-dashoffset:-99.5;opacity:0}}'
    if not mobile:
        v.text(46, 72, 'Every year, one level up', 30, c['ink'], 'bold')
        v.text(47, 100, 'What each one added, 2022 to 2026', 18, c['soft'])
    for i, (year, head, text) in enumerate(STEPS):
        tone = c['warm'] if i == 4 else c['blue']
        if mobile:
            y = 474 + i * 84
            v.text(x0 + i * gap, base + hh + 24, year, 14, tone, 'mono', 'middle')
            v.text(28, y + 6, year, 17, tone, 'mono')
            v.text(92, y + 7, head, 20, c['ink'], 'bold')
            v.wrap(92, y + 31, text, 15.5, c['soft'], 364, 20)
        else:
            x = x0 + i * gap - hw
            v.text(x, 466, year, 16, tone, 'mono')
            v.text(x, 491, head, min(18.5, 18.5 * 166 / v.measure(head, 18.5, 'bold')), c['ink'], 'bold')
            v.wrap(x, 513, text, 13.5, c['soft'], 168, 17)
    return v.render()


PROJECTS = {
    'route': ('Route Resilience', 'Geospatial AI', 'Models which roads a flood will cut, then finds the evacuation routes that survive.', 'Python, GeoPandas, NetworkX',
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


# ───────────────────────────── workshop projects ─────────────────────────────

def scene(v, c, slug):
    """A 480 x 176 picture of what each project does."""
    r, blue, warm, line, soft = random.Random(len(slug) * 7), c['blue'], c['warm'], c['line'], c['soft']
    if slug == 'liltwise':  # words on the left become sound on the right
        for i in range(6):
            v.add(f'<path d="M30 {44 + i * 18}h{(92, 70, 104, 58, 88, 46)[i]}" stroke="{warm if i == 2 else soft}" stroke-width="6" stroke-linecap="round" opacity="{1 if i == 2 else .55}"/>')
        for i in range(38):
            t = i / 37
            h = 8 + 62 * math.sin(math.pi * t) ** .8 * abs(math.sin(i * .9) * .6 + math.sin(i * .37) * .5)
            v.add(f'<path class="eq" style="animation-delay:{-(i * 7 % 11) * .13:.2f}s;transform-origin:0 88px" d="M{160 + i * 7.9:.0f} {88 - h:.0f}V{88 + h:.0f}" stroke="{blue}" stroke-width="4" stroke-linecap="round" opacity="{.45 + .55 * math.sin(math.pi * t):.2f}"/>')
        return '.eq{animation:eq 1.1s ease-in-out infinite alternate}@keyframes eq{from{transform:scaleY(.35)}}'
    if slug == 'inklly':  # Markdown in, page out
        v.add(f'<rect x="26" y="22" width="196" height="154" rx="9" fill="{c["bg"]}" stroke="{line}" stroke-width="1.5"/>')
        for i, (t, tone) in enumerate((('# Ship notes', warm), ('Fast by **default**.', c['ink']), ('- Markdown first', soft), ('- Static output', soft), ('```ts', blue), ('publish(post)', blue))):
            v.text(40, 48 + i * 21, t.replace('`', '\u2019').replace('\u2019\u2019\u2019', '-- '), 13, tone, 'mono')
        v.add(f'<g class="up"><rect x="252" y="16" width="202" height="166" rx="9" fill="{c["ink"] if c["bg"] == "#0B1018" else "#fff"}" stroke="{blue}" stroke-width="1.6"/>')
        v.text(270, 50, 'Ship notes', 23, '#121A28', 'bold')
        v.text(270, 76, 'Fast by default.', 14.5, '#3A475C')
        for i in range(2):
            v.add(f'<circle cx="274" cy="{94 + i * 20}" r="2.6" fill="#1F56E0"/>')
            v.text(284, 99 + i * 20, ('Markdown first', 'Static output')[i], 13.5, '#516078')
        v.add('<rect x="270" y="130" width="166" height="32" rx="6" fill="#121A28"/>')
        v.text(282, 151, 'publish(post)', 13, '#6EA0FF', 'mono')
        v.add(f'</g><path class="f" d="M224 100h26" stroke="{blue}" stroke-width="3"/>')
        return '.up{animation:up 4s ease-in-out infinite alternate}@keyframes up{to{transform:translateY(-5px)}}'
    if slug == 'budget':  # income splits into envelopes
        shares, y0, y1 = [('needs', .5), ('savings', .2), ('goals', .3)], 34, 20
        for i, (label, share) in enumerate(shares):
            h, tone = 108 * share, (blue, warm, blue)[i]
            v.add(f'<path d="M66 {y0:.0f}C200 {y0:.0f} 200 {y1:.0f} 330 {y1:.0f}V{y1 + h:.0f}C200 {y1 + h:.0f} 200 {y0 + h:.0f} 66 {y0 + h:.0f}z" fill="{tone}" opacity="{(.5, .75, .28)[i]}"/><path class="f" d="M66 {y0 + h / 2:.0f}C200 {y0 + h / 2:.0f} 200 {y1 + h / 2:.0f} 330 {y1 + h / 2:.0f}" fill="none" stroke="{c["ink"]}" stroke-width="1.6" opacity=".7"/><rect x="330" y="{y1:.0f}" width="9" height="{h:.0f}" rx="3" fill="{tone}"/>')
            v.text(352, y1 + h / 2 + 5, label, 16, c['ink'], 'bold')
            y0, y1 = y0 + h, y1 + h + 16
        v.add(f'<rect x="56" y="34" width="10" height="108" rx="3" fill="{c["ink"]}"/>')
        v.text(26, 28, 'income', 15, soft)
        return ''
    if slug == 'paws':  # a week of appointments
        for i, day in enumerate(('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat')):
            x = 28 + i * 72
            v.text(x + 31, 28, day, 13, soft, 'mono', 'middle')
            v.add(f'<rect x="{x}" y="38" width="62" height="126" rx="7" fill="{c["bg"]}" stroke="{line}" stroke-width="1.3"/>')
            y = 44
            while y < 142:
                h = r.choice((16, 24, 34))
                h = min(h, 158 - y)
                if r.random() < .74:
                    hot = i == 3 and y > 80
                    v.add(f'<rect {"class=" + chr(34) + "p" + chr(34) if hot else ""} x="{x + 5}" y="{y}" width="52" height="{h}" rx="4" fill="{warm if hot else blue}" opacity="{1 if hot else r.uniform(.35, .85):.2f}"/>')
                y += h + 5
        return ''
    if slug == 'siem':  # an event stream crosses its threshold
        pts = [(24 + i * 7.35, 132 - (r.uniform(4, 26) if not 36 <= i <= 43 else (34, 62, 92, 104, 96, 70, 40, 24)[i - 36])) for i in range(60)]
        d = 'M' + 'L'.join(f'{x:.0f} {y:.0f}' for x, y in pts)
        v.add(f'<path d="{d}L458 150H24z" fill="{blue}" opacity=".16"/><path d="{d}" fill="none" stroke="{blue}" stroke-width="2.2" stroke-linejoin="round"/><path d="M24 76H458" stroke="{warm}" stroke-width="1.6" stroke-dasharray="6 6"/>'
              f'<rect class="p" x="284" y="20" width="60" height="130" rx="6" fill="{warm}" opacity=".18"/><path d="M{"L".join(f"{x:.0f} {y:.0f}" for x, y in pts[36:44])}" fill="none" stroke="{warm}" stroke-width="3" stroke-linejoin="round"/><circle cx="{pts[39][0]:.0f}" cy="{pts[39][1]:.0f}" r="5" fill="{c["bg"]}" stroke="{warm}" stroke-width="3"/>')
        v.text(26, 68, 'alert threshold', 13.5, warm, 'mono')
        v.text(356, 40, 'triage', 15, warm, 'bold')
        return ''
    # pentest: a port sweep, with what answered lit up
    found = {(3, 1): '22', (9, 2): '80', (13, 4): '443', (18, 1): '8080'}
    for i in range(22):
        for j in range(6):
            hot = (i, j) in found
            v.add(f'<rect class="sw" style="animation-delay:{i * .11 + j * .02:.2f}s" x="{26 + i * 19.6:.1f}" y="{24 + j * 22}" width="15" height="15" rx="3.5" fill="{warm if hot else blue}" opacity="{1 if hot else .26}"/>')
    for (i, j), port in found.items():
        x, y = 26 + i * 19.6 + 20, 24 + j * 22
        w = v.measure(port, 14, 'mono') + 14
        v.add(f'<rect x="{x:.1f}" y="{y - 3}" width="{w:.1f}" height="21" rx="5" fill="{c["bg"]}" stroke="{warm}" stroke-width="1.3"/>')
        v.text(x + 7, y + 12.5, port, 14, warm, 'mono')
    return '.sw{animation:sw 3.4s ease-out infinite}@keyframes sw{0%{fill:' + c['ink'] + ';opacity:.95}22%{opacity:.3}}'


def card(c, slug):
    name, status, about, built, *_ = PROJECTS[slug]
    v = Canvas(480, 384, f'{name}. {status}. {about} Built with {built}.')
    v.panel(c)
    v.add(f'<clipPath id="k"><path d="M1.5 188V17A15.5 15.5 0 0 1 17 1.5H463A15.5 15.5 0 0 1 478.5 17V188z"/></clipPath><radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".2"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient><g clip-path="url(#k)"><path d="M0 0H480V188H0z" fill="{c["panel"]}"/><ellipse cx="240" cy="94" rx="260" ry="130" fill="url(#gl)"/>')
    v.css = scene(v, c, slug)
    v.add(f'</g><path d="M1 188H479" stroke="{c["line"]}" stroke-width="1.5"/>')
    v.text(26, 230, name, 27, c['ink'], 'bold')
    if 'Private' not in status:
        button(v, c, 454, 205, 'View code', 14.5, end=True)
    v.text(27, 255, status, 15.5, c['warm'])
    v.wrap(27, 288, about, 17, c['soft'], 428, 24)
    v.text(27, 356, built, 14, c['blue'], 'mono')
    return v.render()


# ───────────────────────────── the header ─────────────────────────────

# 13 seconds: gather, hold the solid name, scatter.
DIFFUSE = ('.st{stroke-dasharray:6 194;stroke-dashoffset:6;animation:st 3.9s cubic-bezier(.4,0,.7,1) infinite backwards}@keyframes st{to{stroke-dashoffset:-100}}'
           '.dt{stroke-dasharray:0 200;stroke-dashoffset:-99.6;opacity:0;animation:dt 13s infinite backwards}'
           '@keyframes dt{0%{stroke-dashoffset:0;opacity:1;animation-timing-function:cubic-bezier(.45,0,.15,1)}34%{stroke-dashoffset:-99.6;opacity:1}40%{opacity:0}89%{stroke-dashoffset:-99.6;opacity:0}91%{stroke-dashoffset:-99.6;opacity:1;animation-timing-function:cubic-bezier(.6,0,.6,1)}100%{stroke-dashoffset:0;opacity:1}}'
           '.nm{animation:nm 13s infinite backwards}@keyframes nm{0%,28%{opacity:.07}38%,89%{opacity:1}94%,100%{opacity:.07}}')


# ───────────────────────────── the kolam ─────────────────────────────

KOLAM = json.loads(Path(__file__).with_name('kolam.json').read_text())
# The red-oxide floor of a South Indian doorway, rice flour and marigold. Only the header and the closing wear it.
FLOOR = {
    'dark': dict(bg='#6E1F16', panel='#7D271C', line='#A4493B', ink='#FFF7EA', soft='#F6D9C6', dim='#E3B49E', blue='#FFF0DA', deep='#8E3326', warm='#FFBE3D', glow='#9A3425', shades=THEMES['dark']['shades']),
    'light': dict(bg='#98301F', panel='#A63A28', line='#C4604C', ink='#FFF9F0', soft='#FFE6D6', dim='#FFD3BD', blue='#FFF3E0', deep='#B24A37', warm='#FFC94D', glow='#BE4A33', shades=THEMES['light']['shades']),
}
CLAY = {'dark': '#E8785F', 'light': '#A63A28'}


def strand(path, step, x0, y0, give=.17):
    """A traced line as round curves. Turns lean away from the link, so neighbouring loops never touch."""
    points = []
    for x, y, dx, dy, axis in path:
        if axis == 'x':
            points.append((x - dx * give * 2, y, 0, dy))
        elif axis == 'y':
            points.append((x, y - dy * give * 2, dx, 0))
        else:
            points.append((x, y, dx * .7071, dy * .7071))
    points = [(x0 + x * step / 2, y0 + y * step / 2, a, b) for x, y, a, b in points]
    d = f'M{points[0][0]:.1f} {points[0][1]:.1f}'
    for (x, y, a, b), (u, w, p, q) in zip(points, points[1:] + points[:1]):
        k = .4 * math.hypot(u - x, w - y)
        d += f'C{x + a * k:.1f} {y + b * k:.1f} {u - p * k:.1f} {w - q * k:.1f} {u:.1f} {w:.1f}'
    return d + 'z'


def hero(c, mobile=False):
    """My name as a kolam, the line drawn at a doorway to welcome people. tools/kolam.py finds and checks it."""
    c = FLOOR['dark' if c is THEMES['dark'] else 'light']
    name, n = KOLAM['name'], KOLAM['size']
    title = 'Bhavish S, AI and software engineer. I build intelligent software, and I secure what I build. Beside it, a kolam: one unbroken line that spells my name in binary.'
    v = Canvas(480, 958, title) if mobile else Canvas(1000, 600, title)
    W_, H_ = v.width, v.height
    step = 46 if mobile else 54
    x0, y0 = ((W_ - n * step) / 2, 262) if mobile else (W_ - 46 - n * step, (H_ - n * step) / 2)
    mx, my, half = x0 + n * step / 2, y0 + n * step / 2, n * step / 2
    v.add(f'<radialGradient id="fl" gradientUnits="userSpaceOnUse" cx="{mx:.0f}" cy="{my:.0f}" r="{half * 1.9:.0f}"><stop stop-color="{c["glow"]}"/><stop offset="1" stop-color="{c["bg"]}"/></radialGradient>'
          f'<rect width="{W_}" height="{H_}" rx="18" fill="url(#fl)"/>')
    line = strand(KOLAM['path'], step, x0, y0)
    wide = 4.6 if mobile else 5.4
    # Each letter in turn lights the twenty links that hold its five bits.
    groups, beat = kolam.orbits(n), 2.6
    for k in range(len(name)):
        marks = ''.join(f'M{x0 + x * step / 2:.1f} {y0 + y * step / 2:.1f}h0' for g in groups[k * 5:k * 5 + 5] for x, y in g)
        v.add(f'<path class="lt" style="animation-delay:{(k - len(name)) * beat:.1f}s" d="{marks}" stroke="{c["warm"]}" stroke-width="{step * .42:.1f}" stroke-linecap="round" opacity="0"/>')
    v.add(f'<path d="{"".join(f"M{x0 + (i + .5) * step:.1f} {y0 + (j + .5) * step:.1f}h0" for i in range(n) for j in range(n))}" stroke="{c["warm"]}" stroke-width="{wide * 1.5:.1f}" stroke-linecap="round"/>'
          f'<path d="{line}" fill="none" stroke="{c["ink"]}" stroke-width="{wide}" opacity=".26"/>'
          f'<path class="ln" d="{line}" pathLength="1000" fill="none" stroke="{c["ink"]}" stroke-width="{wide}" stroke-linecap="round" stroke-linejoin="round"/>'
          f'<path class="tip" d="{line}" pathLength="1000" fill="none" stroke="{c["warm"]}" stroke-width="{wide * 2.4:.1f}" stroke-linecap="round"/>')
    if mobile:
        v.text(26, 92, 'Bhavish S', 74, c['ink'], 'bold')
        v.text(29, 138, 'AI and software engineer', 27, c['warm'], 'bold')
        v.wrap(29, 172, 'I build intelligent software, and I secure what I build.', 18, c['soft'], 400, 26)
        kx, ky, pitch, note = 32, 796, 60, 29
    else:
        v.text(44, 168, 'Bhavish S', 83, c['ink'], 'bold')
        v.text(47, 216, 'AI and software engineer', 31, c['warm'], 'bold')
        v.wrap(47, 258, 'I build intelligent software, and I secure what I build.', 21, c['soft'], 380, 30)
        kx, ky, pitch, note = 50, 424, 55, 47
    v.text(note, ky - 62, 'This kolam spells my name in one line', 19, c['ink'], 'bold')
    v.text(note, ky - 36, 'It is drawn at the door to welcome you.', 16.5, c['soft'])
    # The key: a letter above its five bits, drawn the way the line draws them.
    for k, letter in enumerate(name):
        x = kx + k * pitch
        for lit in (False, True):
            v.add(f'<g class="ky" style="animation-delay:{(k - len(name)) * beat:.1f}s" opacity="0">' if lit else '<g>')
            tone = c['warm'] if lit else c['soft']
            v.text(x, ky + 8, letter, 25, c['warm'] if lit else c['ink'], 'bold', 'start')
            d = ''
            for i, b in enumerate(kolam.bits(letter)):
                y = ky + 28 + i * 15
                d += f'M{x + 2} {y - 5}q5 5 0 10M{x + 14} {y - 5}q-5 5 0 10' if b else f'M{x + 2} {y - 5}l12 10M{x + 14} {y - 5}l-12 10'
            v.add(f'<path d="{d}" fill="none" stroke="{tone}" stroke-width="2.2" stroke-linecap="round"/></g>')
    v.text(note, ky + 126, 'In binary, a 0 crosses and a 1 turns.', 16, c['soft'])
    total = beat * len(name)
    share = 100 / len(name)
    v.css = ('.ln{stroke-dasharray:1000 1000;animation:ln 32s linear -3s infinite}@keyframes ln{0%{stroke-dashoffset:1000;opacity:1}62%,94%{stroke-dashoffset:0;opacity:1}99%{stroke-dashoffset:0;opacity:0}100%{stroke-dashoffset:1000;opacity:0}}'
             '.tip{stroke-dasharray:.01 1999;animation:tip 32s linear -3s infinite}@keyframes tip{0%{stroke-dashoffset:0;opacity:1}62%{stroke-dashoffset:-1000;opacity:1}64%,100%{stroke-dashoffset:-1000;opacity:0}}'
             f'.lt,.ky{{animation:lt {total:.1f}s linear infinite}}.ky{{animation-name:ky}}@keyframes lt{{0%{{opacity:0}}3%,{share - 3:.1f}%{{opacity:.8}}{share:.1f}%,100%{{opacity:0}}}}@keyframes ky{{0%{{opacity:0}}3%,{share - 3:.1f}%{{opacity:1}}{share:.1f}%,100%{{opacity:0}}}}'
             '@media(prefers-reduced-motion:reduce){.tip{display:none}}')
    return v.render()


def denoise(c, mobile=False):
    """Random points become a name. Every curve is one point's path through a real diffusion sampler."""
    spec = NAME['phone' if mobile else 'wide']
    v = Canvas(480 if mobile else 1000, 620 if mobile else 580, 'Bhavish S, AI and software engineer. I build intelligent software, and I secure what I build. '
               f'Animation: {len(spec["paths"]):,} points of random noise are denoised into the name.')
    v.panel(c)
    W_, H_ = v.width, v.height
    v.add(f'<clipPath id="k"><rect x="2" y="2" width="{W_ - 4}" height="{H_ - 4}" rx="15"/></clipPath><radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".2"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient>'
          f'<linearGradient id="fd" x2="0" y2="1"><stop stop-color="{c["bg"]}" stop-opacity="0"/><stop offset=".6" stop-color="{c["bg"]}" stop-opacity=".9"/><stop offset="1" stop-color="{c["bg"]}"/></linearGradient>'
          f'<g clip-path="url(#k)"><ellipse cx="{W_ / 2}" cy="{spec["y"] - spec["size"] * .3:.0f}" rx="{W_ * .5}" ry="{H_ * .42:.0f}" fill="url(#gl)"/>')
    groups = gather(v, c, spec, .2 if c['bg'] < '#8' else .26)
    fade = 400 if not mobile else 330
    v.add(f'<rect y="{fade}" width="{W_}" height="{H_ - fade}" fill="url(#fd)"/><g class="nm">')
    v.text(spec['x'], spec['y'], 'Bhavish S', spec['size'], c['ink'], 'bold')
    dot = 4.2 if not mobile else 3
    v.add('</g><g fill="none" stroke-linecap="round">')
    # The same curves again, drawn as one round dot each that travels from noise to name.
    for i, g in enumerate(groups):
        v.add(f'<g class="dt" style="animation-delay:{i * .09:.2f}s" stroke="{c["warm"] if i == 3 else c["blue"]}" stroke-width="{dot}">{g}</g>')
    v.add('</g></g>')
    v.css = DIFFUSE
    count = f'{len(spec["paths"]):,}'
    if mobile:
        v.text(30, 420, 'AI and software engineer', 29, c['blue'], 'bold')
        v.wrap(30, 460, 'I build intelligent software, and I secure what I build.', 21, c['soft'], 420, 29)
        v.wrap(30, 550, f'{count} points of random noise, denoised into a name. Edition {NAME["edition"]}, redrawn weekly', 14.5, c['dim'], 420, 21, 'mono')
        return v.render()
    v.text(66, 452, 'AI and software engineer', 36, c['blue'], 'bold')
    v.text(67, 490, 'I build intelligent software, and I secure what I build.', 21, c['soft'])
    v.add(f'<path d="M66 520H934" stroke="{c["line"]}"/>')
    v.text(66, 548, f'{count} points of random noise, denoised into a name', 14, c['soft'], 'mono')
    v.text(934, 548, f'edition {NAME["edition"]}, redrawn weekly', 14, c['soft'], 'mono', 'end')
    return v.render()


def button(v, c, x, y, label, size=15, solid=False, end=False):
    """A labelled button, so it is clear what a click opens. With end, x is the right edge."""
    w, h = v.measure(label, size, 'bold') + size * 3.1, size * 2.3
    x -= w if end else 0
    ink = c['bg'] if solid else c['blue']
    a = x + w - size * 1.55
    v.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h * .28:.1f}" fill="{c["blue"] if solid else c["panel"]}" stroke="{c["blue"]}" stroke-width="1.5"/><path d="M{a:.1f} {y + h / 2 + size * .3:.1f}l{size * .6:.1f}-{size * .6:.1f}m-{size * .52:.1f} 0h{size * .52:.1f}v{size * .52:.1f}" fill="none" stroke="{ink}" stroke-width="{size * .13:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
    v.text(x + size * .95, y + h / 2 + size * .35, label, size, ink, 'bold')


def subhead(c, heading, line, mobile=False):
    """A smaller divider inside a chapter."""
    W_ = 480 if mobile else 1000
    v = Canvas(W_, 76, f'{heading}. {line}')
    v.add(f'<path d="M3 14V58" stroke="{c["warm"]}" stroke-width="5" stroke-linecap="round"/>')
    v.text(22, 34, heading, 25 if mobile else 28, c['ink'], 'bold')
    v.text(23, 59, line, 15.5 if mobile else 17, c['soft'])
    return v.render()


EXTRAS = [('All projects', 9), ('This page', 10)]


def jump(c, number, heading):
    """One tile of the contents."""
    v = Canvas(200, 76, f'Go to {heading}')
    v.add(f'<rect x="1" y="1" width="198" height="74" rx="13" fill="{c["bg"]}" stroke="{c["line"]}" stroke-width="1.6"/>')
    v.text(17, 30, f'{number:02d}', 17, c['blue'], 'bold')
    v.text(17, 56, heading, 18.5, c['ink'], 'bold')
    v.add(f'<path d="M176 18v14m-6-6l6 6 6-6" fill="none" stroke="{c["blue"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    return v.render()


def chapter(c, number, heading, line, mobile=False):
    """A numbered divider with a kolam border. Every chapter has its own, and each is a single closed line."""
    W_, H_ = (480, 104) if mobile else (1000, 128)
    v = Canvas(W_, H_, f'Chapter {number}. {heading}. {line}')
    clay = CLAY['dark' if c is THEMES['dark'] else 'light']
    dots, step, top = (7, 20, 8) if mobile else (15, 30, 12)
    left = W_ - dots * step - 4
    d = strand(KOLAM['borders'][number - 1]['phone' if mobile else 'wide'], step, left, top)
    v.add(f'<path d="{"".join(f"M{left + (i + .5) * step} {top + (j + .5) * step}h0" for i in range(dots) for j in range(2))}" stroke="{c["warm"]}" stroke-width="{3.4 if mobile else 4.4}" stroke-linecap="round"/>'
          f'<path d="{d}" fill="none" stroke="{clay}" stroke-width="{1.7 if mobile else 2.3}" opacity=".6"/><path class="s" style="animation-delay:{-number * 1.3:.1f}s" d="{d}" pathLength="100" fill="none" stroke="{c["ink"]}" stroke-width="{1.9 if mobile else 2.6}" stroke-linecap="round"/>')
    v.css = '.s{stroke-dasharray:7 93;stroke-dashoffset:0;animation:s 14s linear infinite}@keyframes s{to{stroke-dashoffset:-100}}'
    size = 58 if mobile else 78
    v.text(2, H_ - (30 if mobile else 32), f'0{number}', size, clay, 'bold')
    x = 88 if mobile else 122
    v.text(x, H_ - (54 if mobile else 64), heading, 25 if mobile else 35, c['ink'], 'bold')
    v.text(x + 1, H_ - (30 if mobile else 34), line, 14.5 if mobile else 18, c['soft'])
    v.add(f'<path d="M0 {H_ - 1}H{W_}" stroke="{c["line"]}" stroke-width="1.5"/>')
    ux, uy = (462, 80) if mobile else (984, 108)  # the banner links back to the contents
    v.add(f'<path d="M{ux} {uy + 6}v-13m-6 6l6-6 6 6" fill="none" stroke="{c["blue"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    v.text(ux - 14, uy + 5, 'Contents', 14.5, c['blue'], 'bold', 'end')
    return v.render()


CHAPTERS = [
    ('Who I am', 'Engineer, founder-side operator, student'),
    ('The route so far', 'From a first commit to software in daily use'),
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

ANSWERS = {'route': 'M-20 9H-4Q6 9 6-1T16-9M8-14L17-9L10-2', 'cure': 'M0-12V12M-18 0H18', 'triage': 'M-15 0L-4 9L17-10'}


def town():
    """One small road network, the river through it, and the real shortest routes before and after a flood."""
    r, n = random.Random(12), 6
    at = {(i, j): (18 + i * 33 + r.uniform(-6, 6), 18 + j * 33 + r.uniform(-6, 6)) for i in range(n) for j in range(n)}
    roads = [((i, j), (i + a, j + b)) for i in range(n) for j in range(n) for a, b in ((1, 0), (0, 1)) if i + a < n and j + b < n and r.random() > .12]
    river = lambda x: 102 + 16 * math.sin(x / 34)
    reach = lambda x: 9 + 17 * min(1, abs(x - 150) / 45)  # the valley narrows near x = 150
    wet = lambda x, y: math.exp(-(((y - river(x)) / reach(x)) ** 2))
    cut = {e for e in roads if reach(sum(at[k][0] for k in e) / 2) > 16 and max(wet(*(at[e[0]][k] + (at[e[1]][k] - at[e[0]][k]) * t / 8 for k in (0, 1))) for t in range(9)) > .6}

    def shortest(links, a, b):
        near = {}
        for p_, q in links:
            near.setdefault(p_, []).append(q)
            near.setdefault(q, []).append(p_)
        queue, seen = [(0, a, [a])], set()
        while queue:
            far, here, path = heapq.heappop(queue)
            if here == b:
                return path
            if here not in seen:
                seen.add(here)
                for k in near.get(here, []):
                    heapq.heappush(queue, (far + math.dist(at[here], at[k]), k, path + [k]))
    a, b = (0, 5), (1, 0)
    return at, roads, cut, wet, shortest(roads, a, b), shortest([e for e in roads if e not in cut], a, b)


def leaf_photo(n=20):
    """A tiny photograph of a leaf with three lesions: brightness, and whether each pixel is diseased."""
    photo, sick = [], []
    for j in range(n):
        for i in range(n):
            u, w = (i - j) / (n * .8), (i + j - n + 1) / (n * .5)  # along and across the leaf
            inside = abs(u) < 1 and abs(w) < (1 - u * u) * .98
            vein = inside and (abs(w) < .09 or abs((abs(w) * .8 - u * 1.4) % .5 - .25) < .06)
            spot = inside and any((i - a) ** 2 + (j - b) ** 2 < q for a, b, q in ((12.5, 10, 4.6), (7.5, 14, 3.2), (16, 7.5, 2.2)))
            photo.append(.95 if spot else .82 if vein else .5 + .1 * math.sin(i * 1.7 + j) if inside else .06)
            sick.append(spot)
    return n, photo, sick


def scene_plate(c, kind):
    """Layers that show one real place, plant or claim, and not a generic pattern."""
    out, blue, warm, ink = '', c['blue'], c['warm'], c['ink']
    line = lambda pts: 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
    if kind in ('land', 'roads', 'flood', 'escape'):
        at, roads, cut, wet, usual, safe = town()
        draw = lambda links: ''.join(line([at[a], at[b]]) for a, b in links)
        dry = [e for e in roads if e not in cut]
        if kind == 'land':
            r = random.Random(4)
            for i in range(16):
                for j in range(16):
                    x, y = 8 + i * 11.5, 8 + j * 11.5
                    water = wet(x + 5, y + 5)
                    out += f'<rect x="{x}" y="{y}" width="10.6" height="10.6" fill="{blue}" opacity="{.95 if water > .55 else .12 + .16 * (1 + math.sin(i * .8) * math.cos(j * .7)) + r.uniform(-.05, .08):.2f}"/>'
            return out + f'<path d="{draw(roads)}" stroke="{ink}" stroke-width="2.2" opacity=".5"/>'
        if kind == 'roads':
            return f'<path d="{draw(roads)}" stroke="{blue}" stroke-width="3" opacity=".75"/>' + ''.join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.2" fill="{blue}"/>' for x, y in at.values())
        if kind == 'flood':
            for i in range(16):
                for j in range(16):
                    x, y = 8 + i * 11.5, 8 + j * 11.5
                    water = wet(x + 5, y + 5)
                    if water > .12:
                        out += f'<rect class="p" style="animation-delay:{i * .09:.2f}s" x="{x}" y="{y}" width="10.6" height="10.6" rx="2" fill="{blue}" opacity="{water * .6:.2f}"/>'
            return out + f'<path d="{draw(dry)}" stroke="{blue}" stroke-width="2.4" opacity=".6"/><path d="{draw(cut)}" stroke="{warm}" stroke-width="4.4" stroke-linecap="round"/>'
        lost = [e for e in zip(usual, usual[1:]) if e in cut or e[::-1] in cut]
        x, y = (sum(at[k][i] for k in lost[0]) / 2 for i in (0, 1))
        way = line([at[k] for k in safe])
        (x0, y0), (x1, y1) = at[safe[0]], at[safe[-1]]
        return (f'<path d="{draw(dry)}" stroke="{blue}" stroke-width="2.2" opacity=".4"/><path d="{line([at[k] for k in usual])}" fill="none" stroke="{ink}" stroke-width="3" stroke-dasharray="5 6" opacity=".6"/>'
                f'<path d="{way}" fill="none" stroke="{warm}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/><path class="rt" d="{way}" pathLength="100" fill="none" stroke="{c["bg"]}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="12" fill="{c["bg"]}"/><path d="M{x - 8:.1f} {y:.1f}h16m-8-8v16" stroke="{ink}" stroke-width="3.6" stroke-linecap="round"/>'
                f'<circle cx="{x0:.1f}" cy="{y0:.1f}" r="9" fill="{c["bg"]}" stroke="{warm}" stroke-width="4.5"/><circle class="p" cx="{x1:.1f}" cy="{y1:.1f}" r="17" fill="{warm}" opacity=".3"/><circle cx="{x1:.1f}" cy="{y1:.1f}" r="10" fill="{warm}"/>')
    if kind == 'leaf':
        n, photo, sick = leaf_photo()
        return ''.join(f'<rect x="{10 + k % n * 9}" y="{10 + k // n * 9}" width="8.3" height="8.3" fill="{warm if sick[k] else blue}" opacity="{v:.2f}"/>' for k, v in enumerate(photo))
    if kind == 'convolved':  # the photo above, through nine real 3 x 3 kernels
        n, photo, _ = leaf_photo()
        kernels = ((-1, 0, 1, -2, 0, 2, -1, 0, 1), (-1, -2, -1, 0, 0, 0, 1, 2, 1), (0, -1, 0, -1, 4, -1, 0, -1, 0), (-2, -1, 0, -1, 0, 1, 0, 1, 2), (1, 1, 1, 1, 1, 1, 1, 1, 1), (0, -1, -2, 1, 0, -1, 2, 1, 0), (-1, -1, -1, -1, 8, -1, -1, -1, -1), (0, 0, 0, 0, 1, 0, 0, 0, 0), (-1, 2, -1, -1, 2, -1, -1, 2, -1))
        for m, kernel in enumerate(kernels):
            maps = [abs(sum(w * photo[(j * 2 + 1 + q // 3 - 1) * n + i * 2 + 1 + q % 3 - 1] for q, w in enumerate(kernel))) for j in range(9) for i in range(9)]
            peak = max(maps)
            for k, value in enumerate(maps):
                out += f'<rect x="{10 + m % 3 * 62 + k % 9 * 6.2:.1f}" y="{10 + m // 3 * 62 + k // 9 * 6.2:.1f}" width="5.9" height="5.9" fill="{blue}" opacity="{.08 + .9 * value / peak:.2f}"/>'
        return out
    if kind == 'papers':
        for x, y, seed in ((14, 14, 1), (108, 14, 2), (14, 108, 3), (108, 108, 4)):
            r = random.Random(seed)
            out += f'<rect x="{x}" y="{y}" width="78" height="78" rx="4" fill="{blue}" opacity=".16"/><rect x="{x}" y="{y}" width="78" height="78" rx="4" fill="none" stroke="{blue}" stroke-width="1.6"/><rect x="{x + 9}" y="{y + 10}" width="30" height="8" rx="2" fill="{blue}"/>'
            out += ''.join(f'<rect x="{x + 9}" y="{y + 27 + i * 10}" width="{r.randint(26, 60)}" height="4.6" rx="2" fill="{ink}" opacity=".45"/>' for i in range(4))
            out += f'<rect class="p" style="animation-delay:{seed * .4}s" x="{x + 40}" y="{y + 54}" width="30" height="14" rx="3" fill="{warm}" opacity=".85"/>'
        return out
    if kind in ('facts', 'compare'):
        for i in range(6):
            y, bad = 16 + i * 29, kind == 'compare' and i == 3
            tone = warm if bad else blue
            if kind == 'facts':
                out += f'<rect x="16" y="{y + 6}" width="{(52, 40, 58, 46, 36, 54)[i]}" height="8" rx="3" fill="{ink}" opacity=".5"/><rect x="88" y="{y}" width="96" height="20" rx="5" fill="{blue}" opacity=".28"/><rect x="96" y="{y + 6}" width="{(66, 48, 76, 58, 40, 70)[i]}" height="8" rx="3" fill="{blue}"/>'
            else:
                out += (f'<rect x="14" y="{y}" width="64" height="20" rx="5" fill="{tone}" opacity="{.95 if bad else .5}"/><rect x="122" y="{y}" width="64" height="20" rx="5" fill="{tone}" opacity="{.3 if bad else .5}"/>'
                        + (f'<path class="p" d="M88 {y + 10}h24m-12-12v24" stroke="{warm}" stroke-width="5" stroke-linecap="round"/>' if bad else f'<path d="M84 {y + 10}H116" stroke="{blue}" stroke-width="2.6"/>'))
        return out
    return None


def plate(c, kind, seed):
    """The surface of one layer, drawn flat in a 200 x 200 square."""
    drawn = scene_plate(c, kind)
    if drawn:
        return drawn
    r, out = random.Random(seed), ''
    if kind == 'bars':
        for i in range(8):
            h = 150 * (1 if i == 5 else r.uniform(.12, .5))
            out += f'<rect x="{17 + i * 21.5}" y="{182 - h:.0f}" width="15" height="{h:.0f}" rx="3" fill="{c["warm"] if i == 5 else c["blue"]}" opacity="{1 if i == 5 else .7}"/>'
    elif kind in ANSWERS:
        out = f'<circle cx="100" cy="100" r="76" fill="none" stroke="{c["warm"]}" stroke-width="2" opacity=".5"/><circle class="p" cx="100" cy="100" r="58" fill="{c["warm"]}" opacity=".25"/><circle cx="100" cy="100" r="40" fill="{c["warm"]}"/><path transform="translate(100 100) matrix(.577 -.577 1.087 1.087 0 0)" d="{ANSWERS[kind]}" fill="none" stroke="{c["bg"]}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
    return out


# Layers run from what goes in (bottom of the stack) to what comes out (top).
SYSTEMS = {
    'route': ('Satellites see the roads. This finds the ones that survive.',
              'When floods hit, the map people rely on stops being true. Route Resilience treats a road network as a graph, scores how exposed each link is to flooding, and recalculates evacuation routes as links fail.',
              [('Satellite imagery', 'Terrain, river and roads', 'land'), ('Road graph', 'Every junction and link', 'roads'), ('Flood exposure', 'Links the water cuts', 'flood'), ('Evacuation plan', 'The shortest way left open', 'escape')]),
    'leafcure': ('A photo goes in. A treatment plan comes out.',
                 'Plant disease costs farmers harvests because diagnosis comes late. LeafCure runs a photo through a vision model, identifies the disease and recommends what to do about it.',
                 [('Photo', 'Taken in the field', 'leaf'), ('Feature maps', 'Texture, veins and edges', 'convolved'), ('Diagnosis', 'Each disease gets a probability', 'bars'), ('Treatment', 'What to do next', 'cure')]),
    'claim': ('It reads the paperwork, so people can make the call.',
              'Insurance claims arrive as stacks of documents. Claim_Ai extracts the facts with OCR, checks them against the policy and surfaces what looks wrong, so reviewers spend their time on judgement and not on reading.',
              [('Documents', 'Forms, bills and reports', 'papers'), ('Extracted facts', 'Read by OCR and structured', 'facts'), ('Anomaly check', 'One claim breaks the policy', 'compare'), ('Triage', 'Ready for a decision', 'triage')]),
}


def system(c, slug, mobile=False):
    """An exploded view: the layers of a system lifted apart, with data rising through them."""
    name, status, _, built, *_ = PROJECTS[slug]
    head, about, layers = SYSTEMS[slug]
    title = f'{name}. {status}. {head} {about} Built with {built}. Layers: ' + ', '.join(f'{a} ({b.lower()})' for a, b, _ in layers) + '.'
    v = Canvas(480, 936, title) if mobile else Canvas(1000, 560, title)
    v.panel(c)
    k, gap = (.78, 86) if mobile else (.98, 103)
    ax, ay = .866 * k, .46 * k
    cx, top = (150, 40) if mobile else (214 if slug == 'leafcure' else 608, 40)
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
        tx = lx + (20 if mobile else 44)
        v.add(f'<path d="M{lx + 5:.0f} {ly:.0f}H{tx - 8:.0f}" stroke="{tone}" stroke-width="1.4"/>')
        v.text(tx, ly + 1, label, 17.5 if mobile else 18, c['warm'] if last else c['ink'], 'bold')
        v.wrap(tx, ly + (20 if mobile else 23), sub, 15 if mobile else 15.5, c['soft'], 166 if mobile else 150, 18 if mobile else 19)
    v.css = ('.u{stroke-dasharray:9 191;stroke-dashoffset:9;animation:u 1.8s linear infinite backwards}@keyframes u{to{stroke-dashoffset:-100}}'
             '.rt{stroke-dasharray:3 11;animation:rt 1.1s linear infinite}@keyframes rt{to{stroke-dashoffset:-14}}'
             '.fl{animation:fl 5s ease-in-out infinite alternate}@keyframes fl{from{transform:translateY(3px)}to{transform:translateY(-5px)}}')
    tx, ty, tw = (28, 520, 424) if mobile else (626 if slug == 'leafcure' else 40, 78, 336)
    v.text(tx, ty, name, 34, c['ink'], 'bold')
    v.text(tx + 1, ty + 29, status, 17, c['warm'])
    end = v.wrap(tx, ty + 76, head, 23, c['ink'], tw, 30, 'bold')
    v.wrap(tx, end + 12, about, 17 if mobile else 19, c['soft'], tw, 25.5 if mobile else 29)
    v.text(tx, v.height - 34, built, 14.5, c['blue'], 'mono')
    button(v, c, tx, v.height - (112 if mobile else 118), 'View the code', 17, solid=True)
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
    button(v, c, 530, 338, 'See product' if slug == 'petcommunity' else 'Open site', 17, end=True)
    return v.render()


def monolith(v, c, ox, oy, k):
    """The studio's initial as a solid block, standing on its own echoes."""
    V = [(-118, -104), (-58, -104), (0, 22), (58, -104), (118, -104), (28, 96), (-28, 96)]
    dx, dy = 74, -34
    path = lambda pts: 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts) + 'z'
    v.add(f'<linearGradient id="va" x2=".4" y2="1"><stop stop-color="{c["blue"]}"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity=".72"/></linearGradient><radialGradient id="vg"><stop stop-color="{c["blue"]}" stop-opacity=".3"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient>'
          f'<linearGradient id="vs"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient><clipPath id="vf"><path d="{path(V)}"/></clipPath>'
          f'<g transform="translate({ox} {oy}) scale({k})"><ellipse cx="30" cy="-10" rx="250" ry="185" fill="url(#vg)"/>')
    for i in range(5, 0, -1):  # echoes receding behind the block
        v.add(f'<g transform="translate({dx * (1 + i * .2):.0f} {dy * (1 + i * .2):.0f})"><path class="vv" style="animation-delay:{i * .35:.2f}s" d="{path(V)}" fill="none" stroke="{c["blue"]}" stroke-width="1.6" stroke-linejoin="round" opacity="{.62 - i * .1:.2f}"/></g>')
    sides = []
    for a, b in zip(V, V[1:] + V[:1]):
        nx, ny = b[1] - a[1], a[0] - b[0]
        if nx * dx + ny * dy > 0:
            sides.append((-(ny / math.hypot(nx, ny)), a, b))
    sides.sort(key=lambda e: min(e[1][0], e[2][0]))
    v.add('<g class="vb">')
    for lit, a, b in sides:
        face = path([a, b, (b[0] + dx, b[1] + dy), (a[0] + dx, a[1] + dy)])
        v.add(f'<path d="{face}" fill="{c["blue"]}" stroke="{c["blue"]}" stroke-linejoin="round"/><path d="{face}" fill="{"#fff" if lit > .8 else "#000"}" opacity="{.5 if lit > .8 else .5 - lit * .2:.2f}"/>')
    v.add(f'<path d="{path(V)}" fill="{c["bg"]}"/><path d="{path(V)}" fill="url(#va)"/><path d="{path(V[2:6] + [(0, 96)])}" fill="#fff" opacity=".13"/><path d="M58 -104H118L28 96" fill="none" stroke="{c["warm"]}" stroke-width="3.5" stroke-linejoin="round"/>'
          '<g clip-path="url(#vf)"><g class="vl"><path d="M-60 -130H20L-60 130H-140z" fill="url(#vs)"/></g></g></g></g>')
    v.css = ('.vv{animation:vv 2.4s ease-in-out infinite alternate}@keyframes vv{from{opacity:.08}}.vb{animation:vb 5s ease-in-out infinite alternate}@keyframes vb{from{transform:translateY(4px)}to{transform:translateY(-6px)}}'
             '.vl{animation:vl 6s ease-in-out infinite}@keyframes vl{0%,25%{transform:translateX(-120px)}75%,100%{transform:translateX(330px)}}')


def studio(c, mobile=False):
    services = [('Web apps', 'Built around the workflow'), ('ERP systems', 'For campuses and companies'), ('Mobile apps', 'One product, every screen'), ('Automation', 'Less copying, fewer errors')]
    v = Canvas(480, 540, 'Vovalyx, a custom software studio. Visit vovalyx.in') if mobile else Canvas(1000, 400, 'Vovalyx, a custom software studio. Visit vovalyx.in')
    v.panel(c)
    W_, H_ = v.width, v.height
    monolith(v, c, *((372, 86, .4) if mobile else (704, 172, .9)))
    m = 28 if mobile else 46
    v.text(m, 100 if mobile else 106, 'Vovalyx', 58 if mobile else 74, c['ink'], 'bold')
    v.text(m + 2, 140 if mobile else 148, 'Engineer your vision.', 23, c['blue'], 'bold')
    v.wrap(m + 2, 182, 'A custom software studio. I look after its finances, its growth and the security of everything it ships.', 18, c['soft'], 424 if mobile else 470, 26)
    for i, (a, b) in enumerate(services):
        x, y = (m + (i % 2) * 218, 312 + (i // 2) * 74) if mobile else (m + i * 232, 336)
        v.add(f'<path d="M{x} {y - 22}h26" stroke="{c["warm"]}" stroke-width="3"/>')
        v.text(x, y + 4, a, 18, c['ink'], 'bold')
        v.text(x, y + 26, b, 14, c['soft'])
    button(v, c, m, 456 if mobile else 234, 'Visit vovalyx.in', 17, solid=True)
    return v.render()


# ───────────────────────────── how I build ─────────────────────────────

GATES = [('Push', 'Small, focused changes', 0), ('Static scan', 'Lint, SAST, secrets', 1), ('Build', 'A clean container', 0), ('Live scan', 'DAST and image CVEs', 1), ('Staging', 'Checked by a person', 0), ('Production', 'Logged and monitored', 0)]
RULES = [('Recon first, code second', 'Understand the system and the people in it before changing either.'), ('Test everything, trust nothing', 'Every input is hostile until something proves it is not.'),
         ('Clear beats clever', 'Code gets read far more often than it gets written.'), ('Security is not a phase', 'It is reviewed before the merge, not after the incident.')]


def package(c, tone):
    """One package of code on the belt."""
    return (f'<path d="M-15-26H13V2H-15z" fill="{tone}"/><path d="M-15-26l12-11H25L13-26z" fill="{tone}"/><path d="M-15-26l12-11H25L13-26z" fill="#fff" opacity=".45"/><path d="M13-26L25-37V-9L13 2z" fill="{tone}"/><path d="M13-26L25-37V-9L13 2z" fill="#000" opacity=".32"/>'
            f'<path d="M-6-17l-4 5 4 5M4-17l4 5-4 5" fill="none" stroke="{c["bg"]}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')


def assembly_column(v, c):
    """The same line for narrow screens: the belt runs down, and rejects slide off to the side."""
    blue, warm = c['blue'], c['warm']
    left, right, start, end, seconds = 42, 122, 34, 604, 11
    rows = [96 + i * 94 for i in range(6)]
    pitch = 24
    v.add(f'<linearGradient id="bt" y2="1" x2="0"><stop stop-color="{blue}" stop-opacity=".08"/><stop offset="1" stop-color="{blue}" stop-opacity=".32"/></linearGradient><clipPath id="be"><path d="M{left} {start}H{right}V{end}H{left}z"/></clipPath>'
          f'<path d="M{right} {start}l12 10V{end + 10}l-12-10z" fill="{c["deep"]}" stroke="{blue}" stroke-width="1.2" stroke-linejoin="round"/><path d="M{left} {end}H{right}l12 10H{left + 12}z" fill="{c["deep"]}" stroke="{blue}" stroke-width="1.2" stroke-linejoin="round"/>'
          f'<path d="M{left} {start}H{right}V{end}H{left}z" fill="url(#bt)" stroke="{blue}" stroke-width="1.4"/><g clip-path="url(#be)"><path class="ro" d="{"".join(f"M{left} {y}H{right}" for y in range(start - pitch, end + 1, pitch))}" stroke="{blue}" stroke-width="1.2" opacity=".35"/></g>')
    mid, speed = 78, (end - 12 - start) / seconds
    css = f'.ro{{animation:ro {pitch / speed:.3f}s linear infinite}}@keyframes ro{{to{{transform:translateY({pitch}px)}}}}.ok{{animation:ok {seconds}s linear infinite}}@keyframes ok{{0%{{transform:translate({mid}px,{start + 24}px);opacity:0}}4%,95%{{opacity:1}}100%{{transform:translate({mid}px,{end - 4}px);opacity:0}}}}'
    travel = end - 4 - start - 24
    for n in range(4):
        v.add(f'<g class="ok" style="animation-delay:{-n * seconds / 4:.2f}s" opacity="0">{package(c, blue)}</g>')
    for n, i in enumerate((1, 3)):
        y = rows[i] + 52  # clear of the text above and below
        t, scan = 100 * (y - start - 24) / travel, 100 * (rows[i] + 4 - start - 24) / travel
        wait = (n * 2 + .5) * seconds / 4 - seconds
        css += (f'.no{n}{{animation:no{n} {seconds}s linear {wait:.2f}s infinite}}@keyframes no{n}{{0%{{transform:translate({mid}px,{start + 24}px);opacity:0}}4%{{opacity:1}}{t:.1f}%{{transform:translate({mid}px,{y}px);animation-timing-function:cubic-bezier(.4,0,.8,.7)}}{t + 9:.1f}%{{transform:translate(414px,{y}px);opacity:1}}{t + 13:.1f}%,100%{{transform:translate(414px,{y}px);opacity:0}}}}'
                f'.nw{n}{{animation:nw{n} {seconds}s linear {wait:.2f}s infinite}}@keyframes nw{n}{{0%,{scan:.1f}%{{opacity:0}}{scan + 1:.1f}%,100%{{opacity:1}}}}')
        v.add(f'<path d="M{right + 16} {y - 2}H380" stroke="{warm}" stroke-width="1.6" stroke-dasharray="3 6" opacity=".7"/><g class="no{n}" opacity="0">{package(c, blue)}<g class="nw{n}">{package(c, warm)}</g></g>'
              f'<path d="M386 {y - 24}l10-12h50l-10 12zM386 {y - 24}h50v32h-50zM436 {y - 24}l10-12v32l-10 12z" fill="{c["bg"]}" fill-opacity=".55" stroke="{warm}" stroke-width="1.6" stroke-linejoin="round"/>')
        v.text(411, y + 25, 'rejected', 13, warm, 'mono', 'middle')
    for (name, sub, gate), y in zip(GATES, rows):
        tone = warm if gate else blue
        v.add(f'<path d="M{left - 8} {y + 12}V{y - 40}H{right + 8}V{y + 12}z" fill="{tone}" opacity="{.28 if gate else .08}"/><path d="M{left - 8} {y + 12}V{y - 40}H{right + 8}V{y + 12}" fill="none" stroke="{tone}" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>')
        if gate:
            v.add(f'<path class="la" d="M{left - 6} {y - 34}H{right + 6}" stroke="{warm}" stroke-width="3"/>')
        v.text(156, y - 18, name, 20, warm if gate else c['ink'], 'bold')
        v.text(156, y + 5, sub, 15.5, c['soft'])
    v.css = css + '.la{animation:la 1.3s ease-in-out infinite alternate}@keyframes la{to{transform:translateY(42px)}}'


def assembly_line(v, c):
    """The pipeline as a conveyor: packages pass under six gates, and bad ones are dropped at the scans."""
    blue, warm, front, back = c['blue'], c['warm'], 252, 216  # the belt's near and far edges
    dx, seconds, start, end = 40, 12.5, 24, 962
    speed = (end - start) / seconds
    v.add('<g transform="translate(0 62)">')
    v.add(f'<linearGradient id="bt" x2="0" y2="1"><stop stop-color="{blue}" stop-opacity=".1"/><stop offset="1" stop-color="{blue}" stop-opacity=".28"/></linearGradient><radialGradient id="gl"><stop stop-color="{blue}" stop-opacity=".2"/><stop offset="1" stop-color="{blue}" stop-opacity="0"/></radialGradient>'
          f'<ellipse cx="500" cy="210" rx="500" ry="150" fill="url(#gl)"/><path d="M22 {front}H938L978 {back}H62z" fill="{c["panel"]}"/><path d="M22 {front}H938L978 {back}H62z" fill="url(#bt)" stroke="{blue}" stroke-width="1.4"/>'
          f'<path d="M22 {front}H938V{front + 12}H22z" fill="{c["deep"]}" stroke="{blue}" stroke-width="1.2"/><path d="M938 {front}L978 {back}v12L938 {front + 12}z" fill="{c["deep"]}" opacity=".7" stroke="{blue}" stroke-width="1.2"/>')
    v.add(f'<clipPath id="be"><path d="M22 {front}H938L978 {back}H62z"/></clipPath><g clip-path="url(#be)"><path class="ro" d="{"".join(f"M{x} {front}l{dx} {back - front}" for x in range(-40, 1000, 26))}" stroke="{blue}" stroke-width="1.2" opacity=".4"/></g>')

    stations = [92 + i * 163 for i in range(6)]
    for x in stations:  # far posts go behind the packages
        gate = GATES[stations.index(x)][2]
        v.add(f'<path d="M{x + 18} {back + 1}V{back - 98}" stroke="{warm if gate else blue}" stroke-width="5" stroke-linecap="round" opacity=".65"/>')
    level = 239
    for x in (stations[1], stations[3]):  # reject bins
        v.add(f'<path d="M{x + 50} 352l10-13h52l-10 13z" fill="{c["bg"]}" stroke="{warm}" stroke-width="1.6" stroke-linejoin="round"/>')
    for n in range(5):
        v.add(f'<g class="ok" style="animation-delay:{-n * seconds / 5:.2f}s" transform="translate({start + (n * 5 + 2) * 36} {level})">{package(c, blue)}</g>')
    css = f'.ro{{animation:ro {26 / speed:.3f}s linear infinite}}@keyframes ro{{to{{transform:translateX(26px)}}}}.ok{{animation:ok {seconds}s linear infinite}}@keyframes ok{{0%{{transform:translate({start}px,{level}px);opacity:0}}3%,95%{{opacity:1}}100%{{transform:translate({end}px,{level}px);opacity:0}}}}'
    for n, i in enumerate((1, 3)):
        drop = stations[i] + 81
        t = 100 * (drop - start) / (end - start)
        scan = 100 * (stations[i] - start) / (end - start)
        css += (f'.no{n}{{animation:no{n} {seconds}s linear {(n * 2 + .5) * seconds / 5 - seconds:.2f}s infinite}}@keyframes no{n}{{0%{{transform:translate({start}px,{level}px);opacity:0}}3%{{opacity:1}}{t:.1f}%{{transform:translate({drop}px,{level}px);animation-timing-function:cubic-bezier(.5,0,.9,.6)}}{t + 6:.1f}%{{transform:translate({drop}px,346px);opacity:1}}{t + 10:.1f}%,100%{{transform:translate({drop}px,346px);opacity:0}}}}'
                f'.nw{n}{{animation:nw{n} {seconds}s linear {(n * 2 + .5) * seconds / 5 - seconds:.2f}s infinite}}@keyframes nw{n}{{0%,{scan:.1f}%{{opacity:0}}{scan + 1:.1f}%,100%{{opacity:1}}}}')
        v.add(f'<g class="no{n}" opacity="0">{package(c, blue)}<g class="nw{n}">{package(c, warm)}</g></g>')
    for i, x in enumerate(stations):
        name, sub, gate = GATES[i]
        tone = warm if gate else blue
        near, far, top = x - 22, x + 18, front - 98
        v.add(f'<path class="{"p" if gate else ""}" d="M{near} {front}V{top}L{far} {top - 36}V{back}z" fill="{tone}" opacity="{.3 if gate else .1}"/><path d="M{near} {front + 6}V{top}L{far} {top - 36}" fill="none" stroke="{tone}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
        if gate:
            v.add(f'<path class="la" style="animation-delay:{i * .4:.1f}s" d="M{near} {top + 6}L{far} {top - 30}" stroke="{warm}" stroke-width="3" stroke-linecap="round"/>')
        v.text(x, 92, name, 18.5, warm if gate else c['ink'], 'bold', 'middle')
        v.text(x, 290, sub, 14, c['soft'], 'sans', 'middle')
        if gate:
            v.add(f'<path d="M{x + 50} 352h52v24h-52z" fill="{c["bg"]}" stroke="{warm}" stroke-width="1.6" stroke-linejoin="round"/><path d="M{x + 102} 352l10-13v24l-10 13z" fill="{c["bg"]}" stroke="{warm}" stroke-width="1.6" stroke-linejoin="round"/>')
            v.text(x + 122, 370, 'rejected', 14, warm, 'mono')
    v.css = css + '.la{animation:la 1.3s ease-in-out infinite alternate}@keyframes la{to{transform:translateY(88px)}}'
    v.add('</g>')
    v.text(46, 72, 'Nothing reaches production unchecked', 30, c['ink'], 'bold')
    v.text(47, 100, 'Every change passes six gates, and two of them can throw it out', 18, c['soft'])


def pipeline(c, mobile=False):
    title = 'How I build. Pipeline: ' + ', '.join(f'{a} ({b.lower()})' for a, b, _ in GATES) + '. Findings at either scan reject the build. Principles: ' + ' '.join(f'{a}. {b}' for a, b in RULES)
    v = Canvas(480, 1058, title) if mobile else Canvas(1000, 706, title)
    v.panel(c)
    if mobile:
        assembly_column(v, c)
    else:
        assembly_line(v, c)
    y0 = 652 if mobile else 474
    v.add(f'<path d="M{28 if mobile else 46} {y0}H{452 if mobile else 954}" stroke="{c["line"]}"/>')
    for i, (head, text) in enumerate(RULES):
        x, y = (28, y0 + 46 + i * 90) if mobile else (46 + (i % 2) * 476, y0 + 52 + (i // 2) * 98)
        v.text(x, y, str(i + 1), 30, c['blue'], 'bold')
        v.text(x + 40, y - 4, head, 20, c['ink'], 'bold')
        v.wrap(x + 40, y + 22, text, 16.5, c['soft'], 384, 23)
    return v.render()


# ───────────────────────────── toolkit ─────────────────────────────

TOOLKIT = [
    ('Intelligence', [('Python', 'python'), ('TensorFlow', 'tensorflow'), ('AI APIs', None), ('NetworkX', None), ('GeoPandas', 'geopandas')]),
    ('Languages', [('TypeScript', 'typescript'), ('JavaScript', 'javascript'), ('Go', 'go'), ('Bash', 'bash')]),
    ('Applications', [('React', 'react'), ('Next.js', 'next-js'), ('Express', 'express'), ('Node.js', 'node-js'), ('Tailwind CSS', 'tailwind'), ('Vite', 'vite')]),
    ('Platform', [('PostgreSQL', 'postgresql'), ('Supabase', 'supabase'), ('Firebase', 'firebase'), ('Docker', 'docker'), ('Linux', 'linux'), ('Git', 'git'), ('GitHub Actions', 'github-actions'), ('Vercel', 'vercel')]),
    ('Security', [('Burp Suite', 'burp-suite'), ('Metasploit', 'metasploit'), ('Wireshark', 'wireshark'), ('Nmap', 'nmap'), ('Splunk', 'splunk'), ('ELK', 'elk'), ('Kali Linux', 'kalilinux')]),
]


def logo(slug, theme):
    if slug in LOGOS:
        d, dark, light = LOGOS[slug]
        return f'<path d="{d}" fill="{dark if theme == "dark" else light}"/>'
    s = (ROOT / 'assets' / 'badges' / f'{slug}.{theme}.svg').read_text(encoding='utf-8')
    return re.search(r'<g transform="translate[^>]*>(.*?)</g>', s, re.S)[1]


def stack(c, mobile=False):
    """The toolkit as a keyboard. Every key is a tool, and each project is a chord: the tools it uses, pressed together."""
    dark = c is THEMES['dark']
    theme, blue, warm = 'dark' if dark else 'light', c['blue'], c['warm']
    names = [n for _, tools in TOOLKIT for n, _ in tools]
    chords = [(PROJECTS[s][0], [t for t in PROJECTS[s][3].split(', ') if t in names]) for s in PROJECTS]
    chords = [(name, tools) for name, tools in chords if tools]
    hold, total = 2.4, len(chords) * 2.4
    title = f'Toolkit, drawn as a keyboard with {len(names)} keys. ' + ' '.join(f'{k}: {", ".join(n for n, _ in t)}.' for k, t in TOOLKIT) + ' Each project presses the keys it uses.'
    W_, edge = (480, 16) if mobile else (1000, 34)
    left, right = edge + (14 if mobile else 26), W_ - edge - (14 if mobile else 26)
    v = Canvas(W_, 100, title)
    size, high, deep, gap = (14, 68, 9, 7) if mobile else (13.5, 76, 11, 9)
    keys, y = [], (188 if mobile else 184)
    for group, tools in TOOLKIT:
        natural = [max(high, v.measure(n, size) + 20) for n, _ in tools]
        if mobile:  # a printed label, then as many rows as the group needs
            keys.append(('label', group, None, left + 4, y + 14, 0))
            y += 26
            count = math.ceil((sum(natural) + gap * (len(tools) - 1)) / (right - left))
            while True:
                size_ = math.ceil(len(tools) / count)
                rows = [range(i, min(i + size_, len(tools))) for i in range(0, len(tools), size_)]
                if all(sum(natural[i] for i in r) + gap * (len(r) - 1) <= right - left for r in rows):
                    break
                count += 1
        else:
            rows = [range(len(tools))]
        for r in rows:
            x = left
            if not mobile:
                keys.append(('group', group, None, x, y, 126))
                x += 126 + gap
            spare = (right - x - sum(natural[i] for i in r) - gap * (len(r) - 1)) / len(r)
            for i in r:
                keys.append(('tool', *tools[i], x, y, natural[i] + spare))
                x += natural[i] + spare + gap
            y += high + deep + gap
        y += 10 if mobile else 0
    bottom = y + (4 if mobile else 14)
    v.height = bottom + 40
    v.panel(c)
    body, wall, well = ('#1A2436', '#0E1523', '#070B13') if dark else ('#E4EAF6', '#B9C6E2', '#CBD6EC')
    cap, skirt = ('#26334B', '#141D2D') if dark else ('#FFFFFF', '#AEBCDA')
    v.add(f'<linearGradient id="kb" x2="0" y2="1"><stop stop-color="{body}"/><stop offset="1" stop-color="{wall}"/></linearGradient><linearGradient id="kc" x2="0" y2="1"><stop stop-color="{cap}"/><stop offset="1" stop-color="{cap}" stop-opacity=".82"/></linearGradient>'
          f'<radialGradient id="gl"><stop stop-color="{blue}" stop-opacity=".28"/><stop offset="1" stop-color="{blue}" stop-opacity="0"/></radialGradient><ellipse cx="{W_ / 2}" cy="{v.height / 2}" rx="{W_ * .56:.0f}" ry="{v.height * .56:.0f}" fill="url(#gl)"/>'
          f'<rect x="{edge}" y="32" width="{W_ - 2 * edge}" height="{bottom - 20}" rx="24" fill="{wall}" stroke="{blue}" stroke-opacity=".5"/><rect x="{edge}" y="20" width="{W_ - 2 * edge}" height="{bottom - 20}" rx="24" fill="url(#kb)" stroke="{blue}" stroke-opacity=".55" stroke-width="1.4"/>')
    # the display
    sx, sy, sw, sh = left, 38, right - left, 118 if mobile else 118
    glass, lit = ('#05080F', '#F2F6FF') if dark else ('#0E1729', '#F2F6FF')
    glow, tint = '#FFB454', '#6EA0FF'
    v.add(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="14" fill="{glass}" stroke="{blue}" stroke-opacity=".6"/>')
    v.text(sx + 22, sy + 32, 'Every project is a chord', 15, tint, 'mono')
    for i, (name, tools) in enumerate(chords):
        v.add(f'<g class="sp" style="animation-delay:{i * hold - total if i else 0:.1f}s" opacity="{int(i == 0)}">')
        v.text(sx + 22, sy + 72, name, 30 if mobile else 36, lit, 'bold')
        v.text(sx + 22, sy + 100, '  +  '.join(tools), 15 if mobile else 16.5, glow, 'mono')
        if not mobile:
            v.text(sx + sw - 22, sy + 32, f'{i + 1:02d} / {len(chords)}', 15, tint, 'mono', 'end')
        v.add('</g>')
    if not mobile:  # a level meter, one bar per tool
        for i, n in enumerate(names):
            v.add(f'<rect class="m{i % 5}" x="{sx + sw - 24 - (len(names) - i) * 9}" y="{sy + 58}" width="5" height="42" rx="2.5" fill="{tint}" opacity=".55"/>')
    # the keys
    step = 100 / len(chords)
    css = [f'.sp{{animation:sp {total:.1f}s linear infinite}}@keyframes sp{{0%,{step - .3:.2f}%{{opacity:1}}{step:.2f}%,99.99%{{opacity:0}}100%{{opacity:1}}}}']
    if not mobile:
        css += [f'.m{i}{{transform-box:fill-box;transform-origin:bottom;animation:mt {.7 + i * .17:.2f}s ease-in-out -{i * .3:.1f}s infinite alternate}}' for i in range(5)] + ['@keyframes mt{from{transform:scaleY(.18)}to{transform:scaleY(1)}}']
    v.add(f'<rect x="{left - 8}" y="{168 if mobile else 174}" width="{right - left + 16}" height="{bottom - (178 if mobile else 184)}" rx="14" fill="{well}"/>')
    for n, (kind, name, slug, x, y, w) in enumerate(keys):
        if kind == 'label':
            v.text(x, y, name, 16, c['soft'], 'bold')
            continue
        if kind == 'group':
            v.add(f'<rect x="{x}" y="{y + 4}" width="{w}" height="{high + deep - 4}" rx="11" fill="{blue}"/><rect x="{x}" y="{y + 4}" width="{w}" height="{high + deep - 4}" rx="11" fill="#000" opacity=".45"/><rect x="{x}" y="{y}" width="{w}" height="{high}" rx="11" fill="{blue}"/><rect x="{x + 5}" y="{y + 4}" width="{w - 10}" height="{high - 10}" rx="8" fill="#fff" opacity=".12"/>')
            v.text(x + w / 2, y + high / 2 + 5, name, 16, c['bg'], 'bold', 'middle')
            continue
        used = [i for i, (_, tools) in enumerate(chords) if name in tools]
        mid = x + w / 2
        v.add(f'<rect x="{x:.1f}" y="{y + 4}" width="{w:.1f}" height="{high + deep - 4}" rx="11" fill="{skirt}"/>')
        if used:
            v.add(f'<rect class="g{n}" x="{x - 4:.1f}" y="{y + 2}" width="{w + 8:.1f}" height="{high + deep + 2}" rx="14" fill="{warm}" opacity="0"/>')
        v.add(f'<g class="k{n}"><rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{high}" rx="11" fill="{cap}"/><rect x="{x + 5:.1f}" y="{y + 4}" width="{w - 10:.1f}" height="{high - 10}" rx="8" fill="#fff" opacity="{.05 if dark else .6}"/><rect x="{x + .7:.1f}" y="{y + .7}" width="{w - 1.4:.1f}" height="{high - 1.4}" rx="10.4" fill="none" stroke="{blue}" stroke-opacity="{.3 if dark else .45}" stroke-width="1.2"/>')
        if used:
            v.add(f'<rect class="g{n}" x="{x + .8:.1f}" y="{y + .8}" width="{w - 1.6:.1f}" height="{high - 1.6}" rx="10" fill="{warm}" fill-opacity=".2" stroke="{warm}" stroke-width="2.4" opacity="0"/>')
        if slug:
            v.add(f'<g transform="translate({mid - 13:.1f} {y + 11}) scale(1.08)">{logo(slug, theme)}</g>')
        else:
            v.add(f'<g transform="translate({mid:.1f} {y + 24}) scale(1.25)" fill="{blue}"><path d="M-5-6L6 0L-5 6" fill="none" stroke="{blue}" stroke-width="1.6"/><circle cx="-5" cy="-6" r="3"/><circle cx="6" r="3"/><circle cx="-5" cy="6" r="3"/></g>')
        v.text(mid, y + high - 13, name, size, c['ink'], 'sans', 'middle')
        v.add('</g>')
        if used:
            press, shine = [], []
            for i in used:
                a, b = i * step, (i + 1) * step
                joined, follows = i + 1 in used, i - 1 in used
                if not follows:
                    press += [(a, 0), (a + .5, 1)]
                if not joined:
                    press += [(b - .9, 1), (b - .3, 0)]
            if press[0][0] > 0:
                press.insert(0, (0, 0))
            css.append(f'.k{n}{{animation:k{n} {total:.1f}s linear infinite}}@keyframes k{n}{{' + ''.join(f'{t:.2f}%{{transform:translateY({7 * on}px)}}' for t, on in press) + f'100%{{transform:none}}}}.g{n}{{animation:g{n} {total:.1f}s linear infinite}}@keyframes g{n}{{' + ''.join(f'{t:.2f}%{{opacity:{on}}}' for t, on in press) + '100%{opacity:0}}')
    v.css = ''.join(css)
    return v.render()


# ───────────────────────────── contribution city ─────────────────────────────

def city(weeks, current, longest, updated, mobile=False, theme='dark'):
    """The year as a street plan: weeks run along it, weekdays across it, and height is that day's contributions."""
    c = THEMES[theme]
    ground = '#182233' if theme == 'dark' else '#E9EEF8'
    levels = [ground] + c['shades'][3::-1]
    if mobile:
        weeks = weeks[-26:]
    days = [(w, (date.weekday() + 1) % 7, date, n, level) for w, week in enumerate(weeks) for date, n, level in week]
    peak = max(days, key=lambda d: d[3])
    top_n, active = max(1, peak[3]), [d[3] for d in days if d[3]]
    average = sum(active) / max(1, len(active))
    span = 'six months' if mobile else 'year'
    v = Canvas(480, 560, '') if mobile else Canvas(1000, 540, '')
    v.title = f'The last {span} as a 3D city, one tower per day. Current streak {current} days, longest streak {longest} days, {average:.1f} contributions per active day.'
    v.panel(c)
    figures = [(str(current), 'day streak now' if current != 1 else 'day streak, just begun'), (str(longest), 'days, longest streak'), (f'{average:.1f}', 'per active day')]
    if mobile:
        v.text(28, 50, 'The city so far', 25, c['ink'], 'bold')
        v.text(28, 77, 'Last six months. Height is a square root.', 16, c['soft'])
        for i, (value, label) in enumerate(figures):
            v.text(28 + i * 148, 128, value, 32, c['ink'], 'bold')
            v.wrap(28 + i * 148, 151, label, 15, c['soft'], 128, 19)
        ux, uy, vx, vy, ox, oy, tall = 12.4, 5.2, -9, 7.2, 107, 266, 92
    else:
        v.text(46, 72, 'The city so far', 30, c['ink'], 'bold')
        v.text(47, 100, 'One tower per day. Height is the square root of the count.', 18, c['soft'])
        for i, (value, label) in enumerate(figures):
            v.text(47 + i * 176, 164, value, 40, c['ink'], 'bold')
            v.text(47 + i * 176, 190, label, 16, c['soft'])
        ux, uy, vx, vy, ox, oy, tall = 14.6, 3.9, -8, 6.6, 126, 238, 118

    def at(w, d, h=0):
        return ox + w * ux + d * vx, oy + w * uy + d * vy - h

    def face(points, fill, extra=''):
        return f'<path d="M{"L".join(f"{x:.1f} {y:.1f}" for x, y in points)}z" fill="{fill}"{extra}/>'

    def tone(colour, k):  # mix towards a deep shade, so walls stay coloured in both themes
        deep = c['bg'] if theme == 'dark' else ('#5A2A00' if colour == c['warm'] else '#2C4FA8')
        mix = [round(int(colour[i:i + 2], 16) * k + int(deep[i:i + 2], 16) * (1 - k)) for i in (1, 3, 5)]
        return '#%02X%02X%02X' % tuple(mix)

    n = len(weeks)
    v.add(face([at(-.3, 7.3), at(n + .3, 7.3), at(n + .3, 7.3, -8), at(-.3, 7.3, -8)], tone(ground, .8)),
          face([at(n + .3, -.3), at(n + .3, 7.3), at(n + .3, 7.3, -8), at(n + .3, -.3, -8)], tone(ground, .65)),
          face([at(-.3, -.3), at(n + .3, -.3), at(n + .3, 7.3), at(-.3, 7.3)], c['panel'], f' stroke="{c["line"]}"'))
    for w, d, date, count, level in sorted(days, key=lambda d: d[0] * uy + d[1] * vy):
        colour = c['warm'] if date == peak[2] and count else levels[level]
        h = 4 + (tall - 4) * math.sqrt(count / top_n) if count else 0
        a, b, e, f = (w + .1, d + .1), (w + .9, d + .1), (w + .9, d + .9), (w + .1, d + .9)
        if count:
            v.add(face([at(*f), at(*e), at(*e, h), at(*f, h)], tone(colour, .68)), face([at(*b), at(*e), at(*e, h), at(*b, h)], tone(colour, .48)))
        v.add(face([at(*q, h) for q in (a, b, e, f)], colour))
    month = None
    for w, week in enumerate(weeks):
        date = week[0][0]
        if date.month != month:
            if (month is not None or date.day <= 7) and w < n - 1:
                x, y = at(w, 7.3)
                v.text(x - 6, y + 28, date.strftime('%b'), 15 if mobile else 14, c['soft'], 'mono', 'middle')
            month = date.month
    if active:
        x, y = at(peak[0] + .5, peak[1] + .5, tall)
        label = f'{peak[3]} on {peak[2].day} {peak[2]:%B}'
        half = v.measure(label, 17, 'bold') / 2
        middle = min(x, v.width - 30 - half)
        # Clear every tower the label would otherwise sit on.
        tops = [at(w + .5, d + .5, 4 + (tall - 4) * math.sqrt(count / top_n)) for w, d, _, count, _ in days if count]
        rest = min(b for a, b in tops if abs(a - middle) < half + 16) - 36
        v.add(f'<path d="M{x:.1f} {y - 4:.1f}V{rest + 8:.1f}" stroke="{c["warm"]}" stroke-width="1.5"/><circle class="p" cx="{x:.1f}" cy="{y - 4:.1f}" r="3.5" fill="{c["warm"]}"/>')
        v.text(middle, rest, label, 17, c['ink'], 'bold', 'middle')
    x, y = (28, 532) if mobile else (47, 506)
    v.text(x, y, 'Less', 14, c['soft'])
    for i, colour in enumerate(levels):
        v.add(f'<rect x="{x + 38 + i * 19}" y="{y - 12}" width="14" height="14" rx="3" fill="{colour}"/>')
    v.text(x + 138, y, 'More', 14, c['soft'])
    stamp = f'Updated {updated.day} {updated:%B}'
    v.text(*((v.width - x, y) if mobile else (x + 206, y)), stamp, 14, c['soft'], 'sans', 'end' if mobile else 'start')
    return v.render()


# ───────────────────────────── recognition ─────────────────────────────

AWARDS = [  # kind, title, detail, reference, icon
    ('Commended', 'Letter of Appreciation, MIT Mysore', 'From the Principal, Dr. Murali S., for ERP platforms the campus adopted.', 'MITM/2026/128', 'M-24 -30H12L24 -18V30H-24zM12 -30V-18H24M-12 -6H12M-12 6H12M-12 18H2'),
    ('Certified', 'Google Cybersecurity Professional', 'Completed on Coursera, 11 February 2026.', 'I4I0BFTGQ6G2', 'M0 -34L28 -24V0Q28 24 0 36Q-28 24 -28 0V-24zM-12 0L-3 10L14 -10'),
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

def rosette(c, kind):
    """The interlaced line work used on banknotes and certificates, drawn from its equation."""
    tone, out = c['blue'], ''
    lobes, wobble = ((12, 15), (16, 11), (9, 19))[kind]
    for ring, (radius, depth) in enumerate(((92, wobble), (72, wobble * .8))):
        for turn in range(5):
            pts = []
            for i in range(121):
                a = i * math.tau / 120
                rad = radius + depth * math.sin(lobes * a + turn * math.tau / 5)
                pts.append(f'{rad * math.cos(a):.0f} {rad * math.sin(a):.0f}')
            out += f'<path d="M{"L".join(pts)}z"/>'
        if not ring:
            first, out = out, ''
    return (f'<g fill="none" stroke="{tone}" stroke-width="1"><g class="tu" opacity=".6">{first}</g><g class="tv" opacity=".85">{out}</g></g>'
            f'<circle r="54" fill="{c["bg"]}" stroke="{c["warm"]}" stroke-width="2"/><circle r="48" fill="{c["deep"]}" opacity=".45"/>')


def recognition(c, mobile=False):
    """Two foil cards. The engraving is a family of curves, and light runs across it as the card tilts."""
    dark = c is THEMES['dark']
    v = Canvas(480, 676, '') if mobile else Canvas(1000, 392, '')
    v.title = 'Recognition. ' + ' '.join(f'{a}: {b}. {d} Reference {e}.' for a, b, d, e, _ in AWARDS)
    v.panel(c)
    w, h = (424, 296) if mobile else (440, 312)
    base, edge = (('#16274B', '#0A1326'), '#3E66B4') if dark else (('#FFFFFF', '#DCE6FC'), '#7E9FEA')
    foil = ('#6EA0FF', '#7FE3E0', '#B79BFF', '#FFB454') if dark else ('#1F56E0', '#0FA3B5', '#7A52E8', '#D9771E')
    v.add(f'<linearGradient id="cb" x2=".7" y2="1"><stop stop-color="{base[0]}"/><stop offset="1" stop-color="{base[1]}"/></linearGradient>'
          f'<linearGradient id="fo" gradientUnits="userSpaceOnUse" x2="{w}" y2="{h}">' + ''.join(f'<stop offset="{i / 4:.2f}" stop-color="{foil[i % 4]}"/>' for i in range(5)) + '</linearGradient>'
          '<linearGradient id="sh"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
          f'<radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".26"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient><clipPath id="cc"><rect width="{w}" height="{h}" rx="20"/></clipPath>'
          f'<mask id="ms" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><rect class="sw" x="-260" y="-60" width="240" height="{h + 120}" fill="url(#sh)" transform="skewX(-18)"/></mask>')
    for i, (kind, head, text, ref, icon) in enumerate(AWARDS):
        x, y = (28, 28 + i * 324) if mobile else (40 + i * 480, 40)
        lines = ''
        for n in range(15):  # interfering waves, engraved across the whole card
            pts = [(q * w / 36, h * .5 + (n - 7) * 15 + math.sin(q / (4.6 + i * 1.5) + n * .33) * 30 + math.cos(q / 9 - n * .2) * 22) for q in range(37)]
            lines += 'M' + 'L'.join(f'{a:.0f} {b:.0f}' for a, b in pts)
        sx, sy = w - 92, 98
        seal = rosette(c, i + 1)
        v.add(f'<g transform="translate({x} {y})"><ellipse cx="{w / 2}" cy="{h - 6}" rx="{w * .5:.0f}" ry="34" fill="url(#gl)"/><g class="ca" style="animation-delay:{-i * 2.4}s"><rect width="{w}" height="{h}" rx="20" fill="url(#cb)"/><g clip-path="url(#cc)">'
              f'<path d="{lines}" fill="none" stroke="url(#fo)" stroke-width="1.1" opacity="{.34 if dark else .4}"/><g mask="url(#ms)"><path d="{lines}" fill="none" stroke="url(#fo)" stroke-width="2.2"/><rect width="{w}" height="{h}" fill="{"#fff" if dark else foil[0]}" opacity=".1"/></g></g>'
              f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="19" fill="none" stroke="{edge}" stroke-width="1.6"/>'
              f'<g transform="translate({sx} {sy}) scale(.72)">{seal}<path d="{icon}" fill="none" stroke="{c["ink"]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" transform="scale(.78)"/></g>')
        # a quiet backing keeps the words clear of the engraving
        v.add(f'<path d="M1 {h - 142}H{w - 1}V{h - 20}A19 19 0 0 1 {w - 20} {h - 1}H20A19 19 0 0 1 1 {h - 20}z" fill="{base[1]}" opacity=".86"/><path d="M1 {h - 142}H{w - 1}" stroke="{edge}" stroke-width="1.2" opacity=".7"/>')
        v.text(26, 44, kind, 18, c['warm'], 'bold')
        v.text(26, h - 108, head, 21.5, c['ink'], 'bold')
        end = v.wrap(26, h - 82, text, 16, c['soft'] if dark else c['ink'], w - 52, 21)
        v.text(26, h - 20, ref, 15, c['blue'], 'mono')
        v.add('</g></g>')
    v.css = ('.tu{animation:tu 60s linear infinite}.tv{animation:tu 45s linear infinite reverse}@keyframes tu{to{transform:rotate(360deg)}}'
             f'.sw{{animation:sw 4.8s ease-in-out infinite alternate}}@keyframes sw{{from{{transform:skewX(-18deg) translateX(60px)}}to{{transform:skewX(-18deg) translateX({w + 300}px)}}}}'
             f'.ca{{transform-origin:{w / 2}px {h / 2}px;animation:ca 4.8s ease-in-out infinite alternate}}@keyframes ca{{from{{transform:skewY(-.9deg) scaleX(.985)}}to{{transform:skewY(.9deg) scaleX(.985)}}}}')
    return v.render()


def gather(v, c, spec, faint):
    """Draw a diffusion run: faint curves, then one dot per curve travelling from noise to letters."""
    groups = [''] * 8
    for i, p in enumerate(spec['paths']):
        d = f'M{p[0][0]} {p[0][1]}' + 'l' + ' '.join(f'{b[0] - a[0]} {b[1] - a[1]}' for a, b in zip(p, p[1:]))
        groups[i % 8] += f'<path d="{d}" pathLength="100"/>'
    v.add(f'<g fill="none" stroke-linecap="round" stroke-linejoin="round" stroke="{c["blue"]}" stroke-width=".8" stroke-opacity="{faint}">{"".join(groups)}</g>')
    streams = [g for g in ''.join(groups).split('<path')[1::29]]
    v.add('<g fill="none" stroke-linecap="round" stroke-width="2.2">', *(f'<path class="st" style="animation-delay:{(i * 7 % 26) * .15:.2f}s" stroke="{c["warm"] if i % 6 == 0 else c["blue"]}"{g}' for i, g in enumerate(streams)), '</g>')
    return groups


def closing(c, mobile=False):
    """The header's bookend: a second diffusion run, this time towards an invitation."""
    c = FLOOR['dark' if c is THEMES['dark'] else 'light']
    spec = NAME['end-phone' if mobile else 'end-wide']
    v = Canvas(480, 430, 'Let’s build something that has to work. Write to me.') if mobile else Canvas(1000, 460, 'Let’s build something that has to work. Write to me.')
    v.panel(c)
    W_, H_ = v.width, v.height
    v.add(f'<clipPath id="k"><rect x="2" y="2" width="{W_ - 4}" height="{H_ - 4}" rx="15"/></clipPath><radialGradient id="gl"><stop stop-color="{c["blue"]}" stop-opacity=".2"/><stop offset="1" stop-color="{c["blue"]}" stop-opacity="0"/></radialGradient>'
          f'<linearGradient id="fd" x2="0" y2="1"><stop stop-color="{c["bg"]}" stop-opacity="0"/><stop offset=".5" stop-color="{c["bg"]}" stop-opacity=".9"/><stop offset="1" stop-color="{c["bg"]}"/></linearGradient>'
          f'<g clip-path="url(#k)"><ellipse cx="{W_ / 2}" cy="{spec["y"] - 40}" rx="{W_ / 2}" ry="{H_ * .42:.0f}" fill="url(#gl)"/>')
    groups = gather(v, c, spec, .2 if c['bg'] < '#8' else .26)
    fade = 268 if not mobile else 246
    v.add(f'<rect y="{fade}" width="{W_}" height="{H_ - fade}" fill="url(#fd)"/><g class="nm">')
    v.text(spec['x'], spec['y'], 'Let’s build', spec['size'], c['ink'], 'bold')
    v.add('</g><g fill="none" stroke-linecap="round">', *(f'<g class="dt" style="animation-delay:{i * .09:.2f}s" stroke="{c["warm"] if i == 3 else c["blue"]}" stroke-width="{3 if mobile else 4}">{g}</g>' for i, g in enumerate(groups)), '</g></g>')
    v.css = DIFFUSE
    v.text(W_ / 2, 300 if not mobile else 278, 'something that has to work.', 32 if not mobile else 25, c['blue'], 'bold', 'middle')
    y = 346 if not mobile else 322
    v.add(f'<rect x="{W_ / 2 - 96}" y="{y}" width="192" height="54" rx="12" fill="{c["blue"]}"/>')
    v.text(W_ / 2, y + 35, 'Write to me', 21, c['bg'], 'bold', 'middle')
    return v.render()


# ───────────────────────────── output ─────────────────────────────

def write(folder, files):
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')


def live(numbers, languages, weeks, days):
    files = {f'activity{"-mobile" if m else ""}.{t}.svg': activity(numbers, languages, weeks, m, t) for t in THEMES for m in (False, True)}
    files.update({f'activity-year{"-mobile" if m else ""}.{t}.svg': year_ring(days, m, t) for t in THEMES for m in (False, True)})
    return files


def main():
    files = {}
    for theme, c in THEMES.items():
        for name, draw in (('hero', hero), ('denoise', denoise), ('reel', reel), ('brief', brief), ('blueprint', blueprint), ('start', start), ('whoami', whoami), ('journey', journey), ('studio', studio), ('pipeline', pipeline), ('stack', stack), ('map', connections), ('recognition', recognition), ('closing', closing)):
            files[f'{name}.{theme}.svg'], files[f'{name}-mobile.{theme}.svg'] = draw(c), draw(c, True)
        for n, (heading, line) in enumerate(CHAPTERS, 1):
            files[f'jump-{n}.{theme}.svg'] = jump(c, n, heading)
            files[f'chapter-{n}.{theme}.svg'], files[f'chapter-{n}-mobile.{theme}.svg'] = chapter(c, n, heading, line), chapter(c, n, heading, line, True)
        for heading, n in EXTRAS:
            files[f'jump-{n}.{theme}.svg'] = jump(c, n, heading)
        for m in ('', '-mobile'):
            files[f'visitors{m}.{theme}.svg'] = subhead(c, 'Who’s reading?', 'Pick a door. The page opens the part made for you.', bool(m))
            files.update({f'door-{slug}{m}.{theme}.svg': door(c, slug, bool(m)) for slug in DOORS})
            files[f'workshop{m}.{theme}.svg'] = subhead(c, 'More from the workshop', 'Side projects, tools and private work', bool(m))
        for slug in SYSTEMS:
            files[f'system-{slug}.{theme}.svg'], files[f'system-{slug}-mobile.{theme}.svg'] = system(c, slug), system(c, slug, True)
        files.update({f'product-{slug}.{theme}.svg': product(c, slug) for slug in SHIPPED})
        files.update({f'project-{slug}.{theme}.svg': card(c, slug) for slug in PROJECTS if slug not in SYSTEMS and slug not in SHIPPED})
        files.update({f'link-{slug}.{theme}.svg': link(c, slug) for slug in LINKS})
    write(OUT, files)
    print(f'Drew {len(files)} panels.')


if __name__ == '__main__':
    main()
