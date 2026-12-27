#!/usr/bin/env python3
"""Render the README's live telemetry cards from the GitHub GraphQL API.

Writes self-contained SVGs to assets/stats/: the contributions, overview and
languages cards, each in a dark and a light variant. The live activity panel goes to
assets/profile/ (see profile_art.py). The cards use only system fonts
and inline CSS so they render inside GitHub's sandboxed <img> tags.

API failures exit non-zero before anything is written, so the last good cards stay.
Run locally against saved data with:  python tools/refresh_stats.py --data fixture.json
"""
import argparse
import datetime as dt
import json
import math
import os
import urllib.request
from html import escape
from pathlib import Path

import profile_art

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets' / 'stats'
WIDTH = 900

MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Roboto,'Helvetica Neue',Arial,sans-serif"

# Minimal Zinc monochrome palette shared with the editorial section banners.
THEMES = {
    'dark': dict(
        bg='#09090B', bg2='#111113', panel='#111113', line='#27272A', grid='#18181B',
        ink='#FAFAFA', muted='#A1A1AA', dim='#71717A', accent='#FAFAFA', cyan='#E4E4E7', gold='#FAFAFA', violet='#D4D4D8', glow=0,
        levels=['#18181B', '#27272A', '#52525B', '#A1A1AA', '#FAFAFA'],
    ),
    'light': dict(
        bg='#FFFFFF', bg2='#FAFAFA', panel='#FFFFFF', line='#E4E4E7', grid='#F4F4F5',
        ink='#09090B', muted='#52525B', dim='#71717A', accent='#09090B', cyan='#27272A', gold='#09090B', violet='#3F3F46', glow=0,
        levels=['#F4F4F5', '#E4E4E7', '#A1A1AA', '#52525B', '#09090B'],
    ),
}
ICONS = {
    'bolt': 'M13 3L5 14h6l-1 7 8-11h-6z',
    'calendar': 'M4 6h16v14H4zM4 10h16M8 3v5M16 3v5',
    'pulse': 'M3 12h4l3-7 4 14 3-7h4',
    'merge': 'M7 4a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM7 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM17 12a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM7 8v8M7 8c0 4 4 6 10 6',
    'issue': 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8v5M12 16v.01',
    'star': 'M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z',
    'users': 'M9 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM2 21c0-4 3-6 7-6s7 2 7 6M16 4a4 4 0 0 1 0 8M18 15c2.5.6 4 2.5 4 6',
    'repo': 'M5 5a2 2 0 0 1 2-2h12v15H7a2 2 0 0 0-2 2zM5 20a2 2 0 0 0 2 1h12M9 7h6',
    'git': 'M6 3v12M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 9a9 9 0 0 1-9 9',
}


def icon(name, x, y, size, color):
    k = size / 24
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({k:.4f})" fill="none" stroke="{color}" stroke-width="{1.9 / k:.2f}" '
            f'stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></g>')


LEVELS = ['NONE', 'FIRST_QUARTILE', 'SECOND_QUARTILE', 'THIRD_QUARTILE', 'FOURTH_QUARTILE']


# ───────────────────────────── data ─────────────────────────────

def graphql(query, variables, token):
    request = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': query, 'variables': variables}).encode(),
        headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json',
                 'User-Agent': 'profile-telemetry-cards'})
    with urllib.request.urlopen(request, timeout=45) as response:
        result = json.load(response)
    if result.get('errors'):
        raise RuntimeError('GitHub GraphQL request failed: ' + str(result['errors']))
    return result['data']


CALENDAR = 'contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}'


