"""Save the outlines that let a letter change weight, for the header, the chapter titles and the closing.

Geist is a variable font with masters at weights 100, 400 and 900. Between two masters every point moves in a straight
line, so these three outlines give every weight in between. Needs fonttools and brotli, and the font from npm (geist).

    python tools/weigh_letters.py path/to/Geist-Variable.ttf
"""
import json
import sys
from pathlib import Path

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

LETTERS = sorted(set('Bhavish S Let’s build Who I am The route so far AI systems Products in use How I build Toolkit Live activity Recognition') - {' '})
COMMAND = {'moveTo': 'M', 'lineTo': 'L', 'qCurveTo': 'Q', 'curveTo': 'C', 'closePath': 'Z', 'endPath': 'Z'}


def outline(font, letter):
    glyphs, name = font.getGlyphSet(), font.getBestCmap()[ord(letter)]
    pen = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(pen)
    shape, points = '', []
    for op, args in pen.value:
        if op == 'qCurveTo':  # spell out the points TrueType leaves implied
            for i, a in enumerate(args[:-1]):
                b = args[i + 1]
                end = b if i == len(args) - 2 else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                shape += 'Q'
                points += [a, end]
        else:
            shape += COMMAND[op]
            points += args
    return shape, [round(n, 1) for p in points for n in p], font['hmtx'][name][0]


def main():
    out = {}
    for weight in (100, 400, 900):
        font = instantiateVariableFont(TTFont(sys.argv[1]), {'wght': weight})
        scale = 1000 / font['head'].unitsPerEm
        for letter in LETTERS:
            shape, points, advance = outline(font, letter)
            entry = out.setdefault(letter, {'shape': shape, 'at': [], 'advance': []})
            assert entry['shape'] == shape, f'{letter} changes structure between weights'
            entry['at'].append([round(n * scale, 1) for n in points])
            entry['advance'].append(round(advance * scale, 1))
        space = font['hmtx'][font.getBestCmap()[32]][0] * scale
        out.setdefault(' ', {'shape': '', 'at': [[], [], []], 'advance': []})['advance'].append(round(space, 1))
    Path(__file__).with_name('letters.json').write_text(json.dumps(out, separators=(',', ':'), ensure_ascii=False) + '\n')
    print(f'Saved {len(out)} letters.')


if __name__ == '__main__':
    main()
