# mariphony-physics

<p>
  <img src="https://img.shields.io/badge/release-v0.1.1-0F0F12?style=flat-square&labelColor=09090B&color=38BDF8" alt="v0.1.1" />
  <img src="https://img.shields.io/badge/service-FastAPI%20%3A8000-0F0F12?style=flat-square&labelColor=09090B&color=38BDF8" alt="FastAPI :8000" />
  <img src="https://img.shields.io/badge/tests-41%20passing-0F0F12?style=flat-square&labelColor=09090B&color=10B981" alt="41 tests" />
  <img src="https://img.shields.io/badge/license-Apache--2.0-0F0F12?style=flat-square&labelColor=09090B&color=A1A1AA" alt="Apache-2.0" />
</p>

**SI-unit underwater acoustics physics engine for pH-aware seawater absorption, `kr < 1` particle motion, and 3D laboratory tank standing-wave calibration.**

![Live 3D Tank Calibrator, Particle Motion & Acidification Demo](docs/assets/demo-tank-3d.gif)

Standard bioacoustic toolkits frequently assume plane-wave propagation and constant ocean chemistry—ignoring near-field particle-velocity amplification (`kr < 1`) critical to fishes and invertebrates, small-tank standing-wave artifacts, and the acoustic transparency shift caused by ocean acidification.

---

## Scientific Figures & Live Workbench

![Francois-Garrison seawater absorption at pH 8.1 vs pH 7.7](docs/assets/acidification_absorption_curve.png)
*Lower ocean pH reduces boric-acid relaxation below ~3 kHz, decreasing seawater absorption by up to ~47% and expanding low-frequency acoustic propagation footprints.*

![Spherical-wave vs plane-wave particle velocity ratio across kr](docs/assets/nearfield_particle_motion.png)
*Inside the acoustic near field (`kr < 1`), spherical-wave particle velocity rises as $\sqrt{1 + (kr)^{-2}}$ relative to the plane-wave estimate.*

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

</details>

---

## Scientific References

| Implemented Module / Equation | Reference |
| :--- | :--- |
| Sound speed in seawater (`sound_speed_m_s`) | Mackenzie, K. V. (1981). Nine-term equation for sound speed in the oceans. *The Journal of the Acoustical Society of America*, 70(3), 807–812. https://doi.org/10.1121/1.386920 |
| Pure water & $\text{MgSO}_4$ sound absorption (`francois_garrison_components`) | Francois, R. E., & Garrison, G. R. (1982). Sound absorption based on ocean measurements: Part I: Pure water and magnesium sulfate contributions. *The Journal of the Acoustical Society of America*, 72(3), 896–907. https://doi.org/10.1121/1.388170 |
| Boric acid relaxation & total seawater absorption (`sound_absorption_db_per_km`) | Francois, R. E., & Garrison, G. R. (1982). Sound absorption based on ocean measurements: Part II: Boric acid contribution and equation for total absorption. *The Journal of the Acoustical Society of America*, 72(6), 1879–1890. https://doi.org/10.1121/1.388673 |
| Ocean acidification low-frequency noise amplification | Hester, K. C., Peltzer, E. T., Kirkwood, W. J., & Brewer, P. G. (2008). Unanticipated consequences of ocean acidification: A noisier ocean at lower pH. *Geophysical Research Letters*, 35(19), L19601. https://doi.org/10.1029/2008GL034913 |
| Ecological relevance of particle velocity & acceleration | Nedelec, S. L., Campbell, J., Radford, A. N., Simpson, S. D., & Merchant, N. D. (2016). Particle motion: the missing link in underwater acoustic ecology. *Methods in Ecology and Evolution*, 7(7), 836–842. https://doi.org/10.1111/2041-210X.12544 |
| Fish & invertebrate particle-motion reception | Popper, A. N., & Hawkins, A. D. (2018). The importance of particle motion to fishes and invertebrates. *The Journal of the Acoustical Society of America*, 143(1), 470–488. https://doi.org/10.1121/1.5021594 |
| Small-tank standing-wave artifacts & modal calibration | Rogers, P. H., Hawkins, A. D., Popper, A. N., Fay, R. R., & Gray, M. D. (2016). Parvulescu Revisited: Small Tank Acoustics for Bioacousticians. In A. N. Popper & A. Hawkins (Eds.), *The Effects of Noise on Aquatic Life II* (Vol. 875, pp. 933–941). Springer. https://doi.org/10.1007/978-1-4939-2981-8_115 |
| Cavity eigenmodes & harmonic Euler relation | Kinsler, L. E., Frey, A. R., Coppens, A. B., & Sanders, J. V. (2000). *Fundamentals of Acoustics* (4th ed.). Wiley; Urick, R. J. (1983). *Principles of Underwater Sound* (3rd ed.). McGraw-Hill. |

---

**Mariphony Ecosystem:** [`mariphony-spec`](https://github.com/Mariphony/mariphony-spec) · [**`mariphony-physics`**](https://github.com/Mariphony/mariphony-physics) · [`mariphony-vault`](https://github.com/Mariphony/mariphony-vault) · [`mariphony-ai`](https://github.com/Mariphony/mariphony-ai) · [`mariphony-twin`](https://github.com/Mariphony/mariphony-twin) · [`mariphony-policy`](https://github.com/Mariphony/mariphony-policy) · [`mariphony-hw`](https://github.com/Mariphony/mariphony-hw) · [`mariphony-studio`](https://github.com/Mariphony/mariphony-studio) · [Apache-2.0](LICENSE)
