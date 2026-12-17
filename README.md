# mariphony-physics

<p>
  <img src="https://img.shields.io/badge/release-v0.2.0--dev-0F0F12?style=flat-square&labelColor=09090B&color=38BDF8" alt="v0.2.0-dev" /> [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25317145.svg)](https://doi.org/10.5281/zenodo.25317145)
  <img src="https://img.shields.io/badge/service-FastAPI%20%3A8000-0F0F12?style=flat-square&labelColor=09090B&color=38BDF8" alt="FastAPI :8000" />
  <img src="https://img.shields.io/badge/solvers-Gaussian%20Beam%20%C2%B7%20Pekeris%20%C2%B7%20Tank-0F0F12?style=flat-square&labelColor=09090B&color=F59E0B" alt="Solvers" />
  <img src="https://img.shields.io/badge/license-Apache--2.0-0F0F12?style=flat-square&labelColor=09090B&color=A1A1AA" alt="Apache-2.0" />
</p>

**SI-unit underwater acoustics physics engine for pH-aware seawater absorption, `kr < 1` particle motion, 2D Gaussian beam ray tracing, Pekeris waveguide normal modes, and 3D lab tank calibration.**

![Live 3D Tank Calibrator, Particle Motion & Acidification Demo](docs/assets/demo-tank-3d.gif)

Standard bioacoustic toolkits frequently assume uniform spreading and constant ocean chemistry—ignoring 2D refractive sound channels, shallow-water modal dispersion, near-field particle-velocity amplification (`kr < 1`), small-tank standing-wave artifacts, and the acoustic transparency shift caused by ocean acidification.

---

## 2D Acoustic Propagation Benchmarks (Jensen et al., 2011)

### Munk Deep-Water Channel — 2D Gaussian Beam Ray Tracing (`ray_tracer.py`)
![2D Gaussian beam ray trace and incoherent transmission loss in the canonical Munk deep-water channel](docs/assets/munk_ray_trace_tl.png)
*RK4 coupled kinematic + dynamic Gaussian beam ray tracing through the canonical Munk sound-speed profile ($z_1 = 1300\text{ m}$, $B = 1300\text{ m}$, $\varepsilon = 0.00737$), showing caustic-safe incoherent Transmission Loss `TL(r, z)` and SOFAR convergence-zone focusing (~50–65 km).*

### Pekeris Shallow-Water Waveguide — Analytical Normal Modes (`pekeris.py`)
![Pekeris waveguide modal dispersion curves, depth mode shapes, and coherent transmission loss](docs/assets/pekeris_modal_dispersion.png)
*Exact Brent root-finding on the Pekeris characteristic dispersion equation ($H = 100\text{ m}$, $c_1 = 1500\text{ m/s}$, $c_2 = 1800\text{ m/s}$), producing orthonormal mode shapes $\psi_m(z)$, exact cutoff frequencies, and reciprocal coherent `TL(r, z)`.*

---

## Ocean Acidification, Particle Motion & 3D Tank Calibrator

![Francois-Garrison seawater absorption at pH 8.1 vs pH 7.7](docs/assets/acidification_absorption_curve.png)

![Spherical-wave vs plane-wave particle velocity ratio across kr](docs/assets/nearfield_particle_motion.png)

| 3D Tank Calibrator | Particle Motion | Acidification |
| :---: | :---: | :---: |
| ![3D Tank](docs/assets/physics-tank-3d.png) | ![Particle Motion](docs/assets/physics-particle-motion.png) | ![Acidification](docs/assets/physics-acidification.png) |

---

## Quickstart & API

```bash
uv sync --extra api --extra dev
uv run pytest -q
uv run --extra api uvicorn api.main:app --host 127.0.0.1 --port 8000
```

<details>
<summary><strong>REST API Endpoints (<code>:8000</code>)</strong></summary>

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/health` | `GET` | Service readiness probe |
| `/v1/seawater/absorption` | `POST` | Sound speed (Mackenzie) & pH-aware Francois–Garrison absorption curve |
| `/v1/particle-motion/field` | `POST` | Spherical vs. plane-wave particle velocity, acceleration, and impedance across range |
| `/v1/tank/calibrate` | `POST` | Rectangular cavity eigenfrequencies, Schroeder cutoff, standing-wave slice, and detuning risk |
| `/v1/propagation/ray-trace` | `POST` | 2D Gaussian beam ray paths + coherent/incoherent `TL(r, z)` grid (Munk / thermocline / isovelocity, sea-ice & bathymetry) |
| `/v1/localization/vector-doa` | `POST` | 4-channel `(P, Vx, Vy, Vz)` cross-spectral active-intensity 3D DOA (Nehorai & Paldi 1994) |
| `/v1/localization/tdoa-3d` | `POST` | 3D hyperbolic TDOA source localization with analytical Jacobian GDOP & error bars (Spiesberger & Fristrup 1990) |

</details>

![Vector-sensor DOA and 3D TDOA localization benchmark](docs/assets/localization_doa_tdoa.png)

---

## Citation & Scientific References

Machine-readable citation metadata is provided in [`CITATION.cff`](CITATION.cff).

| Implemented Module / Equation | Reference |
| :--- | :--- |
| 2D Gaussian beam ray tracing, Munk profile, Rayleigh reflection & Pekeris normal modes (`profiles.py`, `ray_tracer.py`, `pekeris.py`) | Jensen, F. B., Kuperman, W. A., Porter, M. B., & Schmidt, H. (2011). *Computational Ocean Acoustics* (2nd ed.). Springer. https://doi.org/10.1007/978-1-4419-8678-8 |
| Sound speed in seawater (`sound_speed_m_s`) | Mackenzie, K. V. (1981). Nine-term equation for sound speed in the oceans. *The Journal of the Acoustical Society of America*, 70(3), 807–812. https://doi.org/10.1121/1.386920 |
| Pure water, $\text{MgSO}_4$ & boric acid seawater absorption (`francois_garrison_components`, `sound_absorption_db_per_km`) | Francois, R. E., & Garrison, G. R. (1982). Sound absorption based on ocean measurements: Part I (*JASA*, 72(3), 896–907, https://doi.org/10.1121/1.388170) & Part II (*JASA*, 72(6), 1879–1890, https://doi.org/10.1121/1.388673). |
| Ocean acidification low-frequency noise amplification | Hester, K. C., Peltzer, E. T., Kirkwood, W. J., & Brewer, P. G. (2008). Unanticipated consequences of ocean acidification: A noisier ocean at lower pH. *Geophysical Research Letters*, 35(19), L19601. https://doi.org/10.1029/2008GL034913 |
| Ecological relevance of particle velocity & acceleration | Nedelec, S. L., et al. (2016). *Methods in Ecology and Evolution*, 7(7), 836–842 (https://doi.org/10.1111/2041-210X.12544); Popper, A. N., & Hawkins, A. D. (2018). *JASA*, 143(1), 470–488 (https://doi.org/10.1121/1.5021594). |
| Small-tank standing-wave artifacts & modal calibration | Rogers, P. H., et al. (2016). Parvulescu Revisited: Small Tank Acoustics for Bioacousticians. In *The Effects of Noise on Aquatic Life II* (Vol. 875, pp. 933–941). Springer. https://doi.org/10.1007/978-1-4939-2981-8_115 |
| Collocated 4-channel vector-sensor 3D DOA (`estimate_vector_doa`) | Nehorai, A., & Paldi, E. (1994). Acoustic vector-sensor array processing. *IEEE Transactions on Signal Processing*, 42(9), 2481–2491. https://doi.org/10.1109/78.317869 |
| Generalized Cross-Correlation with Phase Transform (`gcc_phat_delay`) | Knapp, C. H., & Carter, G. C. (1976). The generalized correlation method for estimation of time delay. *IEEE Transactions on Acoustics, Speech, and Signal Processing*, 24(4), 320–327. https://doi.org/10.1109/TASSP.1976.1162830 |
| 3D hyperbolic TDOA passive whale localization & GDOP (`localize_tdoa_3d`) | Spiesberger, J. L., & Fristrup, K. M. (1990). Passive localization of calling animals and sensing of their acoustic environment using acoustic tomography. *The American Naturalist*, 135(1), 107–153. https://doi.org/10.1086/285035 |

---

**Mariphony Ecosystem:** [`mariphony-spec`](https://github.com/Mariphony/mariphony-spec) · [**`mariphony-physics`**](https://github.com/Mariphony/mariphony-physics) · [`mariphony-vault`](https://github.com/Mariphony/mariphony-vault) · [`mariphony-ai`](https://github.com/Mariphony/mariphony-ai) · [`mariphony-twin`](https://github.com/Mariphony/mariphony-twin) · [`mariphony-policy`](https://github.com/Mariphony/mariphony-policy) · [`mariphony-hw`](https://github.com/Mariphony/mariphony-hw) · [`mariphony-studio`](https://github.com/Mariphony/mariphony-studio) · [Apache-2.0](LICENSE)
