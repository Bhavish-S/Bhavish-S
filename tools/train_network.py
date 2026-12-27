#!/usr/bin/env python3
"""Train the network drawn in the profile header, on noughts and crosses. Needs numpy.

An 18-32-32-9 multilayer perceptron learns the move choices of a perfect player from
every position where O is to move. It then plays every possible game against X, and the
weights are saved to network.json only if it never loses.
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def winner(b):
    for i, j, k in LINES:
        if b[i] and b[i] == b[j] == b[k]:
            return b[i]
    return 0


def put(b, i, p):
    return b[:i] + (p,) + b[i + 1:]


@lru_cache(None)
def value(b, p):
    """Outcome for O (player 2) under perfect play; sooner wins and later losses are better."""
    w = winner(b)
    if w:
        return (1 if w == 2 else -1) * (1 + b.count(0))
    if 0 not in b:
        return 0
    return (max if p == 2 else min)(value(put(b, i, p), 3 - p) for i in range(9) if not b[i])


def positions():
    seen, stack = set(), [((0,) * 9, 1)]
    while stack:
        b, p = stack.pop()
        if (b, p) in seen or winner(b) or 0 not in b:
            continue
        seen.add((b, p))
        stack += [(put(b, i, p), 3 - p) for i in range(9) if not b[i]]
    return sorted(b for b, p in seen if p == 2)


def encode(boards):
    b = np.array(boards)
    return np.concatenate([b == 1, b == 2], 1).astype(float)


def forward(params, x):
    acts = [x]
    for n, (w, bias) in enumerate(params):
        x = x @ w + bias
        x = np.tanh(x) if n < len(params) - 1 else x
        acts.append(x)
    return acts


def play_all(params):
    """Play every line X can choose. Returns (O wins, draws, X wins)."""
    score, stack = [0, 0, 0], [(0,) * 9]
    while stack:
        b = stack.pop()
        for i in (i for i in range(9) if not b[i]):
            n = put(b, i, 1)
            if winner(n):
                score[2] += 1
            elif 0 not in n:
                score[1] += 1
            else:
                out = forward(params, encode([n]))[-1][0]
                n = put(n, max((j for j in range(9) if not n[j]), key=lambda j: out[j]), 2)
                if winner(n):
                    score[0] += 1
                else:
                    stack.append(n)
    return score


def main():
    rng = np.random.default_rng(7)
    boards = positions()
    x, y = encode(boards), np.zeros((len(boards), 9))
    for n, b in enumerate(boards):
        v = {i: value(put(b, i, 2), 1) for i in range(9) if not b[i]}
        best = [i for i in v if v[i] == max(v.values())]
        y[n, best] = 1 / len(best)
    sizes = [18, 32, 32, 9]
    params = [[rng.normal(0, 1 / np.sqrt(a), (a, b)), np.zeros(b)] for a, b in zip(sizes, sizes[1:])]
    m = [[np.zeros_like(p) for p in layer] for layer in params]
    s = [[np.zeros_like(p) for p in layer] for layer in params]
    steps = 6000
    for t in range(1, steps + 1):
        acts = forward(params, x)
        e = np.exp(acts[-1] - acts[-1].max(1, keepdims=True))
        p = e / e.sum(1, keepdims=True)
        d = (p - y) / len(x)
        lr = .012 * .5 * (1 + np.cos(np.pi * t / steps)) + 1e-5
        for n in range(len(params) - 1, -1, -1):
            grads = [acts[n].T @ d + 2e-6 * params[n][0], d.sum(0)]
            d = (d @ params[n][0].T) * (1 - acts[n] ** 2)
            for k in (0, 1):
                m[n][k] = .9 * m[n][k] + .1 * grads[k]
                s[n][k] = .999 * s[n][k] + .001 * grads[k] ** 2
                params[n][k] -= lr * (m[n][k] / (1 - .9 ** t)) / (np.sqrt(s[n][k] / (1 - .999 ** t)) + 1e-8)
    params = [[np.round(k, 3) for k in layer] for layer in params]
    out = forward(params, x)[-1]
    legal = np.where(np.array(boards) == 0, out, -1e9).argmax(1)
    accuracy = float((y[np.arange(len(x)), legal] > 0).mean())
    won, drawn, lost = play_all(params)
    count = sum(w.size + b.size for w, b in params)
    print(f'{len(boards)} positions, {count} parameters, accuracy {accuracy:.4f}, games: {won} won, {drawn} drawn, {lost} lost')
    if lost:
        raise SystemExit('The network can be beaten; not saved.')
    Path(__file__).with_name('network.json').write_text(json.dumps(dict(
        layers=[dict(w=w.tolist(), b=b.tolist()) for w, b in params], positions=len(boards), parameters=count,
        accuracy=accuracy, won=won, drawn=drawn, lost=lost), separators=(',', ':')))


if __name__ == '__main__':
    main()
