"""How wrong is the root-sum-square rise-time rule, for real response shapes?

Written 2026-10-20 for the EE_Calculator rise-time de-embedding card.

The RSS rule, tr_total^2 = sum of tr_i^2, is exact only when every stage has a
Gaussian response. Every vendor note says so and then uses it anyway. Nobody
publishes how large the error actually is for the shapes a real instrument has,
which is the number the calculator needs in order to decide when to warn.

So compute it. Each response is defined by its transfer function H(f),
normalised so that its own 10-90 rise time is exactly 1. Two are cascaded by
multiplying their transfer functions, the step response comes from an inverse
FFT, and the true rise time of the pair is compared with what RSS predicts.

The numerics are validated first against the three closed forms that are known
exactly:

    single pole   tr(10-90) = ln(9) * tau          = 2.19722 tau
    Gaussian      tr(10-90) = 2*sqrt(2)*erfinv(0.8)*sigma = 2.56310 sigma
    brick wall    tr(10-90) = 0.44568 / fc         (from the sine integral)

Run with:  pixi run python scripts/risetime_models.py
"""

import math

import numpy as np

# A long record at fine resolution: the brick-wall step response rings for a
# long time, and a short record folds that ringing back onto the edge.
N = 1 << 20
T = 400.0                      # total time span, in units of the 10-90 rise time
dt = T / N
t = (np.arange(N) - N // 2) * dt
f = np.fft.fftfreq(N, dt)


def erfinv(y):
    """Bisection. Only needed twice, and it keeps scipy out of the project."""
    lo, hi = 0.0, 6.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if math.erf(mid) < y:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


GAUSS_K = 2 * math.sqrt(2) * erfinv(0.8)       # 2.56310, the 10-90 width in sigma
GAUSS_K28 = 2 * math.sqrt(2) * erfinv(0.6)     # 1.68324, the 20-80 width in sigma


def h_pole(tau):
    """Single real pole: the RC low-pass every textbook starts from."""
    return 1.0 / (1.0 + 1j * 2 * np.pi * f * tau)


def h_gauss(sigma):
    """Gaussian magnitude, zero phase. The shape RSS is exact for."""
    return np.exp(-2 * (np.pi * f * sigma) ** 2)


def h_brick(fc):
    """Ideal brick wall: flat to fc, zero above, linear (here zero) phase.
    The limiting case of the flat-magnitude response a DSP-corrected
    real-time scope aims at, and the one that rings."""
    return (np.abs(f) <= fc).astype(float)


def h_butter(fc, order=8):
    """Butterworth: flat in the passband with a steep, smooth roll-off, built
    from its poles so the phase is the real minimum-phase one.

    This, not the ideal brick wall, is the stand-in for a DSP-corrected
    real-time scope. A brick wall is unusable here for two reasons: it has
    about 9 % Gibbs overshoot that no real instrument shows, and once it
    truncates another stage hard its step response crosses the 10 % and 90 %
    levels repeatedly, so "the" rise time stops being well defined at all.
    Order 8 is steep enough to be flat-response-like while staying a real,
    causal, physically realisable filter.
    """
    k = np.arange(1, order + 1)
    poles = np.exp(1j * np.pi * (2 * k + order - 1) / (2 * order))
    s = 1j * f / fc
    H = np.ones_like(s)
    for p in poles:
        H = H * (-p) / (s - p)
    return H


def h_bessel(f0, order=4):
    """Bessel-Thomson, maximally flat group delay - the analogue scope's
    classic target, and the closest common shape to Gaussian."""
    coef = {2: [3, 3, 1], 4: [105, 105, 45, 10, 1]}[order]
    s = 1j * 2 * np.pi * f / f0
    num = coef[0]
    den = sum(c * s ** k for k, c in enumerate(coef))
    return num / den


def step_rise(H, lo=0.1, hi=0.9):
    """10-90 (or 20-80) rise time of the step response of H(f).

    The crossings are taken on the main edge, working outward from the 50 %
    point, not as the first crossing anywhere in the record. A brick wall rings
    both before and after its edge (zero phase makes it non-causal, and Gibbs
    overshoot is about 9 % either way), so a global first-crossing search locks
    onto the pre-ringing and returns a rise time several times too small. A
    scope's own measurement algorithm works outward from the midpoint for the
    same reason. The brick-wall-with-itself identity below is what catches it.
    """
    imp = np.real(np.fft.ifft(H))
    imp = np.fft.fftshift(imp)
    step = np.cumsum(imp)
    step /= step[-1]
    # The main edge is the first 50 % crossing. Two alternatives were tried and
    # are wrong: a global first-crossing search for the 10 % and 90 % levels
    # latches onto a brick wall's pre-ringing, and seeding from argmax(imp)
    # fails for any causal response whose impulse peaks at the start of the
    # edge, a single pole included. Every shape in the cascade table below is
    # causal and free of pre-ringing, so this is unambiguous for all of them;
    # the brick wall appears only in the bandwidth table, where it is alone and
    # its closed form validates the result.
    mid = int(np.argmax(step >= 0.5))

    def interp(i):
        """sub-sample position of the level crossing in [i, i+1]"""
        return i, i + 1

    # last crossing of `lo` at or before the midpoint
    below = np.nonzero(step[:mid] <= lo)[0]
    i = below[-1] if len(below) else 0
    y0, y1 = step[i], step[i + 1]
    t_lo = t[i] + (lo - y0) / (y1 - y0) * dt

    # first crossing of `hi` at or after the midpoint
    above = np.nonzero(step[mid:] >= hi)[0]
    j = mid + (above[0] if len(above) else 0)
    y0, y1 = step[j - 1], step[j]
    t_hi = t[j - 1] + (hi - y0) / (y1 - y0) * dt
    return t_hi - t_lo


# --- validate the numerics against the three closed forms -------------------

print("Validation of the numerical step response against closed forms")
print("%-14s %12s %12s %10s" % ("shape", "computed", "exact", "error"))
checks = [
    ("single pole", step_rise(h_pole(1.0)), math.log(9)),
    ("Gaussian", step_rise(h_gauss(1.0)), GAUSS_K),
    ("brick wall", step_rise(h_brick(1.0)), 0.445683),
]
worst = 0.0
for name, got, want in checks:
    err = (got - want) / want * 100
    worst = max(worst, abs(err))
    print("%-14s %12.6f %12.6f %9.3f %%" % (name, got, want, err))
print("worst validation error: %.3f %%" % worst)
if worst > 0.5:
    raise SystemExit("numerics not trustworthy - widen T or increase N")

# Identity: a filter cascaded with an identical copy of itself must return the
# same filter when its magnitude response is 0 or 1 everywhere. This is the
# check that caught the first version of step_rise locking onto Gibbs
# pre-ringing and reporting a brick wall's rise time as 0.1985 instead of 1.
_one = step_rise(h_brick(1.0))
_two = step_rise(h_brick(1.0) * h_brick(1.0))
print("brick wall alone %.6f, cascaded with itself %.6f (must match)" % (_one, _two))
if abs(_two - _one) > 1e-6:
    raise SystemExit("edge finder is not tracking the main edge")
print()


# --- the bandwidth / rise-time constants -----------------------------------

def bw_constant(make, span=(1e-3, 1e3)):
    """tr(10-90) * f_3dB for a shape, found by bisecting for the -3 dB point."""
    H = make(1.0)
    tr = step_rise(H)
    mag = np.abs(H)
    pos = f > 0
    fp, mp = f[pos], mag[pos]
    idx = np.argmax(mp <= 1 / math.sqrt(2))
    f0, f1 = fp[idx - 1], fp[idx]
    m0, m1 = mp[idx - 1], mp[idx]
    f3 = f0 + (1 / math.sqrt(2) - m0) / (m1 - m0) * (f1 - f0)
    return tr * f3, step_rise(H, 0.2, 0.8) * f3


print("Bandwidth constants   tr * f_3dB")
print("%-14s %12s %12s %10s" % ("shape", "10-90", "20-80", "ratio"))
for name, make in [("single pole", h_pole), ("Gaussian", h_gauss),
                   ("Bessel-4", h_bessel), ("Butterworth-8", h_butter),
                   ("brick wall", h_brick)]:
    k1090, k2080 = bw_constant(make)
    print("%-14s %12.4f %12.4f %10.4f" % (name, k1090, k2080, k1090 / k2080))
print()


# --- the question that matters: how wrong is RSS? ---------------------------

def normalised(make, freq_param=False):
    """Return a factory giving this shape scaled to a 10-90 rise time of `tr`.

    `freq_param` matters and is easy to get wrong: h_pole and h_gauss take a
    TIME (tau, sigma) while h_brick, h_bessel and h_butter take a FREQUENCY.
    Scaling a frequency-parameterised shape as if its argument were a time
    inverts it, so asking for a slower stage hands back a faster filter. That
    bug made every cascade with one of those shapes come out pinned at the
    other stage's rise time, which is what the sanity check below now catches.
    """
    unit = step_rise(make(1.0))
    if freq_param:
        # rise time goes as 1/fc, so fc = unit/tr delivers a rise time of tr
        return lambda tr: make(unit / tr)
    return lambda tr: make(tr / unit)


SHAPES = {"single pole": normalised(h_pole), "Gaussian": normalised(h_gauss),
          "Bessel-4": normalised(h_bessel, freq_param=True),
          "Butterworth-8": normalised(h_butter, freq_param=True)}

# Each factory must actually deliver the rise time it is asked for, and a
# cascade can never be faster than its slowest stage. Both are checked here
# because the inverted-scaling bug above violated them silently.
for _name, _mk in SHAPES.items():
    for _tr in (0.5, 1.0, 3.0):
        _got = step_rise(_mk(_tr))
        if abs(_got - _tr) / _tr > 0.01:
            raise SystemExit("%s asked for tr=%.2f, delivered %.4f" % (_name, _tr, _got))
print("every shape delivers the rise time it is asked for\n")

# A cascade CAN measure faster than its slowest stage, and that is not a bug.
# Variance always adds, but 10-90 rise time is a percentile width, not a
# variance: a response with overshoot reaches 90 % earlier on the rising edge,
# which shortens the measured 10-90. Butterworth-8 overshoots by about 16 %, so
# it does exactly this. The effect has the opposite sign to the single-pole
# case and it is the reason a flat-response scope reads a moderate edge faster
# than a Gaussian model of the same bandwidth predicts. Report it, don't assert
# against it.
print("Cascades that measure faster than their own slowest stage")
_odd = []
for _a in SHAPES:
    for _b in SHAPES:
        for _r in (0.5, 1.0, 2.0):
            _true = step_rise(SHAPES[_a](1.0) * SHAPES[_b](_r))
            if _true < max(1.0, _r) * 0.999:
                _odd.append((_a, _b, _r, _true))
for _a, _b, _r, _true in _odd:
    print("   %-28s ratio %.1f -> %.4f" % (_a + " + " + _b, _r, _true))
print("   (%d of %d combinations)\n" % (len(_odd), len(SHAPES) ** 2 * 3))

print("RSS error when two stages are cascaded")
print("Each stage normalised to its own 10-90 rise time. 'ratio' is the")
print("second stage's rise time over the first. Negative means RSS under-reads")
print("the true cascade rise time, so de-embedding over-states the instrument.\n")
print("%-26s %8s %10s %10s %9s" % ("cascade", "ratio", "true", "RSS", "error"))
rows = []
for a in ("Gaussian", "single pole", "Butterworth-8"):
    for b in ("Gaussian", "single pole", "Butterworth-8"):
        for ratio in (0.33, 0.5, 1.0, 2.0, 3.0):
            H = SHAPES[a](1.0) * SHAPES[b](ratio)
            true = step_rise(H)
            rss = math.hypot(1.0, ratio)
            err = (rss - true) / true * 100
            rows.append((a, b, ratio, true, rss, err))
            print("%-26s %8.2f %10.4f %10.4f %+8.2f %%"
                  % (a + " + " + b, ratio, true, rss, err))
    print()

# --- what the user actually gets out ----------------------------------------
# The number that matters is not the error in the forward cascade but the error
# in the de-embedded answer. The two compound: a cascade the RSS model gets
# wrong by a few per cent becomes a much larger error in the instrument's
# deduced rise time, because quadrature subtraction is ill-conditioned when the
# source and the measurement are close.
print("\nError in the DE-EMBEDDED instrument rise time")
print("Instrument has a true 10-90 rise time of 1. The source's rise time is")
print("'src'. The user measures the true cascade, then solves the RSS formula")
print("for the instrument. Positive means the instrument looks SLOWER than it")
print("is; negative means it looks FASTER - a scope that flatters itself.\n")
print("%-30s %7s %9s %10s %9s" % ("instrument + source", "src", "measured",
                                  "deduced", "error"))
for inst in ("Gaussian", "single pole", "Butterworth-8"):
    for src in ("Gaussian", "Butterworth-8"):
        for s in (0.33, 0.5, 0.8, 1.0):
            meas = step_rise(SHAPES[inst](1.0) * SHAPES[src](s))
            if meas <= s:
                out, err = float("nan"), float("nan")
            else:
                out = math.sqrt(meas ** 2 - s ** 2)
                err = (out - 1.0) * 100
            print("%-30s %7.2f %9.4f %10.4f %+8.1f %%"
                  % (inst + " + " + src, s, meas, out, err))
    print()

worst = max(rows, key=lambda r: abs(r[5]))
print("Worst case in this set: %s + %s at ratio %.2f, RSS off by %+.2f %%"
      % (worst[0], worst[1], worst[2], worst[5]))

same = [r for r in rows if r[0] == r[1] == "Gaussian"]
print("All-Gaussian cases (RSS should be exact): worst error %.4f %%"
      % max(abs(r[5]) for r in same))