def fetch(login, token):
    user = graphql('''query($login:String!){user(login:$login){
        login createdAt
        followers{totalCount}
        repositories(privacy:PUBLIC,ownerAffiliations:OWNER){totalCount}
        repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST,ISSUE,PULL_REQUEST_REVIEW],includeUserRepositories:false){totalCount}
        pullRequests(states:MERGED){totalCount}
        issues{totalCount}
        contributionsCollection{''' + CALENDAR + '''}
    }}''', {'login': login}, token)['user']
    if not user:
        raise RuntimeError('GitHub account not found')

    # One contribution calendar per calendar year since the account was created.
    first = int(user['createdAt'][:4])
    now = dt.datetime.now(dt.timezone.utc)
    parts = []
    for year in range(first, now.year + 1):
        parts.append(f'y{year}: contributionsCollection(from:"{year}-01-01T00:00:00Z",to:"{year}-12-31T23:59:59Z")'
                     f'{{{CALENDAR}}}')
    years = graphql('query($login:String!){user(login:$login){' + ' '.join(parts) + '}}', {'login': login}, token)['user']
    user['years'] = {key[1:]: value for key, value in years.items()}

    repos, cursor = [], None
    while True:
        page = graphql('''query($login:String!,$cursor:String){user(login:$login){
            repositories(first:100,after:$cursor,privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false){
              nodes{name stargazerCount languages(first:100){edges{size node{name color}}}}
              pageInfo{hasNextPage endCursor}}}}''', {'login': login, 'cursor': cursor}, token)['user']['repositories']
        repos.extend(page['nodes'])
        if not page['pageInfo']['hasNextPage']:
            break
        cursor = page['pageInfo']['endCursor']
    user['publicRepositories'] = repos
    user['generatedAt'] = now.strftime('%Y-%m-%d %H:%M UTC')
    return user


def days_of(calendar):
    return [d for week in calendar['weeks'] for d in week['contributionDays']]


def streaks(data):
    """Current and longest streak across every year fetched, GitHub-style."""
    counts = {}
    for year in data.get('years', {}).values():
        for d in days_of(year['contributionCalendar']):
            counts[d['date']] = d['contributionCount']
    for d in days_of(data['contributionsCollection']['contributionCalendar']):
        counts[d['date']] = d['contributionCount']
    today = data['generatedAt'][:10]
    dates = sorted(d for d in counts if d <= today)
    if not dates:
        return (0, None, None), (0, None, None)
    best, run, start = (0, None, None), 0, None
    for date in dates:
        if counts[date] > 0:
            if run == 0:
                start = date
            run += 1
            if run > best[0]:
                best = (run, start, date)
        else:
            run = 0
    # Current streak: an empty "today" does not break it yet.
    idx = len(dates) - 1
    if counts[dates[idx]] == 0:
        idx -= 1
    end = dates[idx] if idx >= 0 else None
    cur = 0
    while idx >= 0 and counts[dates[idx]] > 0:
        cur += 1
        idx -= 1
    return (cur, dates[idx + 1] if cur else None, end if cur else None), best


# ───────────────────────────── svg helpers ─────────────────────────────

def t(x, y, value, size=13, fill='#000', weight=400, font=SANS, anchor='start', extra=''):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(str(value))}</text>')


def fmt_bytes(n):
    return f'{n / 1_048_576:.1f} MB' if n >= 1_048_576 else f'{max(1, round(n / 1024))} KB'


def frame(c, height, label, meta, body, title, desc):
    style = (
        '<style>'
        '.in{opacity:1}'
        '.pop{opacity:1}'
        '.draw{stroke-dasharray:1200;stroke-dashoffset:0}'
        '.pulse{animation:pulse 2.4s ease-in-out infinite}'
        '@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}'
        '.comet{opacity:0}'
        '.sweep{opacity:0}'
        '@media (prefers-reduced-motion:reduce){.pulse{animation:none}}'
        '</style>'
    )
    defs = (
        f'<defs>'
        f'<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c["panel"]}"/>'
        f'<stop offset="1" stop-color="{c["bg"]}"/></linearGradient>'
        f'<linearGradient id="acc" x1="0" x2="1"><stop offset="0" stop-color="{c["accent"]}"/>'
        f'<stop offset="1" stop-color="{c["muted"]}"/></linearGradient>'
        f'<clipPath id="cl"><rect width="{WIDTH}" height="{height}" rx="18"/></clipPath></defs>'
    )
    chrome = (
        f'<g clip-path="url(#cl)"><rect width="{WIDTH}" height="{height}" fill="url(#bg)"/></g>'
        f'<rect x=".5" y=".5" width="{WIDTH - 1}" height="{height - 1}" rx="18" fill="none" stroke="{c["line"]}" stroke-width="1"/>'
        f'<circle class="pulse" cx="33" cy="33" r="4" fill="{c["accent"]}"/>'
        + t(46, 37.5, label, 11.5, c['accent'], 700, MONO, extra='letter-spacing="3"')
        + t(WIDTH - 28, 37.5, meta, 10.5, c['muted'], 600, MONO, 'end', 'letter-spacing="1.6"')
    )
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
            f'role="img" aria-labelledby="t d"><title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>'
            f'{style}{defs}{chrome}{body}</svg>\n')


