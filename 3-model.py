"""inertia-floor: the same single-bus frequency model as model.js, in Python.

Per-unit on the demand base, state x = df/f0:

    2H dx/dt = pm + pffr - D*x - dp
    dpm/dt   = (clamp(-x(t-delay)/R, 0, reserve) - pm) / govLag
    dpffr/dt = (ffr(t) - pffr) / ffrLag

Run it directly for the default scenario:

    python3 model.py
    python3 model.py --demand 25000 --H 5 --loss 1500 --reserve 1500
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace, asdict

F0 = 50.0


@dataclass
class Scenario:
    demandMW: float = 30000.0
    H: float = 8.0
    lossMW: float = 1500.0
    droop: float = 0.05
    govLag: float = 4.0
    delay: float = 1.5
    damping: float = 0.015
    reserveMW: float = 1500.0
    ffrMW: float = 0.0
    ffrDelay: float = 0.5
    ffrLag: float = 0.3
    duration: float = 40.0
    dt: float = 0.005
    sample: float = 0.02


def simulate(sc: Scenario) -> dict:
    S = sc.demandMW
    dp = sc.lossMW / S
    D = sc.damping
    invR = 1.0 / sc.droop
    res = max(0.0, sc.reserveMW) / S
    ffr_pu = max(0.0, sc.ffrMW) / S
    H = max(sc.H, 1e-4)
    dt = sc.dt
    n_delay = max(0, round(sc.delay / dt))

    ring = [0.0] * max(n_delay, 1)
    head = 0

    x = pm = pffr = 0.0
    series = []
    nadir = float('inf')
    t_nadir = 0.0
    next_sample = 0.0

    def clamp(v, lo, hi):
        return lo if v < lo else (hi if v > hi else v)

    def deriv(xx, pmm, pff, delayed, tt):
        dx = (pmm + pff - D * xx - dp) / (2.0 * H)
        dpm = (clamp(delayed, 0.0, res) - pmm) / max(sc.govLag, 1e-3)
        dpf = ((ffr_pu if tt >= sc.ffrDelay else 0.0) - pff) / max(sc.ffrLag, 1e-3)
        return dx, dpm, dpf

    steps = int(round(sc.duration / dt))
    for i in range(steps + 1):
        t = i * dt
        if t + 1e-9 >= next_sample:
            f = F0 * (1.0 + x)
            series.append((round(t, 4), round(f, 6)))
            if f < nadir:
                nadir, t_nadir = f, t
            next_sample += sc.sample

        tgt = clamp(-x * invR, 0.0, res)
        if n_delay == 0:
            delayed = tgt
        else:
            delayed = ring[head]
            ring[head] = tgt
            head = (head + 1) % n_delay

        k1 = deriv(x, pm, pffr, delayed, t)
        k2 = deriv(x + dt / 2 * k1[0], pm + dt / 2 * k1[1], pffr + dt / 2 * k1[2], delayed, t + dt / 2)
        k3 = deriv(x + dt / 2 * k2[0], pm + dt / 2 * k2[1], pffr + dt / 2 * k2[2], delayed, t + dt / 2)
        k4 = deriv(x + dt * k3[0], pm + dt * k3[1], pffr + dt * k3[2], delayed, t + dt)
        x += dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        pm += dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        pffr += dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])

    x_ss = -dp / (D + invR)
    return {
        "series": series,
        "nadir": nadir,
        "tNadir": t_nadir,
        "rocof0": F0 * (-dp / (2.0 * H)),
        "fSteady": F0 * (1.0 + x_ss),
        "reserveCapped": (-x_ss * invR) > res,
        "reserveNeededMW": max(0.0, -x_ss * invR) * S,
        "finalF": F0 * (1.0 + x),
    }


def required_for(kind: str, floor_hz: float, sc: Scenario):
    """Smallest value of one parameter that keeps the nadir at or above floor_hz."""
    lo, hi = (0.3, 40.0) if kind == "H" else (0.0, sc.lossMW)

    def ok(v):
        return simulate(replace(sc, **{kind: v}))["nadir"] >= floor_hz

    if not ok(hi):
        return None
    if ok(lo):
        return lo
    for _ in range(40):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return hi


def inertia_for_rocof(limit_hz_per_s: float, demand_mw: float, loss_mw: float) -> float:
    dp = loss_mw / demand_mw
    return dp * F0 / (2.0 * abs(limit_hz_per_s))


def main() -> None:
    ap = argparse.ArgumentParser(description="Single-bus frequency nadir after a generation loss.")
    ap.add_argument("--demand", type=float, help="system demand, MW")
    ap.add_argument("--H", type=float, help="system inertia constant, s")
    ap.add_argument("--loss", type=float, help="largest infeed loss, MW")
    ap.add_argument("--reserve", type=float, help="primary reserve available, MW")
    ap.add_argument("--droop", type=float, help="governor droop, pu (0.05 = 5%%)")
    ap.add_argument("--delay", type=float, help="response delay, s")
    ap.add_argument("--govlag", type=float, help="governor lag, s")
    ap.add_argument("--damping", type=float, help="load damping, pu/pu")
    ap.add_argument("--ffr", type=float, help="fast frequency response, MW")
    ap.add_argument("--floor", type=float, default=49.5, help="frequency floor to solve for, Hz")
    args = ap.parse_args()

    sc = Scenario()
    for name, attr in [("demand", "demandMW"), ("H", "H"), ("loss", "lossMW"),
                       ("reserve", "reserveMW"), ("droop", "droop"), ("delay", "delay"),
                       ("govlag", "govLag"), ("damping", "damping"), ("ffr", "ffrMW")]:
        v = getattr(args, name)
        if v is not None:
            sc = replace(sc, **{attr: v})

    r = simulate(sc)
    print("scenario:", {k: v for k, v in asdict(sc).items() if k not in ("duration", "dt", "sample")})
    print(f"initial RoCoF        {r['rocof0']:+.3f} Hz/s")
    print(f"nadir                {r['nadir']:.3f} Hz at {r['tNadir']:.2f} s")
    print(f"steady state (no cap) {r['fSteady']:.3f} Hz")
    print(f"reserve that would be needed {r['reserveNeededMW']:.0f} MW "
          f"({'capped by what is available' if r['reserveCapped'] else 'within available reserve'})")
    print(f"final frequency      {r['finalF']:.3f} Hz")
    print()
    print(f"to hold {args.floor:.2f} Hz you would need:")
    for kind, unit in (("H", "s"), ("reserveMW", "MW"), ("ffrMW", "MW")):
        v = required_for(kind, args.floor, sc)
        print(f"  {kind:<10} " + ("no value works" if v is None else f"{v:.3g} {unit}"))
    h_rocof = inertia_for_rocof(0.125, sc.demandMW, sc.lossMW)
    print(f"  H for RoCoF <= 0.125 Hz/s: {h_rocof:.2f} s")


if __name__ == "__main__":
    main()
