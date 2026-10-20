"""Which minimum-phase responses reproduce a measured step, and what bandwidth do they imply?

Written 2026-10-20 for the EE_Calculator rise-time explainer, after a DHO924S
was measured against a 30 ps pulser.

Given a measured 10-90 rise time, overshoot and preshoot, this searches a
family of minimum-phase networks (two-pole sections across Q, optionally with
a further real pole, a further biquad, or a causal skin-effect loss) for those
that reproduce the aberrations, and reports the distribution of the
rise-time-bandwidth constant across them.

The point is that the extremes of such a search are an artefact of the
sampling grid, while the bulk of the distribution is not. An earlier coarser
grid missed a high-Q-plus-low-pole combination and under-reported the upper
bound by 3 %, which changed a published conclusion.

Any instrument whose step you have measured can be characterised this way; the
measurement at the top is the one in docs/Risetime_Deembedding.html. numpy only.
"""

import math

import numpy as np

# --- the measurement -------------------------------------------------------
RISE_NS = 1.6502          # 10-90 rise time
FALL_NS = 1.5528          # 10-90 fall time, source already de-embedded
OVERSHOOT = 4.3           # per cent
PRESHOOT_MAX = 1.0        # per cent, the measured value plus its spread
OVER_TOL = 0.3            # accept overshoot within this many points

N, T = 1 << 20, 400.0
dt = T / N
t = (np.arange(N) - N // 2) * dt
f = np.fft.fftfreq(N, dt)


def stats(H):
    """overshoot %, preshoot %, and tr(10-90) * f_3dB for a transfer function"""
    imp = np.fft.fftshift(np.real(np.fft.ifft(H)))
    s = np.cumsum(imp)
    s /= s[-1]
    i50 = int(np.argmax(s >= 0.5))
    over = (s[i50:].max() - 1) * 100
    pre = max(0.0, -s[:i50].min()) * 100

    def cross(level, before):
        if before:
            idx = np.nonzero(s[:i50] <= level)[0]
            i = idx[-1] if len(idx) else 0
        else:
            idx = np.nonzero(s[i50:] >= level)[0]
            i = i50 + (idx[0] if len(idx) else 0) - 1
        y0, y1 = s[i], s[i + 1]
        return t[i] + (level - y0) / (y1 - y0) * dt

    tr = cross(0.9, False) - cross(0.1, True)
    mag = np.abs(H)
    pos = f > 0
    fp, mp = f[pos], mag[pos]
    i = np.argmax(mp <= 1 / math.sqrt(2))
    f3 = fp[i - 1] + (1 / math.sqrt(2) - mp[i - 1]) / (mp[i] - mp[i - 1]) * (fp[i] - fp[i - 1])
    return over, pre, tr * f3


def biquad(Q, w=1.0):
    s = 1j * f / w
    return 1.0 / (s * s + s / Q + 1)


def real_pole(w):
    return 1.0 / (1 + 1j * f / w)


def skin(a):
    """causal skin-effect loss: gamma ~ a*sqrt(f)*(1+j), so the phase comes too.
    Without the phase term this is non-causal and its constant comes out near
    0.49 instead of near 0.9 - an error worth not repeating."""
    r = np.sqrt(np.abs(f))
    return np.exp(-a * r) * np.exp(-1j * a * r * np.sign(f))


hits = []
for Q in np.arange(0.55, 1.60, 0.01):
    cands = [("2-pole Q=%.2f" % Q, biquad(Q))]
    for w in (0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0, 3.0, 5.0):
        cands.append(("2-pole Q=%.2f + pole@%.1f" % (Q, w), biquad(Q) * real_pole(w)))
        cands.append(("2-pole Q=%.2f + biquad@%.1f" % (Q, w), biquad(Q) * biquad(0.707, w)))
    for a in (0.1, 0.2, 0.3, 0.6, 1.0):
        cands.append(("2-pole Q=%.2f + skin a=%.1f" % (Q, a), biquad(Q) * skin(a)))
    for label, H in cands:
        over, pre, k = stats(H)
        if abs(over - OVERSHOOT) <= OVER_TOL and pre <= PRESHOOT_MAX:
            hits.append((k, label, over, pre))

hits.sort()
ks = np.array([h[0] for h in hits])
print("measured: rise %.4f ns, fall %.4f ns, overshoot %.1f %%, preshoot <= %.1f %%"
      % (RISE_NS, FALL_NS, OVERSHOOT, PRESHOOT_MAX))
print("minimum-phase shapes reproducing it: %d\n" % len(hits))
print("%-34s %8s %8s %8s" % ("shape", "over", "pre", "k"))
for k, label, over, pre in hits[:3] + hits[len(hits) // 2 - 1:len(hits) // 2 + 1] + hits[-3:]:
    print("%-34s %7.2f%% %7.2f%% %8.4f" % (label, over, pre, k))

print("\nconstant k (10-90)")
for name, v in (("min", ks.min()), ("25th pct", np.percentile(ks, 25)),
                ("median", np.median(ks)), ("75th pct", np.percentile(ks, 75)),
                ("max", ks.max())):
    print("  %-10s %.4f" % (name, v))

print("\nimplied -3 dB bandwidth")
print("%-12s %14s %14s" % ("", "from the rise", "from the fall"))
for name, v in (("min", ks.min()), ("25th pct", np.percentile(ks, 25)),
                ("median", np.median(ks)), ("75th pct", np.percentile(ks, 75)),
                ("max", ks.max())):
    print("  %-10s %11.0f MHz %11.0f MHz"
          % (name, v / (RISE_NS * 1e-9) / 1e6, v / (FALL_NS * 1e-9) / 1e6))
print("\n  full span across both edges: %.0f to %.0f MHz"
      % (ks.min() / (RISE_NS * 1e-9) / 1e6, ks.max() / (FALL_NS * 1e-9) / 1e6))
print("  middle half across both edges: %.0f to %.0f MHz"
      % (np.percentile(ks, 25) / (RISE_NS * 1e-9) / 1e6,
         np.percentile(ks, 75) / (FALL_NS * 1e-9) / 1e6))