def tile(c, x, y, w, h, label, value, unit='', sub='', delay=0.0, value_size=30, ic=None, col=None):
    out = f'<g class="in" style="animation-delay:{delay:.2f}s">'
    out += f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="12" fill="{c["panel"]}" fill-opacity=".9" stroke="{c["line"]}"/>'
    if ic:
        col = col or c['accent']
        s = 26 if value_size >= 28 else 22
        out += (f'<rect x="{x + w - s - 12:.1f}" y="{y + 12}" width="{s}" height="{s}" rx="7" fill="{col}" fill-opacity=".12" stroke="{col}" stroke-opacity=".4"/>'
                + icon(ic, x + w - s - 12 + s * .2, y + 12 + s * .2, s * .6, col))
    out += t(x + 16, y + 24, label, 11.5, c['muted'], 600)
    out += t(x + 16, y + 24 + value_size + 6, value, value_size, c['ink'], 800)
    if unit:
        width = len(str(value)) * value_size * 0.6
        out += t(x + 22 + width, y + 24 + value_size + 6, unit[:-1] if str(value) == '1' and unit.endswith('s') else unit, 12.5, c['muted'], 600)
    if sub:
        out += t(x + 16, y + h - 14, sub, 9.5, c['dim'], 600, MONO, extra='letter-spacing="1.2"')
    return out + '</g>'


# ───────────────────────────── cards ─────────────────────────────

def contributions_card(data, theme, mobile=False):
    (current, *_), (longest, *_) = streaks(data)
    weeks = [[(dt.date.fromisoformat(d['date']), d['contributionCount'], LEVELS.index(d['contributionLevel']) if d['contributionLevel'] in LEVELS else 0)
              for d in week['contributionDays']] for week in data['contributionsCollection']['contributionCalendar']['weeks']]
    return profile_art.city(weeks, current, longest, dt.date.fromisoformat(data['generatedAt'][:10]), mobile, theme)


