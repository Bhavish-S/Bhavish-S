#!/usr/bin/env python3
"""Draw the tower: the building that is this profile, one SVG per storey.

Dark theme is night and light theme is day. The lift, with Bhavish in it, calls at each
storey as the reader scrolls down to it.

    python tools/tower.py            redraw storeys, posters and vault keys
    live(...)                        storeys that show GitHub numbers (refresh_stats.py)
    guest_floor(...)                 the visitors' windows (light_windows.py)

Type is outlined from Redaction and Geist Mono, both SIL Open Font License 1.1.
"""
import json
import math
import random
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets' / 'tower'
KIT = json.loads(Path(__file__).with_name('type.json').read_text(encoding='utf-8'))

CREAM, INK, BRICK, BRICK2, HOT = '#F3E6CB', '#1D1B26', '#B4533A', '#8F3D2B', '#FF7A3D'
GOLD, TEAL, NAVY, OX, SKIN, WOOD = '#F2B544', '#1F6F6B', '#22335C', '#7C2D3A', '#C98A5E', '#8A5A3B'
SCREEN = '#7FE3C8'
THEMES = {
    'dark': dict(night=True, text='#F0F6FC', soft='#9198A1', shade=.36, glass='#101B33', metal='#5B6478'),
    'light': dict(night=False, text='#1F2328', soft='#59636E', shade=0, glass='#A9D8E6', metal='#7A8496'),
}
W, H = 1000, 400
X0, X1, SHAFT0, SHAFT1 = 40, 960, 846, 936
FLOOR_Y = 372


class Canvas:
    def __init__(self, width, height, title, css=''):
        self.width, self.height, self.title, self.css, self.body, self.used = width, height, title, css, [], {}

    def add(self, *markup):
        self.body.extend(markup)

    @staticmethod
    def measure(value, size, font='mono'):
        kit = KIT[font]
        return size / 1000 * sum((kit['space'] if ch == ' ' else kit['glyphs'][ch][0]) + kit['kern'].get(value[i:i + 2], 0)
                                 for i, ch in enumerate(value))

    def text(self, x, y, value, size, fill, font='mono', anchor='start', extra=''):
        shift = {'start': 0, 'middle': .5, 'end': 1}[anchor]
        x -= shift * self.measure(value, size, font)
        kit, pen, out = KIT[font], 0, []
        for i, ch in enumerate(value):
            if ch == ' ':
                pen += kit['space']
                continue
            ref = f'{font[0]}{ord(ch):x}'
            self.used[ref] = kit['glyphs'][ch][1]
            out.append(f'<use href="#{ref}" x="{pen}"/>')
            pen += kit['glyphs'][ch][0] + kit['kern'].get(value[i:i + 2], 0)
        self.add(f'<g transform="translate({x:.1f} {y:.1f}) scale({size / 1000:g})" fill="{fill}" {extra}>{"".join(out)}</g>')

    def render(self):
        defs = ''.join(f'<path id="{k}" d="{d}"/>' for k, d in sorted(self.used.items()))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" viewBox="0 0 {self.width} {self.height}" '
                f'role="img" aria-labelledby="t"><title id="t">{escape(self.title)}</title><style>{CSS}{self.css}'
                f'@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style><defs>{defs}</defs>{"".join(self.body)}</svg>\n')


CSS = (
    '.bl{animation:bl 3s ease-in-out infinite}@keyframes bl{50%{opacity:.25}}'
    '.bob{animation:bob 2.6s ease-in-out infinite}@keyframes bob{50%{transform:translateY(-3px)}}'
    '.sp{animation:sp 14s linear infinite;transform-box:fill-box;transform-origin:center}@keyframes sp{to{transform:rotate(360deg)}}'
    '.sway{animation:sway 5s ease-in-out infinite;transform-box:fill-box;transform-origin:50% 100%}@keyframes sway{0%,100%{transform:rotate(-5deg)}50%{transform:rotate(6deg)}}'
    '.type{animation:type .5s ease-in-out infinite alternate}@keyframes type{to{transform:translateY(3px)}}'
)


# ───────────────────────────── small parts ─────────────────────────────

def rect(x, y, w, h, fill, rx=0, extra=''):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}"{f" rx={chr(34)}{rx}{chr(34)}" if rx else ""} {extra}/>'


def circle(x, y, r, fill, extra=''):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" {extra}/>'


def path(d, fill='none', stroke='', width=2, extra=''):
    s = f' stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"' if stroke else ''
    return f'<path d="{d}" fill="{fill}"{s} {extra}/>'


def group(x, y, *parts, cls='', scale=1):
    inner = f'<g class="{cls}">{"".join(parts)}</g>' if cls else ''.join(parts)
    return f'<g transform="translate({x} {y})' + (f' scale({scale})' if scale != 1 else '') + f'">{inner}</g>'


def person(x, y, shirt, hair='#2B2024', skin=SKIN, seated=False, flip=False, trousers='#2C3A55', glasses=False):
    """Feet (or seat base) at x, y. About 104 units tall standing."""
    p = ''
    if seated:
        p += path('M0 -38H24V-4', stroke=trousers, width=13) + path('M24 -2h9', stroke=INK, width=7)
        p += path('M-2 -44V-70', stroke=shirt, width=24) + f'<g class="type">{path("M2 -68L18 -52L36 -54", stroke=shirt, width=8)}{circle(38, -54, 4.5, skin)}</g>'
        hy = -98
    else:
        p += path('M-6 -46V-4M7 -46V-4', stroke=trousers, width=11) + path('M-6 -2h6M7 -2h6', stroke=INK, width=7)
        p += path('M0 -52V-72', stroke=shirt, width=25) + path('M-13 -76L-17 -48M13 -76L17 -48', stroke=shirt, width=7)
        p += circle(-17, -44, 4, skin) + circle(17, -44, 4, skin)
        hy = -99
    p += rect(-4, hy + 8, 8, 10, skin) + circle(0, hy, 12.5, skin)
    p += path(f'M-13 {hy + 1}C-15 {hy - 18} 15 {hy - 19} 13 {hy - 1}C8 {hy - 7} -2 {hy - 8} -6 {hy - 7}C-9 {hy - 5} -10 {hy - 1} -13 {hy + 1}z', hair)
    p += circle(5, hy + 1, 1.5, INK) + circle(10, hy + 1, 1.5, INK)
    if glasses:
        p += path(f'M1 {hy - 2}h7v6h-7zM8 {hy}h2M10 {hy - 2}h4', stroke=INK, width=1.4)
    return f'<g transform="translate({x} {y}){" scale(-1 1)" if flip else ""}">{p}</g>'


def cat(x, y, fill='#2A2530', flip=False):
    return (f'<g transform="translate({x} {y}){" scale(-1 1)" if flip else ""}">'
            + f'<g class="sway">{path("M-15 -4C-32 -6 -30 -26 -22 -30", stroke=fill, width=5)}</g>'
            + path('M-17 0C-19 -22 -2 -26 8 -20L14 0z', fill) + circle(10, -26, 9.5, fill)
            + path('M2 -31L3 -42L10 -35zM11 -35L18 -42L18 -30z', fill) + circle(8, -27, 1.6, GOLD) + circle(14, -27, 1.6, GOLD) + '</g>')


def plant(x, y, pot=BRICK):
    leaf = '#3F7D4E'
    return (f'<g transform="translate({x} {y})"><g class="sway">' + path('M0 -22C-4 -50 -22 -56 -30 -54C-28 -40 -14 -32 0 -24', leaf)
            + path('M0 -22C2 -58 16 -72 26 -72C28 -52 14 -34 0 -24', '#569C62') + path('M0 -22C-6 -64 -2 -82 2 -88C10 -70 8 -40 0 -22', leaf)
            + '</g>' + path('M-14 -26H14L10 0H-10z', pot) + '</g>')


def lamp(c, x, length, spread=95, reach=210, col='#FFD98A'):
    cone = path(f'M{x - 20} {length + 40}L{x - spread} {length + reach}H{x + spread}L{x + 20} {length + 40}z', col, extra=f'opacity="{.2 if c["night"] else .07}"')
    return cone + path(f'M{x} 16V{length + 16}', stroke=INK, width=2.5) + path(f'M{x - 24} {length + 40}A24 24 0 0 1 {x + 24} {length + 40}z', INK) + circle(x, length + 42, 7, col)


