#!/usr/bin/env python3
"""Draw the profile's artwork: the contribution fingerprint, activity strip and project rows.

The fingerprint has 371 ridge strokes, ordered from the core outwards. Each stroke is
one day, newest at the core, and its weight is that day's contribution count. The ridge
geometry is synthetic (it is nobody's real fingerprint) and lives in identity.json with
the outlined type, so the SVGs need no web fonts, scripts or image services.

Typefaces: Redaction and Geist Mono, both SIL Open Font License 1.1.

refresh_stats.py calls live() with fresh GitHub data. Run this file directly to
redraw the project rows after editing PROJECTS:  python tools/identity.py
"""
import json
import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'assets' / 'work'
KIT = json.loads((Path(__file__).with_name('identity.json')).read_text(encoding='utf-8'))

THEMES = {
    'dark': dict(ink='#F0F6FC', soft='#9198A1', line='#30363D', mark='#FF6A3D', shades=['#F0F6FC', '#A6ADB6', '#6E7681', '#484F58', '#30363D']),
    'light': dict(ink='#1F2328', soft='#59636E', line='#D1D9E0', mark='#D4400F', shades=['#1F2328', '#59636E', '#8C959F', '#B7BFC8', '#D1D9E0']),
}

# slug, name, what it does, status
PROJECTS = [
    ('uniconv', 'UniConv', 'Converts files in the browser, not on a server', 'Live'),
    ('nodue', 'NoDue Portal', 'Student clearance without the paper signatures', 'On campus'),
    ('acadops', 'AcadOps ERP', 'Academic operations with role-based access', 'Live'),
    ('placepro', 'MITM PlacePro', 'Placement drives, eligibility and hiring', 'On campus'),
    ('jnanashodha', 'Jnanashodha', 'Ph.D. admissions through to thesis review', 'Live'),
    ('route', 'Route Resilience', 'Finds the way out when roads flood', 'ISRO finalist'),
    ('petcommunity', 'PetCommunity', 'Pet matching and verified vets', 'Vovalyx'),
]


class Canvas:
    """A transparent SVG whose text is outlined from the bundled glyphs."""

    def __init__(self, width, height, title, css=''):
        self.width, self.height, self.title, self.css = width, height, title, css
        self.body, self.used = [], {}

    def add(self, markup):
        self.body.append(markup)

    @staticmethod
    def measure(value, size, font='mono', track=0):
        kit, total = KIT[font], 0
        for i, ch in enumerate(value):
            total += kit['space'] if ch == ' ' else kit['glyphs'][ch][0]
            total += kit['kern'].get(value[i:i + 2], 0) + track
        return total * size / 1000

    def text(self, x, y, value, size, fill, font='mono', anchor='start', track=0):
        if anchor == 'end':
            x -= self.measure(value, size, font, track)
        kit, pen, out = KIT[font], 0, []
        for i, ch in enumerate(value):
            if ch == ' ':
                pen += kit['space'] + track
                continue
            ref = f'{font[0]}{ord(ch):x}'
            self.used[ref] = kit['glyphs'][ch][1]
            out.append(f'<use href="#{ref}" x="{pen}"/>')
            pen += kit['glyphs'][ch][0] + kit['kern'].get(value[i:i + 2], 0) + track
        self.add(f'<g transform="translate({x:.1f} {y:.1f}) scale({size / 1000:g})" fill="{fill}">{"".join(out)}</g>')

    def render(self):
        defs = ''.join(f'<path id="{k}" d="{d}"/>' for k, d in sorted(self.used.items()))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
                f'viewBox="0 0 {self.width} {self.height}" role="img" aria-labelledby="t"><title id="t">{escape(self.title)}</title>'
                f'<style>{self.css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
                f'<defs>{defs}</defs>{"".join(self.body)}</svg>\n')


# ───────────────────────────── fingerprint ─────────────────────────────

PRINT_CSS = (
    '.d{animation:ink .9s ease-out backwards}@keyframes ink{from{opacity:0}}'
    '.s{animation:scan 9s cubic-bezier(.45,0,.55,1) 3.4s infinite backwards}'
    '@keyframes scan{0%{transform:translateY(-90px)}55%,100%{transform:translateY(480px)}}'
    '.n{animation:now 2.8s ease-in-out 3.4s infinite}@keyframes now{50%{opacity:.35}}'
)
BANDS = 28