def overview_card(data, c):
    years = data.get('years', {})
    yearly = {int(y): v['contributionCalendar']['totalContributions'] for y, v in years.items()}
    all_time = sum(yearly.values())
    today = dt.date.fromisoformat(data['generatedAt'][:10])
    ytd = yearly.get(today.year, 0)
    elapsed = today.timetuple().tm_yday
    since = int(data.get('createdAt', str(today.year))[:4])

    monthly, cumulative, run = {}, [], 0
    for y, v in sorted(years.items()):
        for d in days_of(v['contributionCalendar']):
            monthly[d['date'][:7]] = monthly.get(d['date'][:7], 0) + d['contributionCount']
            if d['date'][:4] == str(today.year) and d['date'] <= data['generatedAt'][:10]:
                run += d['contributionCount']
                cumulative.append(run)
    first_active = next((k for k in sorted(monthly) if monthly[k]), None)
    months = [monthly[k] for k in sorted(monthly) if first_active and k >= first_active][-24:]
    calendar = data['contributionsCollection']['contributionCalendar']
    weekly = [sum(d['contributionCount'] for d in w['contributionDays']) for w in calendar['weeks']]
    active = sum(1 for d in days_of(calendar) if d['contributionCount'])

    height = 300
    body = ''
    tw = (WIDTH - 56 - 2 * 14) / 3

    def spark_line(x, y, w, h, series, delay, gid):
        if len(series) < 2 or max(series) == 0:
            return ''
        hi = max(series)
        p = [(x + i * w / (len(series) - 1), y + h - h * v / hi) for i, v in enumerate(series)]
        line = ' '.join(f'{px:.1f},{py:.1f}' for px, py in p)
        area = f'{x:.1f},{y + h:.1f} {line} {x + w:.1f},{y + h:.1f}'
        return (f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0" stop-color="{c["accent"]}" stop-opacity=".3"/>'
                f'<stop offset="1" stop-color="{c["accent"]}" stop-opacity="0"/></linearGradient></defs>'
                f'<polygon class="pop" style="animation-delay:{delay + .6:.2f}s" points="{area}" fill="url(#{gid})"/>'
                f'<polyline class="draw" points="{line}" fill="none" stroke="{c["accent"]}" stroke-width="1.8" '
                f'stroke-linejoin="round" stroke-linecap="round"/>'
                f'<circle class="pop" style="animation-delay:{delay + 1.5:.2f}s" cx="{p[-1][0]:.1f}" cy="{p[-1][1]:.1f}" r="3" fill="{c["accent"]}"/>')

    def spark_bars(x, y, w, h, series, delay, gid):
        if not series or max(series) == 0:
            return ''
        hi, bw = max(series), w / len(series)
        out = ''
        for i, v in enumerate(series):
            bh = max(1.2, h * v / hi)
            out += (f'<rect class="pop" style="animation-delay:{delay + .3 + i * .012:.2f}s" x="{x + i * bw + .6:.1f}" '
                    f'y="{y + h - bh:.1f}" width="{max(1, bw - 1.2):.1f}" height="{bh:.1f}" rx="1" '
                    f'fill="{c["accent"] if v else c["line"]}" fill-opacity="{.35 + .65 * v / hi if v else 1:.2f}"/>')
        return out

    tops = [
        ('Contributions · all time', f'{all_time:,}', '', f'SINCE {since} · MONTHLY TREND', spark_line, months),
        (f'Contributions · {today.year}', f'{ytd:,}', '', f'AVG {ytd / max(1, elapsed):.1f}/DAY · YEAR TO DATE', spark_line, cumulative),
        ('Active days · 12 months', f'{active}', 'days', 'WEEKLY CADENCE', spark_bars, weekly),
    ]
    for i, (label, value, unit, sub, fn, series) in enumerate(tops):
        x = 28 + i * (tw + 14)
        body += tile(c, x, 58, tw, 128, label, value, unit, sub, .05 + i * .1, ic=('git', 'calendar', 'pulse')[i],
                     col=(c['accent'], c['cyan'], c['violet'])[i])
        body += fn(x + 16, 118, tw - 32, 36, series, .2 + i * .1, f'sg{i}')

    stars = sum(r['stargazerCount'] for r in data['publicRepositories'])
    langs = {e['node']['name'] for r in data['publicRepositories'] for e in r['languages']['edges']}
    bottoms = [
        ('PRs merged', data.get('pullRequests', {}).get('totalCount', 0), 'AUTHORED', 'merge', c['violet']),
        ('Issues', data.get('issues', {}).get('totalCount', 0), 'ALL TIME', 'issue', c['gold']),
        ('Stars', stars, 'FORKS EXCL.', 'star', c['gold']),
        ('Followers', data['followers']['totalCount'], 'GITHUB', 'users', c['cyan']),
        ('Public repos', data['repositories']['totalCount'], f'{len(langs)} LANGUAGES', 'repo', c['accent']),
        ('Contributed', data.get('repositoriesContributedTo', {}).get('totalCount', 0), 'OTHER REPOS', 'bolt', c['accent']),
    ]
    bw = (WIDTH - 56 - 5 * 12) / 6
    for i, (label, value, sub, ic, col) in enumerate(bottoms):
        body += tile(c, 28 + i * (bw + 12), 200, bw, 82, label, f'{value:,}', '', sub, .35 + i * .06, 24, ic, col)

    desc = (f'GitHub overview for {data["login"]}: {all_time} contributions all time, {ytd} in {today.year}, '
            f'{stars} stars, {data["followers"]["totalCount"]} followers.')
    meta = f'@{data["login"]} · PUBLIC ACTIVITY'.upper()
    return frame(c, height, 'OVERVIEW', meta, body, 'Overview', desc)


