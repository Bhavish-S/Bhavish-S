"""Turn random noise into a name with a real diffusion sampler, and save each particle's path.

The data distribution is a dense set of points inside the letters. For a finite set of points
the ideal denoiser has a closed form (a softmax-weighted average of the data), so no training is
needed: this is the exact score that a neural diffusion model would try to learn.

Needs numpy and Pillow:  python3 tools/diffuse_name.py [YYYY-MM-DD]
"""
import datetime as dt
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

HERE = Path(__file__).parent
KIT = json.loads((HERE / 'type.json').read_text(encoding='utf-8'))['bold']


def contours(d):
    """Flatten an outline made of M, L, H, V, Q and Z into polygons."""
    out, pen = [], (0, 0)
    for op, args in re.findall(r'([MLHVQZ])([^MLHVQZ]*)', d):
        v = [float(n) for n in re.findall(r'-?\d*\.?\d+', args)]
        if op == 'M':
            pen = (v[0], v[1])
            out.append([pen])
            v = v[2:]
            op = 'L'
        size = {'L': 2, 'H': 1, 'V': 1, 'Q': 4, 'Z': 1}[op]
        for i in range(0, len(v), size):
            a = v[i:i + size]
            if op == 'Q':
                p, q, r = pen, a[:2], a[2:]
                out[-1] += [tuple((1 - t) ** 2 * p[k] + 2 * t * (1 - t) * q[k] + t * t * r[k] for k in (0, 1)) for t in np.linspace(.1, 1, 10)]
            else:
                out[-1].append({'L': lambda: (a[0], a[1]), 'H': lambda: (a[0], pen[1]), 'V': lambda: (pen[0], a[0])}[op]())
            pen = out[-1][-1]
    return out


def letters(text, x, y, size, width, height):
    """Pixels inside the text, at twice the drawing's scale."""
    page, pen = Image.new('1', (width * 2, height * 2)), 0
    for i, ch in enumerate(text):
        if ch == ' ':
            pen += KIT['space']
            continue
        for shape in contours(KIT['glyphs'][ch][1]):
            layer = Image.new('1', page.size)
            ImageDraw.Draw(layer).polygon([(2 * (x + (pen + a) * size / 1000), 2 * (y + b * size / 1000)) for a, b in shape], fill=1)
            page = ImageChops.logical_xor(page, layer)
        pen += KIT['glyphs'][ch][0] + KIT['kern'].get(text[i:i + 2], 0)
    return np.argwhere(np.array(page))[:, ::-1] / 2


def sample(data, count, centre, scale, rng, steps=90, keep=9):
    """Deterministic (DDIM) sampling from pure noise, using the exact denoiser."""
    y = (data - centre) / scale
    noise = np.geomspace(14, .004, steps)
    x = rng.normal(size=(count, 2)) * noise[0]
    path = [x / np.sqrt(1 + noise[0] ** 2)]
    for now, then in zip(noise, noise[1:]):
        logits = -((x[:, None] - y[None]) ** 2).sum(-1) / (2 * now * now)
        weight = np.exp(logits - logits.max(1, keepdims=True))
        clean = weight @ y / weight.sum(1, keepdims=True)
        x = clean + (x - clean) * then / now
        path.append(x / np.sqrt(1 + then ** 2))
    path = np.stack(path, 1) * scale + centre
    # Keep points evenly spaced along the distance travelled.
    out = []
    for p in path:
        far = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        at = np.linspace(0, far[-1], keep)
        out.append(np.c_[np.interp(at, far, p[:, 0]), np.interp(at, far, p[:, 1])].round().astype(int).tolist())
    return out


RUNS = {  # text, x, baseline, size, canvas, particles, centre and spread of the noise
    'wide': ('Bhavish S', 52, 298, 190, 1000, 580, 1500, (500, 262), (235, 125)),
    'phone': ('Bhavish S', 26, 236, 91, 480, 560, 620, (240, 210), (118, 100)),
    'end-wide': ('Let’s build', 203, 214, 122, 1000, 460, 900, (500, 180), (235, 95)),
    'end-phone': ('Let’s build', 46, 200, 80, 480, 430, 420, (240, 170), (118, 85)),
}


def run(name, seed):
    text, x, y, size, width, height, count, centre, scale = RUNS[name]
    rng = np.random.default_rng([seed, list(RUNS).index(name)])
    inside = letters(text, x, y, size, width, height)
    data = inside[rng.choice(len(inside), 4200, replace=False)]
    return dict(x=x, y=y, size=size, paths=sample(data, count, np.array(centre), np.array(scale), rng))


def main():
    # The ISO week is the seed, so every week has its own noise and its own artwork.
    year, week, _ = (dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.datetime.now(dt.timezone.utc).date()).isocalendar()
    with ProcessPoolExecutor() as pool:
        jobs = {name: pool.submit(run, name, year * 100 + week) for name in RUNS}
        result = {name: job.result() for name, job in jobs.items()}
    result['edition'] = f'{year}.{week:02d}'
    (HERE / 'diffusion.json').write_text(json.dumps(result, separators=(',', ':')), encoding='utf-8')
    print('Edition', result['edition'], {k: len(result[k]['paths']) for k in RUNS})


if __name__ == '__main__':
    main()