def fingerprint(c, days, x, y, scale):
    """days: contribution counts, newest first."""
    ridges = KIT['ridges']
    quiet, bands = [], [[] for _ in range(BANDS)]
    for i, d in enumerate(ridges):
        n = days[i] if i < len(days) else 0
        if i == 0:
            continue
        if n:
            weight = 2.1 + min(3.2, math.log2(1 + n) * .5)
            bands[i * BANDS // len(ridges)].append(f'<path d="{d}" stroke-width="{weight:.1f}"/>')
        else:
            quiet.append(d)
    faint = f'<path d="{"".join(quiet)}"/>'
    out = (f'<g transform="translate({x} {y}) scale({scale})" fill="none" stroke-linecap="round" stroke-linejoin="round">'
           f'<defs><linearGradient id="b" x2="0" y2="1"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".8" stop-color="#fff"/>'
           f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
           f'<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="300" height="390"><rect class="s" y="-90" width="300" height="90" fill="url(#b)"/></mask></defs>'
           f'<g stroke="{c["soft"]}" stroke-width="1.2" stroke-opacity=".5">{faint}</g>'
           f'<g stroke="{c["ink"]}" stroke-width="1.5" mask="url(#m)">{faint}</g><g stroke="{c["ink"]}">')
    # The year inks in from the edge, and today lands last at the core.
    for b in range(BANDS - 1, -1, -1):
        if bands[b]:
            out += f'<g class="d" style="animation-delay:{(BANDS - 1 - b) * .08:.2f}s">{"".join(bands[b])}</g>'
    today = 2.6 + min(2.7, math.log2(1 + (days[0] if days else 0)) * .5)
    return out + f'</g><path class="n" d="{ridges[0]}" stroke="{c["mark"]}" stroke-width="{today:.1f}"/></g>'


def hero(c, days, total, mobile=False):
    title = (f'Bhavish S. Break it to understand it. Then secure it. Beside the name, a fingerprint drawn from '
             f'{total:,} GitHub contributions in the past year.')
    if mobile:
        v = Canvas(400, 610, title, PRINT_CSS)
        v.text(8, 78, 'Bhavish S', 88, c['ink'], 'display', track=-22)
        v.text(10, 122, 'Break it to understand it.', 27, c['ink'], 'display')
        v.text(10, 154, 'Then secure it.', 27, c['ink'], 'display')
        v.add(fingerprint(c, days, 60, 180, .94))
        v.text(10, 578, f'{total:,} contributions. One year. One print.', 14, c['soft'])
        v.add(f'<circle cx="15" cy="598" r="4" fill="{c["mark"]}"/>')
        v.text(26, 603, 'today', 14, c['soft'])
        return v.render()
    v = Canvas(1000, 460, title, PRINT_CSS)
    v.text(0, 196, 'Bhavish S', 150, c['ink'], 'display', track=-26)
    v.text(6, 256, 'Break it to understand it.', 36, c['ink'], 'display')
    v.text(6, 300, 'Then secure it.', 36, c['ink'], 'display')
    v.text(6, 400, f'{total:,} contributions. One year. One print.', 15.5, c['soft'])
    v.add(f'<circle cx="11" cy="423" r="4.5" fill="{c["mark"]}"/>')
    v.text(24, 428, 'today', 15.5, c['soft'])
    v.add(fingerprint(c, days, 650, 8, 1.14))
    return v.render()


# ───────────────────────────── activity strip ─────────────────────────────

def strip(c, facts, languages, mobile=False):
    """facts: [(value, label)] x4; languages: [(name, share)] with shares summing to 1."""
    title = 'Past year: ' + ', '.join(f'{v} {k}' for v, k in facts) + '. Languages: ' + ', '.join(
        f'{n} {100 * s:.1f}%' for n, s in languages)
    width = 400 if mobile else 1000
    v = Canvas(width, 330 if mobile else 214, title)
    cols = 2 if mobile else 4
    for i, (value, label) in enumerate(facts):
        x, y = (i % cols) * width / cols + 2, 52 + (i // cols) * 92
        v.text(x, y, value, 50 if mobile else 56, c['ink'], 'display')
        v.text(x + 1, y + 26, label, 14 if mobile else 15.5, c['soft'])
    y = 218 if mobile else 132
    x, gap = 0, 4
    span = width - gap * (len(languages) - 1)
    for i, (name, share) in enumerate(languages):
        w = span * share
        v.add(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="10" fill="{c["shades"][i]}"/>')
        x += w + gap
    x, row = 0, 0
    size = 14 if mobile else 15.5
    for i, (name, share) in enumerate(languages):
        label = f'{name} {100 * share:.1f}%'
        w = 18 + v.measure(label, size)
        if x + w > width:
            x, row = 0, row + 1
        ly = y + 40 + row * 25
        v.add(f'<rect x="{x:.1f}" y="{ly - 10}" width="10" height="10" fill="{c["shades"][i]}"/>')
        v.text(x + 18, ly, label, size, c['soft'])
        x += w + (22 if mobile else 34)
    return v.render()


# ───────────────────────────── project rows ─────────────────────────────

# Each mark is a 44-unit drawing of what the project does. {m} is the accent colour.
MARKS = {
    'uniconv': '<path d="M5 9h15v26H5z"/><circle cx="33" cy="22" r="9"/><path d="M20 22h4"/><circle class="go" cx="20" cy="22" r="2.6" fill="{m}" stroke="none"/>',
    'nodue': '<path d="M5 12l4 4 7-8M5 25l4 4 7-8M23 13h16M23 26h16"/><path d="M5 38l4 4 7-8" stroke="{m}" class="tick" pathLength="1"/><path d="M23 39h16"/>',
    'acadops': '<path d="M22 13v9M8 31v-9h28v9M22 22v9"/><circle cx="22" cy="8" r="5"/><circle cx="8" cy="36" r="5"/><circle cx="36" cy="36" r="5"/><circle class="bl" cx="22" cy="36" r="5" fill="{m}" stroke="{m}"/>',
    'placepro': '<circle cx="16" cy="22" r="12"/><circle cx="28" cy="22" r="12"/><path class="bl" d="M22 11.6a12 12 0 0 1 0 20.8a12 12 0 0 1 0-20.8z" fill="{m}" stroke="none"/>',
    'jnanashodha': '<path d="M4 8q9-3 18 3q9-6 18-3v26q-9-3-18 3q-9-6-18-3z"/><path class="bl" d="M22 11v26" stroke="{m}" stroke-width="2.6"/>',
    'route': '<path d="M5 36L19 24" /><path d="M23 20L39 7" stroke-dasharray="2 5"/><path class="tick" pathLength="1" d="M19 24L33 32L39 7" stroke="{m}"/><circle cx="5" cy="36" r="3"/><circle cx="19" cy="24" r="3"/><circle cx="33" cy="32" r="3"/><circle cx="39" cy="7" r="3"/>',
    'petcommunity': '<circle cx="9" cy="20" r="4"/><circle cx="17" cy="10" r="4"/><circle cx="28" cy="10" r="4"/><circle cx="36" cy="20" r="4"/><path class="bl" d="M22 21c6 0 11 7 11 12s-6 5-11 3c-5 2-11 2-11-3s5-12 11-12z" fill="{m}" stroke="none"/>',
}
ROW_CSS = (
    '.bl{animation:bl 4s ease-in-out infinite}@keyframes bl{50%{opacity:.3}}'
    '.go{animation:go 4s ease-in-out infinite}@keyframes go{0%,15%{transform:translateX(-9px)}60%,100%{transform:translateX(13px)}}'
    '.tick{stroke-dasharray:1;animation:tick 4s ease-in-out infinite}@keyframes tick{0%{stroke-dashoffset:1}35%,90%{stroke-dashoffset:0}100%{stroke-dashoffset:-1}}'
)


def project_row(c, slug, name, what, status, mobile=False):
    title = f'{name}: {what}. {status}.'
    width, height = (400, 104) if mobile else (1000, 92)
    v = Canvas(width, height, title, ROW_CSS)
    v.add(f'<path d="M0 {height - .5}H{width}" stroke="{c["line"]}"/>')
    mark = MARKS[slug].replace('{m}', c['mark'])
    v.add(f'<g transform="translate({2 if mobile else 4} {18 if mobile else 23})" fill="none" stroke="{c["ink"]}" '
          f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{mark}</g>')
    if mobile:
        v.text(64, 42, name, 30, c['ink'], 'display')
        v.text(64, 66, what, 11.8, c['soft'])
        v.text(64, 86, status, 11.8, c['ink'])
    else:
        v.text(80, 57, name, 37, c['ink'], 'display')
        v.text(372, 54, what, 15.5, c['soft'])
        v.text(966, 54, status, 15.5, c['ink'], anchor='end')
    ax, ay = (380, 26) if mobile else (984, 42)
    v.add(f'<path d="M{ax} {ay + 11}l11-11m-9 0h9v9" fill="none" stroke="{c["ink"]}" stroke-width="1.6"/>')
    return v.render()


# ───────────────────────────── output ─────────────────────────────

def live(days, total, facts, languages):
    """Every card that depends on GitHub data, keyed by file name in assets/stats/."""
    out = {}
    for theme, c in THEMES.items():
        for suffix, mobile in (('', False), ('-mobile', True)):
            out[f'print{suffix}.{theme}.svg'] = hero(c, days, total, mobile)
            out[f'strip{suffix}.{theme}.svg'] = strip(c, facts, languages, mobile)
    return out


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    for theme, c in THEMES.items():
        for slug, name, what, status in PROJECTS:
            (WORK / f'{slug}.{theme}.svg').write_text(project_row(c, slug, name, what, status), encoding='utf-8')
            (WORK / f'{slug}-mobile.{theme}.svg').write_text(project_row(c, slug, name, what, status, True), encoding='utf-8')
    print(f'Drew {len(PROJECTS)} project rows.')


if __name__ == '__main__':
    main()