def languages_card(data, c):
    sizes, colors, repos = {}, {}, {}
    for repo in data['publicRepositories']:
        for edge in repo['languages']['edges']:
            name = edge['node']['name']
            sizes[name] = sizes.get(name, 0) + edge['size']
            colors[name] = edge['node']['color'] or c['muted']
            repos[name] = repos.get(name, 0) + 1
    ordered = sorted(sizes.items(), key=lambda kv: kv[1], reverse=True)
    total = sum(sizes.values())
    visible = ordered[:8]
    if len(ordered) > 8:
        visible.append(('Other', sum(n for _, n in ordered[8:])))
    # Single-color Zinc monochrome tonal scale for minimal aesthetic consistency.
    mono_scale = (
        ['#FAFAFA', '#E4E4E7', '#D4D4D8', '#A1A1AA', '#71717A', '#52525B', '#3F3F46', '#27272A', '#18181B']
        if c['bg'] == '#09090B' else
        ['#09090B', '#18181B', '#27272A', '#3F3F46', '#52525B', '#71717A', '#A1A1AA', '#D4D4D8', '#E4E4E7']
    )
    for i, (name, _) in enumerate(visible):
        colors[name] = mono_scale[min(i, len(mono_scale) - 1)]
    height = 340
    body = ''

    # Donut.
    cx, cy, r, sw = 168, 194, 92, 26
    circ = 2 * math.pi * r
    body += f'<circle cx="{cx}" cy="{cy}" r="{r + sw / 2 + 10}" fill="none" stroke="{c["line"]}" stroke-dasharray="2 5"/>'
    body += f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{c["line"]}" stroke-width="{sw}"/>'
    start = 0.0
    for i, (name, value) in enumerate(visible if total else []):
        frac = value / total
        col = colors.get(name, c['muted'])
        tip = f'<title>{escape(name)}: {100 * frac:.1f}%</title>'
        anim = f'class="pop" style="animation-delay:{.2 + i * .1:.2f}s"'
        if frac >= .999:
            body += f'<circle {anim} cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="{sw}">{tip}</circle>'
        elif frac * circ > .8:
            gap = min(.012, frac / 4)
            a0 = 2 * math.pi * (start + gap / 2) - math.pi / 2
            a1 = 2 * math.pi * (start + frac - gap / 2) - math.pi / 2
            x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
            x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
            large = 1 if (a1 - a0) > math.pi else 0
            body += (f'<path {anim} d="M{x0:.2f} {y0:.2f}A{r} {r} 0 {large} 1 {x1:.2f} {y1:.2f}" fill="none" '
                     f'stroke="{col}" stroke-width="{sw}">{tip}</path>')
        start += frac
    body += f'<circle cx="{cx}" cy="{cy}" r="{r - sw / 2 - 8}" fill="{c["panel"]}" stroke="{c["line"]}"/>'
    if total:
        top, tv = visible[0]
        body += t(cx, cy - 4, f'{100 * tv / total:.1f}%', 30, c['ink'], 900, anchor='middle')
        body += t(cx, cy + 18, top, 13, colors.get(top, c['accent']), 800, anchor='middle')
        body += t(cx, cy + 36, f'{len(ordered)} LANGUAGES', 9, c['dim'], 700, MONO, 'middle', 'letter-spacing="1.4"')
    else:
        body += t(cx, cy + 4, 'No data yet', 13, c['muted'], 600, anchor='middle')

    # Ranked bars.
    lx, right = 330, WIDTH - 28
    head = lambda x, s_, a='start': t(x, 72, s_, 9.5, c['dim'], 700, MONO, a, 'letter-spacing="1.4"')
    body += head(lx, 'LANGUAGE') + head(right - 196, 'REPOS', 'end') + head(right - 120, 'SIZE', 'end') + head(right, 'SHARE', 'end')
    body += f'<line x1="{lx}" y1="82" x2="{right}" y2="82" stroke="{c["line"]}"/>'
    top_pct = 100 * visible[0][1] / total if total else 1
    for i, (name, value) in enumerate(visible):
        y = 108 + i * 25
        pct = 100 * value / total
        col = colors.get(name, c['muted'])
        body += f'<g class="in" style="animation-delay:{.2 + i * .07:.2f}s">'
        body += f'<rect x="{lx}" y="{y - 10}" width="10" height="10" rx="2.5" fill="{col}"/>'
        body += t(lx + 18, y, name, 12.5, c['ink'], 700)
        bx, bw = lx + 130, right - 230 - (lx + 130)
        body += f'<rect x="{bx}" y="{y - 7}" width="{bw}" height="6" rx="3" fill="{c["line"]}"/>'
        body += f'<rect x="{bx}" y="{y - 7}" width="{max(3, bw * pct / top_pct):.1f}" height="6" rx="3" fill="{col}"/>'
        body += t(right - 196, y, repos.get(name, '—'), 11.5, c['muted'], 600, MONO, 'end')
        body += t(right - 120, y, fmt_bytes(value), 11.5, c['muted'], 600, MONO, 'end')
        body += t(right, y, f'{pct:.1f}%', 12, c['ink'], 800, MONO, 'end')
        body += '</g>'

    n_repos = len(data['publicRepositories'])
    body += t(28, height - 20, f'{len(ordered)} languages · {n_repos} source repositories · {fmt_bytes(total)} of code', 11, c['muted'], 600)
    body += t(right, height - 20, 'BY BYTES · FORKS EXCLUDED', 10, c['dim'], 600, MONO, 'end', 'letter-spacing="1.2"')
    desc = ('Language breakdown: ' + ', '.join(f'{n} {100 * v / total:.1f}%' for n, v in visible)) if total else 'No language data.'
    return frame(c, height, 'LANGUAGES', 'PUBLIC SOURCE REPOSITORIES · LIVE', body, 'Languages', desc)


