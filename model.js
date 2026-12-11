/* inertia-floor: single-bus frequency model
 *
 * Per-unit on the demand base. State: x = df/f0, pm = governor response (pu),
 * pffr = fast frequency response (pu).
 *
 *   2H dx/dt = pm + pffr - D*x - dp
 *   dpm/dt  = (clamp(-x(t-delay)/R, 0, reserve) - pm) / govLag
 *   dpffr/dt = (ffrActive(t) - pffr) / ffrLag
 *
 * Works in the browser (window.InertiaFloor) and in node (module.exports).
 */
(function (root) {
  'use strict';

  var F0 = 50;

  var DEFAULTS = {
    demandMW: 30000,   // system demand at the instant of the loss
    H: 8.0,            // system inertia constant, seconds on the demand base
    lossMW: 1500,      // largest infeed loss
    droop: 0.05,       // governor droop, pu frequency per pu power (0.05 = 5%)
    govLag: 4.0,       // governor / response first-order lag, s
    delay: 1.5,        // delay before response starts, s
    damping: 0.015,    // load damping, pu load per pu frequency (0.015 = 1.5 %/%)
    reserveMW: 1500,   // primary reserve actually available, MW
    ffrMW: 0,          // fast frequency response (battery), MW
    ffrDelay: 0.5,     // FFR activation delay, s
    ffrLag: 0.3,       // FFR ramp lag, s
    duration: 40,      // s of simulation
    dt: 0.005,         // integration step, s
    sample: 0.02       // output sampling, s
  };

  function clamp(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }

  function simulate(options) {
    var p = {}, k;
    for (k in DEFAULTS) { if (DEFAULTS.hasOwnProperty(k)) p[k] = DEFAULTS[k]; }
    if (options) { for (k in options) { if (options.hasOwnProperty(k) && options[k] !== undefined) p[k] = options[k]; } }

    var S = p.demandMW;
    var dp = p.lossMW / S;               // loss, pu
    var D = p.damping;
    var invR = 1 / p.droop;
    var resPu = Math.max(0, p.reserveMW) / S;
    var ffrPu = Math.max(0, p.ffrMW) / S;
    var H = Math.max(p.H, 1e-4);
    var dt = p.dt;
    var nDelay = Math.max(0, Math.round(p.delay / dt));

    // delayed governor target: ring buffer of nDelay samples (0 = no delay)
    var ring = new Float64Array(Math.max(nDelay, 1));
    var head = 0;

    var x = 0, pm = 0, pffr = 0, t = 0;
    var series = [];
    var nextSample = 0;
    var nadir = Infinity, tNadir = 0;
    var steps = Math.round(p.duration / dt);

    function target() {
      // governor wants to push power up when frequency is below nominal
      return clamp(-x * invR, 0, resPu);
    }
    function ffrActive(tt) { return tt >= p.ffrDelay ? ffrPu : 0; }

    function deriv(xx, pmm, pff, delayedTarget, tt) {
      var dx = (pmm + pff - D * xx - dp) / (2 * H);
      var dpm = (clamp(delayedTarget, 0, resPu) - pmm) / Math.max(p.govLag, 1e-3);
      var dpf = (ffrActive(tt) - pff) / Math.max(p.ffrLag, 1e-3);
      return [dx, dpm, dpf];
    }

    for (var i = 0; i <= steps; i++) {
      t = i * dt;

      // record
      if (t + 1e-9 >= nextSample) {
        var f = F0 * (1 + x);
        series.push({ t: +t.toFixed(4), f: +f.toFixed(6) });
        if (f < nadir) { nadir = f; tNadir = t; }
        nextSample += p.sample;
      }

      // the governor sees the target it was given `delay` seconds ago
      var tgt = target();
      var delayed;
      if (nDelay === 0) {
        delayed = tgt;
      } else {
        delayed = ring[head];
        ring[head] = tgt;
        head = (head + 1) % nDelay;
      }

      // RK4
      var k1 = deriv(x, pm, pffr, delayed, t);
      var k2 = deriv(x + dt / 2 * k1[0], pm + dt / 2 * k1[1], pffr + dt / 2 * k1[2], delayed, t + dt / 2);
      var k3 = deriv(x + dt / 2 * k2[0], pm + dt / 2 * k2[1], pffr + dt / 2 * k2[2], delayed, t + dt / 2);
      var k4 = deriv(x + dt * k3[0], pm + dt * k3[1], pffr + dt * k3[2], delayed, t + dt);
      x += dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]);
      pm += dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]);
      pffr += dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]);
    }

    var rocof0 = F0 * (-dp / (2 * H));                 // Hz/s at t=0+
    var xSS = -dp / (D + invR);                        // steady state if reserve is enough
    var fSS = F0 * (1 + xSS);
    var reserveUsedPu = clamp(-xSS * invR, 0, resPu);
    var reserveCapped = (-xSS * invR) > resPu;

    return {
      params: p,
      series: series,
      nadir: nadir,
      tNadir: tNadir,
      rocof0: rocof0,
      fSteady: fSS,
      reserveCapped: reserveCapped,
      reserveNeededMW: Math.max(0, -xSS * invR) * S,
      reserveUsedMW: reserveUsedPu * S,
      finalF: F0 * (1 + x)
    };
  }

  // Smallest value of one parameter that keeps the nadir at or above floorHz.
  // kind: 'reserveMW' | 'H' | 'ffrMW'
  function requiredFor(kind, floorHz, options) {
    var p = {}, k;
    for (k in DEFAULTS) { if (DEFAULTS.hasOwnProperty(k)) p[k] = DEFAULTS[k]; }
    if (options) { for (k in options) { if (options.hasOwnProperty(k)) p[k] = options[k]; } }

    var lo, hi;
    if (kind === 'H') { lo = 0.3; hi = 40; }
    else { lo = 0; hi = p.lossMW; }

    function ok(v) {
      var q = {}; for (var kk in p) { if (p.hasOwnProperty(kk)) q[kk] = p[kk]; }
      q[kind] = v;
      return simulate(q).nadir >= floorHz;
    }
    if (!ok(hi)) { return null; }
    if (ok(lo)) { return lo; }
    for (var i = 0; i < 40; i++) {
      var mid = (lo + hi) / 2;
      if (ok(mid)) { hi = mid; } else { lo = mid; }
    }
    return hi;
  }

  // Inertia (seconds on this base) needed to hold the initial RoCoF at or under limit Hz/s.
  function inertiaForRocof(limitHzPerS, demandMW, lossMW) {
    var dp = lossMW / demandMW;
    return dp * F0 / (2 * Math.abs(limitHzPerS));
  }

  var api = {
    F0: F0,
    DEFAULTS: DEFAULTS,
    simulate: simulate,
    requiredFor: requiredFor,
    inertiaForRocof: inertiaForRocof
  };

  if (typeof module !== 'undefined' && module.exports) { module.exports = api; }
  root.InertiaFloor = api;
})(typeof window !== 'undefined' ? window : globalThis);
