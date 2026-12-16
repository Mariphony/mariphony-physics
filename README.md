# mariphony-physics

SI-unit underwater acoustics equations and laboratory calibration utilities
for the Mariphony ecosystem. The package depends on the sibling
[`mariphony-spec`](../mariphony-spec) project and targets Python 3.11+.

## Development setup

From this repository, synchronize the project and its local specification
dependency with `uv`:

```powershell
uv sync --extra dev --extra api
npm --prefix web install
```

Run the numerical tests and static checks:

```powershell
uv run pytest
uv run mypy
uv run ruff check .
```

## Scientific web workbench

Start the FastAPI service and Vite frontend together from the repository root:

```powershell
npm --prefix web run dev:stack
```

The UI is served at `http://localhost:5173`, the API at
`http://127.0.0.1:8000`, and the OpenAPI reference at
`http://127.0.0.1:8000/docs`. The API calculations use the package's seawater,
particle-motion, and rectangular-tank models; inputs are debounced and
cancelled when a slider changes.

Build the frontend and run the API endpoint tests with:

```powershell
npm --prefix web run build
uv run pytest
```

## MVP modules

- `mariphony_physics.seawater` implements the Mackenzie (1981) sound-speed
  polynomial and the pH-dependent Francois–Garrison (1982) absorption model.
- `mariphony_physics.particle_motion` converts pressure and particle motion
  for plane and outgoing spherical waves and estimates acceleration from
  hydrophone-array pressure gradients.
- `mariphony_physics.tank_calibrator` calculates rectangular-tank acoustic
  modes, a modal-overlap cutoff estimate, and experimental-frequency flags.

Equations, validity ranges, boundary assumptions, and limitations are stated
in the corresponding API docstrings.