def activity_panel(data):
    calendar = data['contributionsCollection']['contributionCalendar']
    sizes = {}
    for repo in data['publicRepositories']:
        for edge in repo['languages']['edges']:
            sizes[edge['node']['name']] = sizes.get(edge['node']['name'], 0) + edge['size']
    total = sum(sizes.values()) or 1
    languages = sorted(((name, size / total) for name, size in sizes.items()), key=lambda kv: kv[1], reverse=True)
    if len(languages) > 5:
        languages = languages[:4] + [('Other', sum(share for _, share in languages[4:]))]
    numbers = [
        (f"{calendar['totalContributions']:,}", 'contributions in 12 months'),
        (f"{sum(1 for d in days_of(calendar) if d['contributionCount'])}", 'active days'),
        (f"{data['pullRequests']['totalCount']:,}", 'pull requests merged'),
        (f'{len(sizes)}', 'languages'),
    ]
    weeks = [(dt.date.fromisoformat(w['contributionDays'][0]['date']), sum(d['contributionCount'] for d in w['contributionDays'])) for w in calendar['weeks']]
    days = [(dt.date.fromisoformat(d['date']), d['contributionCount']) for w in calendar['weeks'] for d in w['contributionDays']]
    return profile_art.live(numbers, languages, weeks, days)


def render(data):
    out = {}
    for theme, c in THEMES.items():
        out[f'contributions.{theme}.svg'] = contributions_card(data, theme)
        out[f'contributions-mobile.{theme}.svg'] = contributions_card(data, theme, True)
        out[f'overview.{theme}.svg'] = overview_card(data, c)
        out[f'languages.{theme}.svg'] = languages_card(data, c)
    return out


def main():
    parser = argparse.ArgumentParser(description='Render the README telemetry cards.')
    parser.add_argument('--data', type=Path, help='render from a saved JSON payload instead of the API')
    parser.add_argument('--dump', type=Path, help='also save the fetched payload to this path')
    args = parser.parse_args()
    if args.data:
        data = json.loads(args.data.read_text())
    else:
        token = os.environ.get('METRICS_TOKEN') or os.environ.get('GITHUB_TOKEN')
        if not token:
            raise SystemExit('GITHUB_TOKEN is required; existing cards were not changed.')
        data = fetch(os.environ.get('PROFILE_USERNAME', 'Bhavish-S'), token)
        if args.dump:
            args.dump.write_text(json.dumps(data))
    cards = render(data)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in cards.items():
        (OUT / name).write_text(content)
    profile_art.write(profile_art.OUT, activity_panel(data))
    print(f'Updated {len(cards)} profile cards for {data["login"]} at {data["generatedAt"]}.')


if __name__ == '__main__':
    main()