def window(c, x, y, w, h, seed=1):
    r = random.Random(seed)
    out = rect(x - 6, y - 6, w + 12, h + 12, CREAM) + rect(x, y, w, h, c['glass'])
    if c['night']:
        out += ''.join(circle(x + r.random() * (w - 8) + 4, y + r.random() * (h * .6) + 4, r.choice([1, 1.4, 2]), '#fff', 'opacity=".8"') for _ in range(16))
    else:
        out += path(f'M{x + w * .15} {y + h * .4}a14 14 0 0 1 26 -6a12 12 0 0 1 20 6z', '#fff')
    px, sky = x, ''
    while px < x + w - 1:
        bw = min(r.randint(14, 28), x + w - px)
        bh = r.randint(int(h * .15), int(h * .42))
        sky += rect(px, y + h - bh, bw, bh, '#1B2C4E' if c['night'] else '#7FB6C6')
        if c['night'] and bw > 13:
            sky += ''.join(rect(px + 4 + 7 * (k % 2), y + h - bh + 6 + 9 * (k // 2), 3, 4, GOLD) for k in range(4) if r.random() < .6 and bh > 24)
        px += bw
    return out + sky + path(f'M{x + w / 2} {y}V{y + h}M{x} {y + h / 2}H{x + w}', stroke=CREAM, width=4)


def frame_pic(x, y, w, h, bg, inner=''):
    return rect(x, y, w, h, WOOD) + rect(x + 5, y + 5, w - 10, h - 10, bg) + f'<g transform="translate({x} {y})">{inner}</g>'


def table(x, y, w, h, col=WOOD):
    return rect(x, y, w, 9, col) + path(f'M{x + 10} {y + 9}V{y + h}M{x + w - 10} {y + 9}V{y + h}', stroke=col, width=6)


def chair(x, y, col=OX):
    return path(f'M{x - 16} {y - 34}H{x + 16}M{x} {y - 34}V{y - 8}M{x - 16} {y - 4}L{x} {y - 12}L{x + 16} {y - 4}M{x - 18} {y - 38}V{y - 82}', stroke=col, width=7)


# ───────────────────────────── the building ─────────────────────────────

def lift(c, index):
    """Browsers start each picture's clock when it scrolls into view, so every storey runs
    its own 12s visit: the lift arrives from above, waits, then heads down to the next."""
    css = (f'.lift{{animation:lift 12s cubic-bezier(.45,0,.4,1) {.4 + 2.5 * (index % 2):.1f}s infinite backwards}}'
           '@keyframes lift{0%{transform:translateY(-385px)}14%,62%{transform:translateY(0)}76%,100%{transform:translateY(385px)}}')
    x, w = SHAFT0, SHAFT1 - SHAFT0
    shaft = (f'<clipPath id="sh"><rect x="{x}" y="0" width="{w}" height="{H}"/></clipPath>' + rect(x, 0, w, H, '#14131C')
             + path(f'M{x + 8} 0V{H}M{x + w - 8} 0V{H}', stroke='#3A3A4A', width=3)
             + ''.join(path(f'M{x + 8} {yy}H{x + w - 8}', stroke='#2A2937', width=2) for yy in range(20, H, 40)))
    car = (path(f'M{x + w / 2} -420V{FLOOR_Y - 150}', stroke='#6A6A7C', width=3) + rect(x + 6, FLOOR_Y - 150, w - 12, 150, GOLD)
           + rect(x + 13, FLOOR_Y - 142, w - 26, 134, '#FFE7B0') + rect(x + 13, FLOOR_Y - 60, w - 26, 3, '#E2BE73')
           + person(x + w / 2, FLOOR_Y - 9, HOT, glasses=True) + rect(x + 6, FLOOR_Y - 150, w - 12, 12, WOOD))
    return css, shaft + f'<g clip-path="url(#sh)"><g class="lift">{car}</g></g>'


def storey(c, index, number, name, purpose, title, wall, dado, back, front='', texts=(), css=''):
    lift_css, shaft = lift(c, index)
    v = Canvas(W, H, title, lift_css + css)
    ix, iw = X0 + 26, SHAFT0 - X0 - 26 - 18
    v.add(rect(ix, 14, iw, FLOOR_Y - 14, wall))
    if dado:
        v.add(rect(ix, 262, iw, FLOOR_Y - 262, dado), rect(ix, 258, iw, 6, CREAM, extra='opacity=".55"'))
    v.add(back)
    if c['shade']:
        v.add(rect(ix, 14, iw, FLOOR_Y - 14, '#0A0D24', extra=f'opacity="{c["shade"]}"'))
    v.add(front, shaft)
    # Brickwork, slabs and shaft frame.
    for bx, bw in ((X0, 26), (SHAFT0 - 18, 18), (SHAFT1, 24)):
        v.add(rect(bx, 0, bw, H, BRICK))
        v.add(''.join(path(f'M{bx} {yy}h{bw}M{bx + (bw * .35 if (yy // 16) % 2 else bw * .7):.1f} {yy}v16', stroke=BRICK2, width=1.6) for yy in range(0, H, 16)))
    v.add(rect(X0 - 8, 0, X1 - X0 + 16, 15, CREAM), rect(X0 - 8, 13, X1 - X0 + 16, 4, '#CDB98F'))
    v.add(rect(X0 - 8, FLOOR_Y, SHAFT0 - X0 + 8, 24, CREAM), rect(X0 - 8, FLOOR_Y, SHAFT0 - X0 + 8, 5, WOOD), rect(SHAFT1, FLOOR_Y, 32, 24, CREAM))
    # Storey sign.
    v.add(rect(84, 34, 292, 74, INK), rect(88, 38, 284, 66, 'none', extra=f'stroke="{GOLD}" stroke-width="1.5"'), rect(88, 38, 54, 66, GOLD))
    v.text(115, 87, number, 46, INK, 'display', 'middle')
    v.text(156, 70, name, min(27, 27 * 204 / Canvas.measure(name, 27, 'display')), CREAM, 'display')
    v.text(156, 92, purpose, 13, GOLD)
    for args in texts:
        v.text(*args)
    return v.render()


def skyline_roof(c):
    v = Canvas(W, 520, 'The tower at night. A rooftop sign reads Bhavish S, security minded, builder by design.' if c['night']
               else 'The tower by day. A rooftop sign reads Bhavish S, security minded, builder by design.',
               '.fl{animation:fl 7s linear infinite}@keyframes fl{0%,41%,43%,46%,100%{opacity:1}42%,45%{opacity:.35}}'
               '.dr{animation:dr 60s linear infinite alternate}@keyframes dr{to{transform:translateX(150px)}}'
               '.st{animation:st 11s ease-in 2s infinite backwards}@keyframes st{0%{transform:translate(0,0);opacity:0}2%{opacity:1}9%,100%{transform:translate(-300px,130px);opacity:0}}'
               '.pl{animation:pl 38s linear infinite}@keyframes pl{from{transform:translateX(-160px)}to{transform:translateX(1160px)}}')
    r = random.Random(5)
    if c['night']:
        v.add(''.join(circle(r.random() * W, r.random() * 300, r.choice([1, 1.3, 2]), '#fff', f'class="bl" style="animation-delay:-{r.random() * 3:.1f}s"' if r.random() < .4 else 'opacity=".7"') for _ in range(90)))
        v.add(circle(838, 98, 54, '#F6E7B8'), circle(820, 84, 9, '#E2CF97'), circle(856, 112, 13, '#E2CF97'), circle(846, 74, 6, '#E2CF97'))
        v.add(f'<g class="st">{path("M640 40l46 -20", stroke="#fff", width=2.5)}</g>')
        far, near = '#18233D', '#22304F'
    else:
        v.add(f'<g class="sp">{"".join(path(f"M838 98L{838 + 92 * math.cos(a * .5236):.0f} {98 + 92 * math.sin(a * .5236):.0f}", stroke=GOLD, width=5) for a in range(12))}</g>', circle(838, 98, 74, '#fff'), circle(838, 98, 54, GOLD))
        cloud = lambda x, y, s: group(x, y, path('M0 0a24 24 0 0 1 40 -22a30 30 0 0 1 54 4a20 20 0 0 1 22 18z', '#D5E7EF'), scale=s)
        v.add(f'<g class="dr">{cloud(60, 120, 1.2)}{cloud(520, 70, .9)}</g>')
        far, near = '#D3E3EA', '#B4CEDA'
    # A small plane tows the welcome banner.
    v.add('<g class="pl">', path('M0 40h52q14 0 16 8q-2 8 -16 8h-40q-10 -2 -12 -16z', HOT), path('M22 50l-10 18h12l16 -18zM2 40l-8 -14h9l9 14z', BRICK2), path('M0 50h-24', stroke=c['soft'], width=1.5), rect(-250, 36, 226, 28, CREAM))
    v.text(-137, 55, 'come in, look around', 14.5, INK, anchor='middle')
    v.add('</g>')
    v.add('<defs><linearGradient id="fg" x2="0" y2="1"><stop offset=".72" stop-color="#fff"/><stop offset=".88" stop-color="#fff" stop-opacity="0"/></linearGradient><mask id="fm" maskUnits="userSpaceOnUse" x="0" y="0" width="1000" height="520"><rect width="1000" height="520" fill="url(#fg)"/></mask></defs><linearGradient id="fs"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".12" stop-color="#fff"/><stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient><mask id="fn" maskUnits="userSpaceOnUse" x="0" y="0" width="1000" height="520"><rect width="1000" height="520" fill="url(#fs)"/></mask><g mask="url(#fn)"><g mask="url(#fm)">')
    for base, col, seed in ((330, far, 3), (390, near, 9)):
        r, x, d = random.Random(seed), 0, ''
        while x < W:
            bw, bh = r.randint(34, 78), r.randint(20, 120)
            d += rect(x, base - bh, min(bw, W - x) + .5, 520 - base + bh, col)
            if c['night']:
                d += ''.join(rect(x + 8 + 12 * (k % 3), base - bh + 12 + 16 * (k // 3), 4, 6, GOLD, extra='opacity=".75"') for k in range(12) if r.random() < .3 and bw > 44)
            x += bw
        v.add(d)
    v.add('</g></g>')
    # Roof deck, water tank, dish, washing line and the sign on its scaffold.
    v.add(path('M206 452V276M786 452V276M206 276H786M206 360H786M206 452L350 276M350 452L500 276M500 452L640 276M640 452L786 276', stroke=c['metal'], width=4))
    v.add(rect(150, 128, 700, 176, INK, 10), rect(158, 136, 684, 160, 'none', 6, f'stroke="{GOLD}" stroke-width="2"'))
    for i in range(24):
        v.add(circle(172 + i * 28.5, 146, 3.4, GOLD, f'class="bl" style="animation-delay:-{i % 3}s"'), circle(172 + i * 28.5, 286, 3.4, GOLD, f'class="bl" style="animation-delay:-{(i + 1) % 3}s"'))
    if c['night']:
        v.text(500, 250, 'Bhavish S', 124, HOT, 'display', 'middle', f'opacity=".35" stroke="{HOT}" stroke-width="70" stroke-linejoin="round"')
    v.text(500, 250, 'Bhavish S', 124, '#FFE9CF', 'display', 'middle', 'class="fl"')
    v.text(500, 274, 'SECURITY MINDED. BUILDER BY DESIGN.', 17, GOLD, anchor='middle')
    v.add(path('M78 452V404M134 452V404M78 440L134 412', stroke=INK, width=5), rect(64, 330, 84, 76, WOOD), path('M58 332L106 296L154 332z', BRICK2), path('M64 352H148M64 384H148', stroke='#5C3A25', width=3))
    v.add(path('M886 452V392', stroke=c['metal'], width=7), group(886, 388, path('M-38 -22A40 40 0 0 0 26 24z', CREAM), path('M-6 0L-2 -34', stroke=c['metal'], width=4), circle(-2, -36, 5, HOT, 'class="bl"')))
    v.add(path('M238 452V398M420 452V398M238 402Q330 420 420 402', stroke=c['metal'], width=3), path('M262 408h26v34h-26z', TEAL), path('M306 412h34l-4 30h-26z', GOLD), path('M362 410h24v26h-24z', OX))
    v.add(cat(560, 453), person(700, 453, HOT, glasses=True), path('M716 408L738 380', stroke=SKIN, width=6), plant(806, 453, TEAL))
    v.add(rect(X0 - 14, 452, X1 - X0 + 28, 14, CREAM), rect(X0, 466, X1 - X0, 54, BRICK))
    v.add(''.join(path(f'M{X0} {yy}H{X1}', stroke=BRICK2, width=1.6) for yy in (482, 498)), ''.join(path(f'M{xx} 466v16M{xx + 16} 482v16M{xx} 498v22', stroke=BRICK2, width=1.6) for xx in range(X0 + 20, X1 - 16, 34)))
    v.add(rect(300, 473, 400, 38, INK))
    v.text(500, 498, 'click a floor to open it', 20, CREAM, anchor='middle')
    return v.render()


def guest_floor(c, guests):
    """guests: GitHub logins, oldest first. The newest 30 are shown."""
    cols, rows, height = 10, 3, 420
    shown = guests[-cols * rows:]
    v = Canvas(W, height, f'The guest floors. {len(guests)} visitor{"" if len(guests) == 1 else "s"} left a light on: {", ".join(shown) or "nobody yet"}.')
    v.add(rect(X0, 0, X1 - X0, height, BRICK))
    v.add(''.join(path(f'M{X0} {yy}H{X1}', stroke=BRICK2, width=1.2) for yy in range(16, height, 16)))
    v.add(rect(X0 - 8, 0, X1 - X0 + 16, 12, CREAM), rect(X0 - 8, height - 12, X1 - X0 + 16, 12, CREAM))
    v.add(rect(230, 28, 540, 62, INK), rect(234, 32, 532, 54, 'none', extra=f'stroke="{GOLD}" stroke-width="1.5"'))
    v.text(500, 57, 'Guest floors', 27, CREAM, 'display', 'middle')
    v.text(500, 77, f'{len(guests)} light{"" if len(guests) == 1 else "s"} on. Click to add yours.', 13.5, GOLD, anchor='middle')
    for i in range(cols * rows):
        x, y = 70 + (i % cols) * 88, 108 + (i // cols) * 98
        who = shown[i] if i < len(shown) else None
        v.add(rect(x - 5, y - 5, 74, 70, CREAM))
        if not who:
            v.add(rect(x, y, 64, 60, '#131A2C' if c['night'] else '#51708A'), path(f'M{x + 8} {y + 24}L{x + 26} {y + 6}', stroke='#fff', width=2, extra='opacity=".22"'))
        else:
            r = random.Random(who)
            curtain = r.choice([TEAL, OX, NAVY, '#D98C5F'])
            v.add(rect(x, y, 64, 60, r.choice(['#FFD470', '#FFC15A', '#FFE09A'])))
            scene = r.randrange(4)
            if scene == 0:
                v.add(cat(x + 34, y + 60))
            elif scene == 1:
                v.add(group(x + 32, y + 60, plant(0, 0), scale=.62))
            elif scene == 2:
                v.add(f'<clipPath id="g{i}"><rect x="{x}" y="{y}" width="64" height="60"/></clipPath><g clip-path="url(#g{i})">', group(x + 32, y + 98, person(0, 0, r.choice([TEAL, OX, HOT])), scale=.8), '</g>')
            else:
                v.add(path(f'M{x + 32} {y}v18', stroke=INK, width=2), path(f'M{x + 18} {y + 32}a14 14 0 0 1 28 0z', INK), circle(x + 32, y + 34, 5, '#fff'), rect(x + 8, y + 50, 48, 10, WOOD))
            v.add(path(f'M{x} {y}h14q-2 34 -14 48z', curtain), path(f'M{x + 64} {y}h-14q2 34 14 48z', curtain))
            tag = who if len(who) <= 12 else who[:11] + '…'
            v.text(x + 32, y + 78, tag, 11.5, CREAM, anchor='middle')
        v.add(path(f'M{x + 32} {y}v60M{x} {y + 30}h64', stroke=CREAM, width=2.5), rect(x - 9, y + 60, 82, 6, CREAM))
    return v.render()


# ───────────────────────────── storeys ─────────────────────────────

def observatory(c):
    r = random.Random(2)
    sky = rect(420, 32, 396, 210, '#0C1630' if c['night'] else '#8CCBE0') + path('M420 242A198 210 0 0 1 816 242', 'none')
    four = [(480, 80), (462, 130), (512, 130), (498, 96), (496, 168)]
    stars = ''.join(circle(424 + r.random() * 388, 36 + r.random() * 200, r.choice([1, 1.5, 2.2]), '#fff', 'opacity=".8"') for _ in range(60 if c['night'] else 0))
    con = path('M480 80L462 130H512M498 96L496 168', stroke=HOT, width=1.6, extra='opacity=".8"') + ''.join(circle(x, y, 3.6, HOT, 'class="bl"') for x, y in four)
    planet = group(700, 96, circle(0, 0, 30, '#E08A5B'), path('M-46 12Q0 32 46 -12', stroke=GOLD, width=5))
    sat = f'<g class="bob">{group(612, 160, rect(-12, -12, 24, 24, CREAM), rect(-52, -9, 34, 18, "#4C7FC4"), rect(18, -9, 34, 18, "#4C7FC4"), path("M-18 0h6M12 0h6M-41 -9v18M-30 -9v18M29 -9v18M41 -9v18", stroke=INK, width=1.6), path("M0 12v10", stroke=CREAM, width=3))}</g>'
    muntins = path('M420 137H816M552 32V242M684 32V242', stroke=CREAM, width=5) + rect(414, 26, 408, 8, CREAM) + rect(414, 240, 408, 8, CREAM) + rect(412, 26, 8, 222, CREAM) + rect(816, 26, 8, 222, CREAM)
    scope = path('M470 372L520 300L572 372M520 300V372', stroke=WOOD, width=8) + group(520, 294, '<g transform="rotate(-32)">' + rect(-60, -15, 96, 30, GOLD, 4) + rect(36, -20, 34, 40, '#C98B25', 4) + rect(-78, -8, 20, 16, INK) + '</g>')
    rocket = group(134, 372, path('M-20 -34L-36 0H-14z M20 -34L36 0H14z', HOT), path('M-20 -14V-108C-20 -146 0 -168 0 -168C0 -168 20 -146 20 -108V-14z', CREAM), path('M-17 -124C-13 -148 0 -168 0 -168C0 -168 13 -148 17 -124z', HOT), circle(0, -92, 9, TEAL, f'stroke="{INK}" stroke-width="3"'), path('M-20 -48H20', stroke=TEAL, width=7), rect(-9, -14, 18, 8, INK))
    trophy = rect(210, 300, 170, 9, WOOD) + rect(222, 309, 146, 63, '#6A4329') + group(262, 300, path('M-16 -44H16C16 -20 8 -16 0 -14C-8 -16 -16 -20 -16 -44M-5 -14h10v8h-10zM-13 -6h26v6h-26z', GOLD), path('M-16 -38h-9q0 14 12 15M16 -38h9q0 14 -12 15', stroke=GOLD, width=3)) + group(326, 300, rect(-22, -50, 44, 50, WOOD), rect(-17, -45, 34, 40, CREAM), path('M-10 -35h20M-10 -28h20M-10 -21h12', stroke='#A99B7D', width=2), circle(8, -14, 5, HOT))
    globe = group(752, 372, path('M0 0V-22M-18 0H18', stroke=WOOD, width=7), circle(0, -56, 34, '#3E86A8'), path('M-22 -72q14 -12 24 -4q2 12 -8 14q-2 12 -12 6zM6 -52q16 -6 20 4q-4 14 -14 14z', '#5BA36A'), path('M-8 -94A40 40 0 0 1 8 -17', stroke=GOLD, width=4))
    return storey(c, 0, '6', 'Observatory', 'recognition', 'Floor 6, the observatory: a telescope, a rocket, a trophy and a sky full of stars.', NAVY, '#1A2748',
                  trophy + rocket + scope + globe + person(622, 372, TEAL, flip=True) + cat(684, 372, '#D98C5F'), sky + stars + planet + con + sat + muntins)


def security(c, numbers):
    """numbers: [(value, label)] x3, shown on the wall of screens."""
    def screen(x, y, w, h, inner):
        return rect(x - 5, y - 5, w + 10, h + 10, INK, 4) + rect(x, y, w, h, '#0C2B2A') + inner
    r = random.Random(8)
    land = path('M418 72q26 -18 56 -8q8 14 -10 22q-6 22 -18 20q-10 -18 -28 -34zM462 116q18 -4 20 10q-4 26 -14 28q-8 -16 -6 -38zM524 66q34 -20 82 -8q30 6 24 20q-22 6 -30 20q-18 2 -22 -8q-18 2 -20 -8q-26 2 -34 -16zM530 96q22 -4 30 10q-2 28 -14 34q-14 -20 -16 -44zM612 130q18 -8 26 6q-10 14 -24 8z', '#1E6B60')
    arcs = path('M598 92Q520 20 448 82M598 92Q570 70 544 108M598 92Q620 90 624 134', stroke=HOT, width=1.8, extra='stroke-dasharray="4 5" class="bl"') + circle(598, 92, 5, HOT) + circle(598, 92, 11, 'none', f'stroke="{HOT}" class="bl"')
    main = screen(410, 40, 240, 126, land + arcs)
    bars = ''.join(f'<g class="bl" style="animation-delay:-{r.random() * 3:.1f}s">{rect(676 + i * 15, 156 - bh, 10, bh, SCREEN)}</g>' for i, bh in enumerate([14, 30, 22, 48, 36, 66, 28, 52]))
    side = screen(668, 40, 132, 126, bars)
    low = ''.join(screen(410 + i * 133, 184, 118, 62, '') for i in range(3))
    logs = screen(92, 128, 170, 108, ''.join(rect(102, 138 + i * 11, r.randint(40, 145), 4, HOT if i in (3, 6) else SCREEN, extra='class="bl"' if i in (3, 6) else 'opacity=".75"') for i in range(9)))
    rack = rect(284, 140, 92, 232, '#23232F') + ''.join(rect(291, 150 + i * 22, 78, 16, '#363647') + circle(300, 158 + i * 22, 2.6, SCREEN, f'class="bl" style="animation-delay:-{i * .37:.2f}s"') + circle(309, 158 + i * 22, 2.6, GOLD if i % 3 else HOT, f'class="bl" style="animation-delay:-{i * .6:.1f}s"') + path(f'M322 {158 + i * 22}h38', stroke='#23232F', width=3) for i in range(10))
    desks = ''.join(rect(x + 44, 262, 60, 40, INK, 3) + rect(x + 48, 266, 52, 32, SCREEN if c['night'] else '#BFEFE2') + rect(x + 70, 302, 8, 12, INK) for x in (404, 604))
    back = rack + table(430, 312, 170, 60) + table(630, 312, 170, 60) + chair(420, 372) + chair(620, 372) + person(420, 372, HOT, seated=True, glasses=True) + person(620, 372, GOLD, '#5A3220', '#8C5A3C', seated=True) + plant(112, 372, TEAL) + cat(224, 372, '#E9DFCB')
    mug = rect(566, 294, 18, 18, CREAM, 2) + path('M584 298h7v9h-7', stroke=CREAM, width=3)
    texts = []
    for i, (value, label) in enumerate(numbers):
        texts += [(469 + i * 133, 219, value, 30, '#D7FFF3', 'display', 'middle'), (469 + i * 133, 237, label, 10.8, SCREEN, 'mono', 'middle')]
    texts.append((575, 309, '0', 15, HOT, 'mono', 'middle'))
    return storey(c, 1, '5', 'Security operations', 'tools and defence', 'Floor 5, security operations: analysts at a wall of screens showing ' + ', '.join(f'{v} {l}' for v, l in numbers) + '.',
                  '#17453F', '#0F322E', back, main + side + low + logs + desks + mug, texts)


def studio(c):
    board = rect(410, 44, 236, 126, WOOD) + rect(417, 51, 222, 112, '#F8F4E9') + path('M436 76h44v28h-44zM500 66h50v20h-50zM500 104h50v20h-50zM570 84h50v24h-50zM480 88h20M480 94l20 18M550 76l20 14M550 114l20 -14', stroke=NAVY, width=2.4) + path('M436 132h70M436 144h48', stroke='#B9AF97', width=3)
    notes = ''.join(group(x, y, rect(-14, -14, 28, 28, col)) for x, y, col in ((602, 142, GOLD), (570, 142, '#8FCB9B'), (538, 142, '#F0A08A')))
    shelf = rect(92, 236, 200, 8, WOOD) + ''.join(rect(100 + i * 15, 236 - h, 12, h, col) for i, (h, col) in enumerate([(44, TEAL), (52, OX), (38, CREAM), (48, NAVY), (42, HOT)])) + group(226, 236, plant(0, 0), scale=.6) + rect(256, 206, 26, 30, TEAL)
    draft = path('M96 372L150 290M214 372L160 290', stroke=INK, width=6) + f'<g transform="rotate(-14 155 284)">{rect(84, 274, 146, 12, CREAM)}{rect(104, 262, 96, 12, "#5E9BC9")}</g>'
    long = table(396, 306, 404, 66, '#70432A')
    laptops = ''.join(path(f'M{x} 306h48M{x + 48} 304l12 -34', stroke=INK, width=5) + path(f'M{x + 50} 298l9 -26', stroke=SCREEN, width=3) for x in (452, 626))
    phone = group(772, 306, rect(-16, -14, 32, 14, HOT), path('M-20 -18Q0 -30 20 -18', stroke=HOT, width=8))
    people = chair(424, 372, NAVY) + person(424, 372, TEAL, '#6B3A2A', '#E0AE86', seated=True) + chair(598, 372, NAVY) + person(598, 372, OX, '#1C1A20', '#9C6844', seated=True) + person(276, 372, HOT, glasses=True, flip=True) + person(334, 372, CREAM, '#3A2A2A', '#B97B52', trousers=OX)
    neon = f'opacity="{1 if c["night"] else .95}"'
    return storey(c, 2, '4', 'The studio', 'Vovalyx and the work', 'Floor 4, the Vovalyx studio: a team at a long table, a whiteboard of plans and a drafting desk.', '#D99A2B', '#B87A1C',
                  shelf + window(c, 676, 52, 118, 116, 4) + draft + people + long + laptops + phone, board + notes + lamp(c, 393, 150, 70, 160) + lamp(c, 661, 178, 90, 125),
                  [(602, 149, '8', 21, '#D4400F', 'display', 'middle'), (192, 160, 'Vovalyx', 48, '#FFF3D8', 'display', 'middle', neon)])


LANG_COLORS = [TEAL, GOLD, '#4C7FC4', HOT, '#8FCB9B', CREAM, '#C77BA0', '#9AA3B5']


def library(c, languages):
    """languages: [(name, share)]. The shelves hold 60 books, split by share of code."""
    counts = [max(1, round(share * 60)) for _, share in languages]
    books = [i for i, n in enumerate(counts) for _ in range(n)]
    r = random.Random(11)
    shelves, front, left = rect(404, 34, 412, 226, '#5A3422'), '', list(books)
    for row in range(3):
        y, x = 104 + row * 74, 416
        shelves += rect(412, y - 62, 396, 62, '#3E2317') + rect(404, y, 412, 8, WOOD)
        while left and x < 790:
            i, w, h = left.pop(0), r.choice([13, 15, 17]), r.randint(42, 57)
            col = LANG_COLORS[i % len(LANG_COLORS)]
            shelves += rect(x, y - h, w, h, col) + rect(x, y - h + 7, w, 3, INK, extra='opacity=".3"') + rect(x, y - 12, w, 3, INK, extra='opacity=".3"')
            x += w + 1.5
    ladder = path('M700 372L742 40M732 372L774 40', stroke=GOLD, width=5) + ''.join(path(f'M{704 + i * 5.05:.1f} {340 - i * 40}h32', stroke=GOLD, width=4) for i in range(8))
    arm = group(172, 372, path('M-46 0V-52Q-46 -66 -32 -66H28Q42 -66 42 -52V0z', TEAL), path('M-32 -60V-112Q-32 -124 -20 -124H14Q26 -124 26 -112V-60z', '#2B8580'), rect(-36, -46, 70, 16, '#2B8580', 6))
    reader = person(168, 370, OX, '#D8D2C8', seated=True, glasses=True) + group(212, 312, path('M-14 0L0 5L14 0V-18L0 -13L-14 -18z', CREAM))
    fire = rect(270, 212, 116, 160, '#A88C76') + rect(262, 204, 132, 12, CREAM) + rect(288, 256, 80, 116, '#241A1C')
    flame = group(328, 368, f'<g class="bob">{path("M-26 0C-34 -34 -8 -40 -8 -72C10 -56 8 -44 14 -36C18 -42 18 -48 17 -52C34 -34 32 -12 24 0z", HOT)}{path("M-12 0C-16 -20 -2 -26 0 -42C12 -26 16 -12 10 0z", GOLD)}</g>', path('M-30 0H30', stroke='#5A3422', width=9))
    glow = circle(328, 290, 80, HOT, f'opacity="{.16 if c["night"] else .06}"')
    desc = ', '.join(f'{n} {100 * s:.0f}%' for n, s in languages[:4])
    legend = [(name, i) for i, (name, _) in enumerate(languages[:5])]
    back = shelves + arm + reader + fire + rect(410, 280, 284, 74, INK) + rect(414, 284, 276, 66, 'none', extra=f'stroke="{GOLD}" stroke-width="1.2"')
    v_front = ladder + glow + flame + rect(300, 176, 22, 28, CREAM) + ''.join(rect(424 + (k % 2) * 136, 296 + (k // 2) * 18, 9, 9, LANG_COLORS[i]) for k, (_, i) in enumerate(legend)) + rect(341, 170, 22, 34, NAVY, 2)
    texts = [(440 + (k % 2) * 136, 305 + (k // 2) * 18, f'{n} {100 * languages[i][1]:.1f}%', 11.6, CREAM) for k, (n, i) in enumerate(legend)]
    texts += [(352, 194, '2', 18, HOT, 'display', 'middle')]
    return storey(c, 3, '3', 'The library', 'the story so far', f'Floor 3, the library. Books are sorted by language: {desc}.', OX, '#5E1F2B', back + cat(622, 280, '#D98C5F') + plant(796, 372), v_front, texts)


def engine(c):
    def gear(x, y, r, n, col, rev=False):
        teeth = ''.join(f'<rect x="{-r * .13:.1f}" y="{-r - 9}" width="{r * .26:.1f}" height="18" fill="{col}" transform="rotate({360 * i / n:.1f})"/>' for i in range(n))
        return f'<g transform="translate({x} {y})"><g class="sp" style="animation-duration:{r / 5:.0f}s{";animation-direction:reverse" if rev else ""}">{teeth}{circle(0, 0, r, col)}{circle(0, 0, r * .62, INK, "opacity=" + chr(34) + ".28" + chr(34))}{path(f"M{-r * .8:.0f} 0H{r * .8:.0f}M0 {-r * .8:.0f}V{r * .8:.0f}", stroke=col, width=9)}{circle(0, 0, r * .2, CREAM)}</g></g>'
    pipes = path('M66 146H250V240H400M66 170H226V372M400 30V70H812M812 100H640V30', stroke='#C98B25', width=13) + ''.join(rect(x, y, 22, 22, '#8F6118', 3) for x, y in ((239, 135), (239, 229), (389, 59), (629, 89), (215, 262)))
    boiler = rect(92, 224, 108, 148, '#6C7688', 14) + path('M92 256H200M92 338H200', stroke='#434B5C', width=5) + circle(146, 298, 26, INK) + f'<g class="bl">{circle(146, 298, 19, HOT)}</g>' + circle(146, 298, 10, GOLD)
    dials = ''.join(circle(x, 142, 27, CREAM, f'stroke="{INK}" stroke-width="5"') + f'<g transform="translate({x} 142)"><g class="needle" style="animation-delay:-{i * .7}s">{path("M0 4L0 -17", stroke=HOT, width=3)}</g></g>' for i, x in enumerate((306, 372)))
    belt = path('M262 344H800', stroke=INK, width=24) + path('M262 344H800', stroke='#4A4A5C', width=15, extra='stroke-dasharray="10 8" class="run"') + ''.join(circle(x, 344, 8, c['metal']) for x in range(270, 800, 76))
    boxes = '<g class="belt">' + ''.join(rect(x, 296, 36, 36, col) + path(f'M{x + 18} 296v36', stroke=INK, width=2, extra='opacity=".4"') for x, col in ((190, GOLD), (342, TEAL), (494, HOT), (646, GOLD))) + '</g>'
    return storey(c, 4, '2', 'The engine room', 'live activity', 'Floor 2, the engine room: gears, pipes and a conveyor that never stops.', '#3D5A73', '#2C4459',
                  pipes + boiler + gear(500, 170, 66, 12, '#D07A4B') + gear(609, 122, 40, 8, GOLD, True) + gear(724, 186, 58, 11, '#5AA08F') + dials,
                  f'<clipPath id="bc">{rect(250, 280, 578, 60, "#fff")}</clipPath><g clip-path="url(#bc)">{boxes}</g>' + belt + rect(238, 262, 40, 110, '#6C7688', 5) + person(322, 372, HOT, trousers=NAVY),
                  css='.needle{animation:needle 2.1s ease-in-out infinite alternate}@keyframes needle{from{transform:rotate(-70deg)}to{transform:rotate(60deg)}}.run{animation:run 1s linear infinite}@keyframes run{to{stroke-dashoffset:-18}}.belt{animation:belt 8.4s linear infinite}@keyframes belt{to{transform:translateX(152px)}}')


def lobby(c):
    door = path('M622 372V150A92 92 0 0 1 806 150V372z', CREAM) + path('M634 372V154A80 80 0 0 1 794 154V372z', c['glass']) + path('M714 74V372M634 154H794M714 154L657 97M714 154L771 97', stroke=CREAM, width=5) + circle(702, 268, 5, GOLD) + circle(726, 268, 5, GOLD)
    street = (circle(752, 186, 15, '#F6E7B8') if c['night'] else circle(752, 186, 15, GOLD)) + path('M640 372V318H676V340H700V372zM728 372V306H760V330H790V372z', '#1B2C4E' if c['night'] else '#7FB6C6')
    floor = ''.join(rect(66 + i * 38.1, 348, 38.1, 24, CREAM if i % 2 else INK) for i in range(20))
    boxes = rect(92, 128, 184, 126, WOOD) + ''.join(rect(98 + (i % 5) * 35, 134 + (i // 5) * 39, 31, 34, '#A4703F') + circle(118 + (i % 5) * 35 + 4, 153 + (i // 5) * 39, 2.6, GOLD) + (path(f'M{102 + (i % 5) * 35} {146 + (i // 5) * 39}h18', stroke=CREAM, width=4) if i in (1, 5, 8, 12) else '') for i in range(15))
    desk = path('M300 348V270H550V348z', '#6A3B2A') + rect(290, 260, 270, 13, GOLD) + ''.join(rect(316 + i * 58, 284, 44, 50, '#83503A') for i in range(4))
    bell = path('M330 260a13 13 0 0 1 26 0z', GOLD) + circle(343, 245, 3, GOLD)
    lampd = path('M520 260V226', stroke=INK, width=4) + path('M498 226L508 200H532L542 226z', '#3F7D4E') + (circle(520, 238, 46, '#FFD98A', 'opacity=".22"') if c['night'] else '')
    chand = path('M470 16V56M420 82Q470 108 520 82', stroke=GOLD, width=4) + ''.join(rect(x - 3, y - 18, 6, 14, CREAM) + circle(x, y - 24, 6, '#FFD98A', 'class="bl"') for x, y in ((422, 82), (446, 92), (470, 95), (494, 92), (518, 82)))
    return storey(c, 5, 'G', 'The lobby', 'say hello', 'Ground floor, the lobby: a front desk, a wall of mailboxes and the door to the street.', '#D98F7E', '#B96A5C',
                  floor + boxes + person(415, 324, TEAL, '#2B2024', '#8C5A3C') + desk + bell + plant(584, 372, TEAL) + person(132, 372, NAVY, '#6B3A2A', '#E0AE86') + rect(150, 344, 34, 28, OX, 3) + path('M159 344v-8h16v8', stroke=OX, width=4),
                  door + street + path('M714 154V372', stroke=CREAM, width=5) + lampd + chand + cat(478, 260), [(425, 146, 'Building something', 22, CREAM, 'display', 'middle'), (425, 172, 'that has to hold up?', 22, CREAM, 'display', 'middle')])


def vault(c, opened=False):
    rock = ''.join(path(f'M{x} {y}l14 -8l18 6l-4 14l-20 2z', '#4B4A5E') for x, y in ((92, 150), (150, 240), (96, 320), (240, 170), (300, 330), (360, 240), (250, 282), (660, 60), (780, 120), (790, 330), (690, 352)))
    boxes = ''.join(rect(660 + (i % 4) * 38, 170 + (i // 4) * 32, 34, 28, '#8791A6') + circle(677 + (i % 4) * 38, 184 + (i // 4) * 32, 3, GOLD) for i in range(16))
    wheel = '<g class="sp">' + ''.join(f'<path d="M0 0V-46" stroke="{GOLD}" stroke-width="7" stroke-linecap="round" transform="rotate({a})"/>' for a in range(0, 360, 60)) + circle(0, 0, 13, GOLD) + '</g>'
    door = group(500, 206, circle(0, 0, 150, '#2A2938'), circle(0, 0, 136, '#7C879C'), circle(0, 0, 112, '#98A3B8'), circle(0, 0, 100, '#7C879C'), ''.join(circle(124 * math.cos(a * math.pi / 8), 124 * math.sin(a * math.pi / 8), 5, '#4B556A') for a in range(16)), circle(0, 0, 58, '#5D687F'), wheel)
    lasers = path('M66 296L350 372M66 372L350 262M650 310L828 250', stroke='#FF4B4B', width=2.2, extra='class="bl"')
    pad = rect(310, 176, 30, 50, INK, 3) + rect(314, 180, 22, 10, SCREEN) + ''.join(rect(315 + (i % 3) * 7, 195 + (i // 3) * 8, 5, 5, CREAM) for i in range(9))
    return storey(c, 6, 'B', 'The vault', 'locked. try the door', 'Basement, the vault: a round steel door guarded by lasers and a keypad.', '#36354A', '',
                  rock + boxes + person(130, 372, INK, INK, seated=False, trousers=INK), door + pad + lasers + lamp(c, 236, 100, 90, 160, '#FFE3A0'))


def vault_open():
    c = THEMES['dark']
    v = Canvas(W, 420, 'The vault stands open. Gold light pours out over a cat asleep on the treasure.', '.ray{animation:sp 60s linear infinite;transform-origin:500px 210px;transform-box:view-box}')
    v.add(rect(0, 0, W, 420, '#36354A', 14), circle(500, 210, 186, '#2A2938'), '<clipPath id="o"><circle cx="500" cy="210" r="168"/></clipPath><g clip-path="url(#o)">', rect(320, 30, 360, 360, '#FFC65C'))
    v.add('<g class="ray">' + ''.join(f'<path d="M500 210L470 -60H530z" fill="#FFE7A8" transform="rotate({a} 500 210)"/>' for a in range(0, 360, 30)) + '</g>')
    r = random.Random(4)
    v.add(path('M320 390Q500 200 680 390z', '#D9922A'), ''.join(circle(500 + (k := r.uniform(-130, 130)), 386 - r.random() * max(8, 88 - abs(k) * .62), 9, r.choice([GOLD, '#FFDC7A', '#E8A733']), 'stroke="#B9761B" stroke-width="2"') for _ in range(90)), '</g>')
    v.add(cat(500, 300, INK), person(270, 400, HOT, glasses=True), path('M284 324L304 292', stroke=HOT, width=8), group(790, 210, circle(0, 0, 128, '#7C879C'), circle(0, 0, 104, '#98A3B8'), circle(0, 0, 50, '#5D687F'), circle(0, 0, 13, GOLD)))
    v.text(48, 90, 'You’re in.', 62, CREAM, 'display')
    return v.render()


def alarm():
    v = Canvas(W, 300, 'Alarm. Wrong key.', '.al{animation:bl .9s ease-in-out infinite}')
    v.add(rect(0, 0, W, 300, '#5A1420', 14), f'<g class="al">{path("M170 150L-40 20V280zM170 150L380 20V280z", "#FF4B4B", extra="opacity=" + chr(34) + ".35" + chr(34))}</g>', rect(120, 182, 100, 22, INK, 4), path('M132 182V146A38 38 0 0 1 208 146V182z', '#FF5A4B'))
    v.text(420, 142, 'Wrong key.', 72, CREAM, 'display')
    v.text(424, 190, 'the cat has been informed', 21, '#FFB3A6')
    v.add(cat(830, 262, INK, True), path('M720 263H930', stroke=INK, width=6))
    return v.render()


def display(entered):
    v = Canvas(W, 170, f'Vault keypad display. {entered} of 4 digits entered.')
    v.add(rect(0, 0, W, 170, INK, 14), rect(18, 18, W - 36, 134, '#0C2B2A', 6))
    for i in range(4):
        v.add(rect(330 + i * 90, 48, 72, 78, '#123E3A', 6))
        if i < entered:
            v.add(circle(366 + i * 90, 87, 15, SCREEN))
        else:
            v.add(rect(350 + i * 90, 108, 32, 5, SCREEN, extra='class="bl"' if i == entered else 'opacity=".4"'))
    return v.render()


def key(n):
    v = Canvas(150, 110, f'Key {n}')
    v.add(rect(3, 9, 144, 98, '#6E6250', 12), rect(3, 3, 144, 94, CREAM, 12))
    v.text(75, 72, str(n), 60, INK, 'display', 'middle')
    return v.render()


# ───────────────────────────── posters ─────────────────────────────

def poster(name, line, bg, art, ink=CREAM, tag=''):
    v = Canvas(320, 430, f'{name}: {line}.{" " + tag + "." if tag else ""}')
    v.add(rect(0, 0, 320, 430, CREAM), rect(10, 10, 300, 410, bg), '<clipPath id="a"><rect x="10" y="10" width="300" height="306"/></clipPath><g clip-path="url(#a)">', art, '</g>')
    size = min(43, 43 * 270 / Canvas.measure(name, 43, 'display'))
    v.text(26, 360, name, size, ink, 'display')
    words, lines = line.split(), ['']
    for w in words:
        if Canvas.measure(f'{lines[-1]} {w}'.strip(), 13.5) > 268:
            lines.append('')
        lines[-1] = f'{lines[-1]} {w}'.strip()
    for i, text in enumerate(lines):
        v.text(27, 383 + i * 18, text, 13.5, ink)
    if tag:
        w = Canvas.measure(tag, 13) + 20
        v.add(rect(300 - w, 22, w, 25, INK))
        v.text(310 - w, 39, tag, 13, GOLD)
    return v.render()


def rays(x, y, col, n=16):
    return '<g class="sp" style="animation-duration:90s">' + ''.join(f'<path d="M{x} {y}L{x - 30} {y - 330}H{x + 30}z" fill="{col}" transform="rotate({360 * i / n} {x} {y})"/>' for i in range(n)) + '</g>'


def posters():
    out = {}
    sheet = lambda x, y, col, rot=0, lab=INK: f'<g transform="translate({x} {y}) rotate({rot})">{path("M-34 -46H16L36 -26V46H-34z", col)}{path("M16 -46V-26H36z", INK, extra="opacity=" + chr(34) + ".25" + chr(34))}{path("M-20 -8H20M-20 8H20M-20 24H4", stroke=lab, width=5)}</g>'
    out['uniconv'] = poster('UniConv', 'Any file in, any file out, all in your browser', TEAL, rays(160, 180, '#267E79') + sheet(76, 92, CREAM, -14) + sheet(92, 262, '#F0A08A', 10) + sheet(256, 176, GOLD, 8)
                            + f'<g class="sp">{path("M160 118A60 60 0 0 1 220 178M160 238A60 60 0 0 1 100 178", stroke=HOT, width=16)}{path("M206 176h30l-15 22zM84 180h30l-15 -22z", HOT)}</g>', tag='live')
    out['nodue'] = poster('NoDue Portal', 'Student clearance without the paper chase', '#3E86A8', ''.join(f'<g transform="translate({160 + 5 * (i % 3) - 5} {290 - i * 11}) rotate({(-3, 2, -1, 4)[i % 4]})">{rect(-92, -9, 184, 10, CREAM)}{rect(-92, 1, 184, 1.5, "#8A7E64")}</g>' for i in range(9))
                          + f'<g class="bob">{path("M160 40C196 40 190 78 184 104H136C130 78 124 40 160 40z", OX)}{rect(104, 104, 112, 34, "#5E1F2B", 6)}{rect(112, 138, 96, 12, HOT)}</g>', tag='on campus')
    out['acadops'] = poster('AcadOps ERP', 'A whole campus with the right keys in the right hands', '#D99A2B', circle(160, 120, 84, '#E8B45A') + path('M52 150L160 84L268 150z', CREAM) + rect(64, 150, 192, 14, '#CDB98F') + ''.join(rect(76 + i * 42, 164, 24, 100, CREAM) for i in range(5)) + rect(52, 264, 216, 16, CREAM) + rect(38, 280, 244, 40, '#CDB98F')
                            + circle(160, 126, 13, HOT) + f'<g class="sway">{path("M160 196V262M160 246h16M160 260h20", stroke=INK, width=9)}{circle(160, 184, 20, "none", f"stroke={chr(34)}{INK}{chr(34)} stroke-width={chr(34)}9{chr(34)}")}</g>', INK, 'live')
    out['placepro'] = poster('PlacePro', 'From campus to career, one drive at a time', '#C9573B', circle(220, 110, 60, GOLD) + path('M10 316V262H70V222H130V182H190V142H250V102H320V316z', '#7C2D3A') + path('M10 262H70V222H130V182H190V142H250V102H320', stroke=CREAM, width=5) + group(100, 222, person(0, 0, TEAL), scale=.8) + group(220, 142, person(0, 0, CREAM, '#6B3A2A', '#E0AE86'), scale=.8) + rect(106, 178, 20, 15, WOOD, 3), tag='on campus')
    out['jnanashodha'] = poster('Jnanashodha', 'Ph.D. research from admission to thesis', '#4B2E5C', rays(160, 150, '#5A3A6D', 14) + f'<g class="bob">{path("M160 52C196 52 208 84 196 110C188 126 182 130 180 146H140C138 130 132 126 124 110C112 84 124 52 160 52z", GOLD)}{path("M146 146V112L160 122L174 112V146", stroke=BRICK2, width=4)}{rect(140, 149, 40, 8, CREAM)}{rect(144, 160, 32, 8, CREAM)}</g>' + path('M40 226Q100 198 160 230Q220 198 280 226V300Q220 274 160 304Q100 274 40 300z', CREAM) + path('M160 230V304M62 236q40 -12 76 6M62 256q40 -12 76 6M182 242q40 -18 76 -6M182 262q40 -18 76 -6', stroke='#A99B7D', width=4), tag='live')
    out['petcommunity'] = poster('PetCommunity', 'Good matches and good vets for good pets', '#5BA36A', circle(160, 170, 108, '#6FB87D') + group(112, 292, cat(0, 0, INK), scale=2.6) + group(214, 292, path('M-26 0V-46Q-26 -66 -4 -66H18V0z', WOOD), circle(14, -76, 23, WOOD), path('M-6 -92Q-22 -86 -18 -58Q-6 -58 -2 -76z', '#5C3A25'), path('M28 -78h16q4 14 -14 14z', '#B07A55'), circle(43, -76, 4, INK), circle(20, -82, 3, INK), path('M-24 -10q-22 -4 -20 -26', stroke=WOOD, width=8, extra='class="sway"'), scale=1.25) + rect(10, 290, 300, 30, '#3F7D4E') + f'<g class="bob">{path("M160 96C140 76 122 88 130 106C136 120 154 130 160 138C166 130 184 120 190 106C198 88 180 76 160 96z", HOT)}</g>', tag='Vovalyx')
    river = path('M-10 120C80 80 90 190 170 170S260 230 340 190V260C260 290 240 240 170 244S70 250 -10 200z', '#4C93C4')
    out['route'] = poster('Route Resilience', 'When roads flood, it finds another way out', '#2B4A3C', path('M10 100H320M10 280H320M60 0V330M250 0V330M150 0V330', stroke='#3D6552', width=15) + river + path('M60 330V280H150', stroke=GOLD, width=7) + path('M150 280V100H296', stroke=GOLD, width=7, extra='stroke-dasharray="12 11" class="rt"') + f'<g class="bl">{path("M138 190l24 24M162 190l-24 24", stroke="#FF4B4B", width=8)}</g>' + path('M150 280H250V100', stroke=GOLD, width=7) + circle(60, 306, 10, CREAM) + path('M284 100c-22 -28 -16 -50 0 -50s22 22 0 50z', HOT) + circle(284, 70, 6, CREAM), tag='ISRO finalist')
    out['claim'] = poster('Claim_Ai', 'Reads the claim, spots what doesn’t add up', '#38507A', sheet(140, 160, CREAM, -6) .replace('<g transform="translate(140 160) rotate(-6)">', '<g transform="translate(140 160) rotate(-6) scale(2.3)">') + f'<g class="bob">{circle(206, 196, 52, "#BFE3EE", f"stroke={chr(34)}{INK}{chr(34)} stroke-width={chr(34)}13{chr(34)} fill-opacity={chr(34)}.75{chr(34)}")}{path("M244 236L284 280", stroke=INK, width=19)}{path("M206 168V200M206 218v1", stroke=HOT, width=12)}</g>')
    out['leafcure'] = poster('LeafCure', 'Point a camera at a sick leaf, get a cure', '#E9C46A', f'<g class="sway">{path("M160 292C50 220 78 90 160 40C242 90 270 220 160 292z", "#3F7D4E")}{path("M160 310V72M160 240L104 190M160 240L216 190M160 186L112 140M160 186L208 140", stroke="#2A5936", width=6)}{circle(118, 214, 14, "#A9702F")}{circle(196, 160, 18, "#A9702F")}{circle(178, 110, 9, "#A9702F")}</g>' + path('M58 90V50H98M222 50H262V90M262 250V290H222M98 290H58V250', stroke=INK, width=7) + f'<g class="scan">{rect(52, 60, 216, 4, HOT)}</g>', INK)
    out['liltwise'] = poster('Liltwise', 'Words in, voices and stories out', '#C77BA0', circle(160, 170, 112, INK) + ''.join(circle(160, 170, r, 'none', 'stroke="#3A3746" stroke-width="2"') for r in (98, 84, 70, 56)) + f'<g class="sp" style="animation-duration:5s">{circle(160, 170, 42, GOLD)}{path("M160 140v14M134 170h12", stroke=INK, width=5)}</g>' + circle(160, 170, 6, INK) + path('M276 40L262 150L212 196', stroke=CREAM, width=9) + circle(276, 42, 16, CREAM))
    out['inklly'] = poster('Inklly', 'A quick home for technical writing', '#EFE0C2', path('M54 246C100 226 120 270 164 250S230 230 268 252', stroke='#3E6FB0', width=6) + path('M58 282H230', stroke='#3E6FB0', width=6) + f'<g class="bob"><g transform="rotate(38 190 150)">{rect(172, 10, 36, 120, NAVY, 6)}{rect(172, 112, 36, 14, GOLD)}{path("M168 130H212L190 216z", "#C9CFDA")}{path("M190 160V212", stroke=INK, width=3)}{circle(190, 160, 5, INK)}</g></g>', INK)
    out['budget'] = poster('Budget Allocator', 'Every rupee gets a job before you spend it', '#1E5F4E', ''.join(rect(48 + i * 60, 288 - n * 15, 44, n * 15, '#17493C') + ''.join(rect(48 + i * 60, 276 - k * 15, 44, 12, GOLD if (k + i) % 4 else '#FFDC7A', 5) for k in range(n)) for i, n in enumerate((4, 8, 6, 12))) + rect(36, 290, 252, 7, CREAM) + f'<g class="bob">{circle(108, 74, 25, GOLD, f"stroke={chr(34)}#C98B25{chr(34)} stroke-width={chr(34)}5{chr(34)}")}{path("M98 62h20M98 70h20M99 62c18 0 18 17 0 17l14 12", stroke=BRICK2, width=3.4)}</g>')
    bub = random.Random(6)
    out['paws'] = poster('Paws & Polish', 'Grooming appointments, brushed and booked', '#7FB6C6', group(160, 184, circle(0, -36, 42, CREAM), path('M-34 -62Q-64 -54 -52 -10Q-34 -12 -32 -40zM34 -62Q64 -54 52 -10Q34 -12 32 -40z', '#C9A877'), circle(-14, -40, 5, INK), circle(14, -40, 5, INK), path('M-9 -24h18l-9 9z', INK), path('M-24 -80a14 14 0 0 1 20 -14a16 16 0 0 1 28 6a12 12 0 0 1 4 14z', '#fff')) + path('M56 206H264L244 292H76z', OX) + rect(46, 196, 228, 18, CREAM, 9) + ''.join(circle(62 + bub.random() * 200, 196 - bub.random() * 16, 9 + bub.random() * 12, '#fff', 'fill-opacity=".9"') for _ in range(16)) + ''.join(circle(40 + bub.random() * 240, 40 + bub.random() * 90, 5 + bub.random() * 9, 'none', 'stroke="#fff" stroke-width="3" class="bob"') for _ in range(8)), INK)
    out['siem'] = poster('SIEM Dashboard', 'Watches the logs so people can sleep', '#1D2436', path('M160 60L250 96V170C250 232 208 270 160 292C112 270 70 232 70 170V96z', '#2C3A5C') + path('M96 176C126 134 194 134 224 176C194 218 126 218 96 176z', CREAM) + circle(160, 176, 25, TEAL) + circle(160, 176, 11, INK) + f'<g class="bl">{path("M34 60v40M34 60h40M286 60v40M286 60h-40", stroke=HOT, width=6)}</g>', tag='private')
    out['pentest'] = poster('Pentest Toolkit', 'Knocks on every port, politely', '#7C2D3A', rect(100, 146, 120, 104, GOLD, 12) + path('M124 146V112A36 36 0 0 1 192 96', stroke=CREAM, width=17) + circle(160, 186, 13, INK) + path('M160 190V222', stroke=INK, width=11) + f'<g class="bob">{path("M290 90L176 184M286 122l-18 -18", stroke="#C9CFDA", width=8)}</g>', tag='private')
    return {k: s.replace('<defs>', '<style>.rt{animation:rt 1.2s linear infinite}@keyframes rt{to{stroke-dashoffset:-23}}.scan{animation:scan 4s ease-in-out infinite alternate}@keyframes scan{to{transform:translateY(214px)}}</style><defs>', 1) for k, s in out.items()}


# ───────────────────────────── output ─────────────────────────────

def live(numbers, languages):
    out = {}
    for theme, c in THEMES.items():
        out[f'security.{theme}.svg'] = security(c, numbers)
        out[f'library.{theme}.svg'] = library(c, languages)
    return out


def guests(names):
    return {f'guests.{theme}.svg': guest_floor(c, names) for theme, c in THEMES.items()}


def write(files):
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (OUT / name).write_text(content, encoding='utf-8')


def main():
    files = {}
    for theme, c in THEMES.items():
        for name, draw in (('roof', skyline_roof), ('observatory', observatory), ('studio', studio), ('engine', engine), ('lobby', lobby), ('vault', vault)):
            files[f'{name}.{theme}.svg'] = draw(c)
    files.update({f'poster-{k}.svg': s for k, s in posters().items()})
    files.update({f'key-{n}.svg': key(n) for n in range(10)})
    files.update({f'display-{n}.svg': display(n) for n in range(4)})
    files.update({'vault-open.svg': vault_open(), 'alarm.svg': alarm()})
    write(files)
    print(f'Drew {len(files)} pictures.')


if __name__ == '__main__':
    main()
