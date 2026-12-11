# changelog

## v1.0.0 — 2026-12-11

First release.

- Single-bus frequency model: inertia, governor droop with delay and lag, capped
  primary reserve, optional fast frequency response, linear load damping.
- Browser UI in Arabic and English: nine inputs, floor/RoCoF/time results, a
  "what would have saved it" table, frequency trace and a floor-vs-inertia sweep.
- `model.py` runs the same model from the command line.
- `verify.py` checks the integrator against closed-form solutions (linear fall
  without response, exponential approach with damping, droop steady state,
  reserve cap), step-size convergence, monotonicity in reserve, and the solver.
