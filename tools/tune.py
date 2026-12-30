"""Helpers for music: load, save, resample, loudness."""

import wave

import numpy as np


def load(f):
    w = wave.open(f)
    a = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).astype(np.float32) / 32768
    return a, w.getframerate()


def save(f, a, r):
    w = wave.open(f, "wb")
    w.setnchannels(a.shape[1])
    w.setsampwidth(2)
    w.setframerate(r)
    w.writeframes(np.clip(np.round(a * 32767), -32768, 32767).astype("<i2").tobytes())
    w.close()


def good(n):
    """next length that is quick to transform"""
    while True:
        m = n
        for p in (2, 3, 5, 7):
            while m % p == 0:
                m //= p
        if m == 1:
            return n
        n += 1


def resample(a, r, to):
    """exact band-limited change of the sampling rate"""
    if r == to:
        return a
    from math import gcd

    g = gcd(r, to)
    u, d = to // g, r // g
    k = good(-(-(len(a) + r) // d))
    n = k * d
    out = []
    for c in range(a.shape[1]):
        F = np.fft.rfft(a[:, c], n)
        m = k * u
        G = np.zeros(m // 2 + 1, complex)
        q = min(len(F), len(G))
        G[:q] = F[:q]
        e = int(q * 0.985)
        G[e:q] *= np.cos(np.linspace(0, np.pi / 2, q - e))
        out.append(np.fft.irfft(G, m) * (m / n))
    return np.stack(out, 1)[: int(len(a) * to / r)].astype(np.float32)


def kweight(a, r):
    n = good(len(a) + r)
    f = np.fft.rfftfreq(n, 1 / r)
    s = 2j * np.pi * f
    w0 = 2 * np.pi * 1681.97
    Q = 0.7072
    Vh = 10 ** (3.99984 / 20)
    Vb = Vh**0.4997
    H1 = (Vh * s * s + Vb * w0 / Q * s + w0 * w0) / (s * s + w0 / Q * s + w0 * w0)
    w1 = 2 * np.pi * 38.135
    q = 0.5003
    H2 = s * s / (s * s + w1 / q * s + w1 * w1)
    return np.stack([np.fft.irfft(np.fft.rfft(a[:, c], n) * H1 * H2, n)[: len(a)] for c in range(a.shape[1])], 1)


def lufs(a, r):
    """integrated loudness (BS.1770, with gates)"""
    k = kweight(a, r)
    h = r // 10
    e = (k**2).sum(1)
    c = np.concatenate([[0], np.cumsum(e, dtype=np.float64)])
    i = np.arange(0, len(e) - 4 * h, h)
    z = (c[i + 4 * h] - c[i]) / (4 * h)
    L = -0.691 + 10 * np.log10(z + 1e-12)
    g = z[L > -70]
    t = -0.691 + 10 * np.log10(g.mean()) - 10
    g = z[(L > -70) & (L > t)]
    return -0.691 + 10 * np.log10(g.mean())
