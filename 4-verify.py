"""Checks the integrator against closed-form solutions, then checks that the
required-value solver actually moves the nadir to the floor.

    python3 verify.py

Every check prints PASS/FAIL and the check exits non-zero on any failure.
"""
from __future__ import annotations

import math
import sys
from dataclasses import replace

from model import F0, Scenario, inertia_for_rocof, required_for, simulate

failures = []


def check(name: str, got: float, want: float, tol: float) -> None:
    ok = abs(got - want) <= tol
    print(f"{'PASS' if ok else 'FAIL'}  {name}: got {got:.6f}, expected {want:.6f} (+/-{tol:g})")
    if not ok:
        failures.append(name)


def freq_at(series, t_target):
    """Linear interpolation of the recorded frequency trace."""
    for i in range(1, len(series)):
        t0, f0 = series[i - 1]
        t1, f1 = series[i]
        if t0 <= t_target <= t1:
            w = (t_target - t0) / (t1 - t0) if t1 > t0 else 0.0
            return f0 + w * (f1 - f0)
    raise ValueError(f"{t_target}s outside the recorded window")


# 1. No response, no damping: the frequency falls on a straight line at the initial RoCoF.
sc = Scenario(H=4.0, damping=0.0, reserveMW=0.0, ffrMW=0.0, delay=0.0, duration=20.0)
r = simulate(sc)
dp = sc.lossMW / sc.demandMW
want = F0 - F0 * dp * 10.0 / (2 * sc.H)
check("no response, no damping: f(10s) is linear", freq_at(r["series"], 10.0), want, 1e-4)
check("no response, no damping: RoCoF(0)", r["rocof0"], -F0 * dp / (2 * sc.H), 1e-9)

# 2. No response, with load damping: exponential approach to the damping-only floor.
sc = Scenario(H=6.0, damping=0.02, reserveMW=0.0, ffrMW=0.0, delay=0.0, duration=120.0)
r = simulate(sc)
dp = sc.lossMW / sc.demandMW
for t in (5.0, 20.0, 60.0):
    want = F0 * (1 - dp / sc.damping * (1 - math.exp(-sc.damping * t / (2 * sc.H))))
    check(f"no response, damping 2%: f({t:g}s)", freq_at(r["series"], t), want, 2e-4)

# 3. Instant governor, no lag, unlimited reserve: settles at the droop steady state.
sc = Scenario(H=5.0, damping=0.015, reserveMW=5000.0, delay=0.0, govLag=0.02, duration=200.0)
r = simulate(sc)
dp = sc.lossMW / sc.demandMW
want = F0 * (1 - dp / (sc.damping + 1 / sc.droop))
check("instant droop: steady state", r["finalF"], want, 2e-3)
check("instant droop: nadir equals steady state (no overshoot)", r["nadir"], want, 5e-3)

# 4. Reserve cap binds: with reserve below what droop asks for, the floor is reserve-limited.
sc = Scenario(H=5.0, damping=0.5, reserveMW=500.0, delay=0.0, govLag=0.5, duration=200.0)
r = simulate(sc)
dp = sc.lossMW / sc.demandMW
want = F0 * (1 + (sc.reserveMW / sc.demandMW - dp) / sc.damping)
check("reserve cap: floor set by available reserve", r["finalF"], want, 1e-3)
assert r["reserveCapped"] is True, "reserve should be flagged as capped"

# 5. Step size: halving dt moves the nadir by less than 1 mHz.
base = Scenario()
a = simulate(base)
b = simulate(replace(base, dt=base.dt / 2))
check("dt 5ms vs 2.5ms: nadir difference", b["nadir"] - a["nadir"], 0.0, 1e-3)

# 6. More reserve never deepens the nadir.
prev = -1e9
for mw in (0, 250, 500, 1000, 1500, 3000):
    n = simulate(replace(base, reserveMW=mw))["nadir"]
    if n < prev - 1e-6:
        failures.append(f"nadir not monotonic in reserve at {mw} MW")
    prev = n
print("PASS  nadir is monotonic in available reserve" if not failures else "FAIL  nadir monotonicity")

# 7. The solver's answer lands on the floor: at the returned value the nadir is at or above
#    the floor, and 5% less of it is below.
easy = Scenario(delay=0.2, govLag=1.0)
for kind in ("H", "reserveMW", "ffrMW"):
    v = required_for(kind, 49.5, easy)
    assert v is not None, f"no value of {kind} reaches the floor"
    at = simulate(replace(easy, **{kind: v}))["nadir"]
    below = simulate(replace(easy, **{kind: v * 0.95}))["nadir"]
    if v <= 1e-9:
        print(f"PASS  solver for {kind}: 0 (the floor is already met without it)")
        continue
    ok = at >= 49.5 - 1e-6 and below < 49.5
    print(f"{'PASS' if ok else 'FAIL'}  solver for {kind}: {v:.4g} -> nadir {at:.4f} Hz, "
          f"5% less -> {below:.4f} Hz")
    if not ok:
        failures.append(f"solver {kind}")

# 8. RoCoF/inertia relation.
h = inertia_for_rocof(0.125, 25000, 1500)
check("inertia for 0.125 Hz/s", F0 * (1500 / 25000) / (2 * h), 0.125, 1e-9)

print()
if failures:
    print(f"{len(failures)} FAILED: {failures}")
    sys.exit(1)
print("all checks passed")
