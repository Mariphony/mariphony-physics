"""Analytical / root-finding Pekeris waveguide normal-mode solver.

Implements the canonical Pekeris shallow-water acoustic waveguide (Jensen,
Kuperman, Porter, & Schmidt, 2011, Ch. 2 §2.4.5 & Ch. 5): a homogeneous
water column of depth ``H``, sound speed ``c1``, and density ``rho1`` over a
homogeneous fluid/attenuating half-space ``(c2, rho2, alpha2)``.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.optimize import brentq


class PekerisWaveguide(BaseModel):
    """Parameters defining a Pekeris shallow-water acoustic waveguide.

    Attributes
    ----------
    water_depth_m : float
        Uniform water column depth ``H`` in metres.
    c1_m_s : float
        Water column sound speed ``c_1`` in m/s.
    rho1_kg_m3 : float
        Water column density ``rho_1`` in kg/m^3.
    c2_m_s : float
        Bottom half-space compressional sound speed ``c_2`` in m/s (``c2 > c1``).
    rho2_kg_m3 : float
        Bottom half-space density ``rho_2`` in kg/m^3.
    alpha2_db_per_wavelength : float
        Bottom compressional attenuation in dB per wavelength (>= 0).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    water_depth_m: float = Field(default=100.0, gt=0.0)
    c1_m_s: float = Field(default=1500.0, gt=0.0)
    rho1_kg_m3: float = Field(default=1000.0, gt=0.0)
    c2_m_s: float = Field(default=1800.0, gt=0.0)
    rho2_kg_m3: float = Field(default=1800.0, gt=0.0)
    alpha2_db_per_wavelength: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def _validate_contrast(self) -> PekerisWaveguide:
        if self.c2_m_s <= self.c1_m_s:
            raise ValueError("c2_m_s must be strictly greater than c1_m_s for trapped modes")
        return self


class PekerisMode(BaseModel):
    """Single trapped propagating normal mode in a Pekeris waveguide."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    mode_number: int = Field(ge=1)
    cutoff_frequency_hz: float
    horizontal_wavenumber_rad_m: float
    vertical_wavenumber_water_rad_m: float
    evanescent_decay_bottom_rad_m: float
    phase_speed_m_s: float
    modal_attenuation_np_m: float
    normalization_amplitude: float


def pekeris_cutoff_frequency_hz(waveguide: PekerisWaveguide, mode_number: int) -> float:
    r"""Compute exact cutoff frequency (Hz) for trapped Pekeris mode ``m``.

    .. math::
        f_{c,m} = \frac{(m - \tfrac{1}{2}) c_1}{2 H \sqrt{1 - (c_1/c_2)^2}}
    """
    if mode_number < 1:
        raise ValueError("mode_number must be >= 1")
    sin_crit = math.sqrt(1.0 - (waveguide.c1_m_s / waveguide.c2_m_s) ** 2)
    return (mode_number - 0.5) * waveguide.c1_m_s / (2.0 * waveguide.water_depth_m * sin_crit)


def pekeris_mode_count(waveguide: PekerisWaveguide, frequency_hz: float) -> int:
    """Return the exact number of trapped propagating modes at ``frequency_hz``."""
    if frequency_hz <= 0.0:
        raise ValueError("frequency_hz must be strictly positive")
    sin_crit = math.sqrt(1.0 - (waveguide.c1_m_s / waveguide.c2_m_s) ** 2)
    return max(
        0,
        math.floor(
            2.0 * waveguide.water_depth_m * frequency_hz * sin_crit / waveguide.c1_m_s + 0.5
        ),
    )


def solve_pekeris_modes(
    waveguide: PekerisWaveguide,
    frequency_hz: float,
) -> list[PekerisMode]:
    r"""Solve the Pekeris characteristic dispersion equation for all trapped modes.

    Finds exact horizontal wavenumbers ``k_rm in (k2, k1)`` via Brent root
    finding on the monotonic modal phase equation (Jensen et al., 2011, §2.4.5):

    .. math::
        \gamma_1 H + \arctan\!\left(\frac{\rho_2 \gamma_1}{\rho_1 \gamma_2}\right)
        = m \pi
    """
    n_modes = pekeris_mode_count(waveguide, frequency_hz)
    if n_modes == 0:
        return []

    omega = 2.0 * math.pi * frequency_hz
    k1 = omega / waveguide.c1_m_s
    k2 = omega / waveguide.c2_m_s
    h_m = waveguide.water_depth_m
    rho_ratio = waveguide.rho2_kg_m3 / waveguide.rho1_kg_m3

    # Bottom attenuation in Nepers/m for perturbative modal attenuation
    wavelength_2 = waveguide.c2_m_s / frequency_hz
    alpha2_np_m = waveguide.alpha2_db_per_wavelength / (wavelength_2 * 20.0 * math.log10(math.e))

    modes: list[PekerisMode] = []
    eps = (k1 - k2) * 1e-12

    for m in range(1, n_modes + 1):

        def phase_residual(kr: float, target_m: int = m) -> float:
            g1 = math.sqrt(max(k1 * k1 - kr * kr, 0.0))
            g2 = math.sqrt(max(kr * kr - k2 * k2, 0.0))
            if g2 == 0.0:
                return g1 * h_m + 0.5 * math.pi - target_m * math.pi
            return g1 * h_m + math.atan(rho_ratio * g1 / g2) - target_m * math.pi

        kr_m = float(brentq(phase_residual, k2 + eps, k1 - eps, xtol=1e-13, rtol=1e-13))
        g1_m = math.sqrt(max(k1 * k1 - kr_m * kr_m, 0.0))
        g2_m = math.sqrt(max(kr_m * kr_m - k2 * k2, 0.0))

        # Exact mode normalization: int_0^H (psi^2 / rho1) dz + int_H^inf (psi^2 / rho2) dz = 1
        sin_g1h = math.sin(g1_m * h_m)
        water_int = (0.5 * h_m - math.sin(2.0 * g1_m * h_m) / (4.0 * g1_m)) / waveguide.rho1_kg_m3
        bottom_int = (sin_g1h * sin_g1h) / (2.0 * waveguide.rho2_kg_m3 * g2_m)
        amp_m = 1.0 / math.sqrt(water_int + bottom_int)

        # Perturbative modal attenuation (Jensen et al., 2011, Eq. 5.95)
        alpha_m = (k2 * alpha2_np_m / kr_m) * bottom_int * (amp_m * amp_m)

        modes.append(
            PekerisMode(
                mode_number=m,
                cutoff_frequency_hz=pekeris_cutoff_frequency_hz(waveguide, m),
                horizontal_wavenumber_rad_m=kr_m,
                vertical_wavenumber_water_rad_m=g1_m,
                evanescent_decay_bottom_rad_m=g2_m,
                phase_speed_m_s=omega / kr_m,
                modal_attenuation_np_m=alpha_m,
                normalization_amplitude=amp_m,
            )
        )

    return modes


def evaluate_mode_shape(
    mode: PekerisMode,
    depths_m: float | NDArray[np.float64],
    water_depth_m: float,
) -> NDArray[np.float64]:
    """Evaluate normalized mode depth function ``psi_m(z)`` in water and seabed."""
    z = np.asarray(depths_m, dtype=np.float64)
    in_water = z <= water_depth_m
    sin_h = math.sin(mode.vertical_wavenumber_water_rad_m * water_depth_m)
    psi_water = mode.normalization_amplitude * np.sin(mode.vertical_wavenumber_water_rad_m * z)
    psi_bottom = (
        mode.normalization_amplitude
        * sin_h
        * np.exp(-mode.evanescent_decay_bottom_rad_m * np.maximum(z - water_depth_m, 0.0))
    )
    return np.asarray(np.where(in_water, psi_water, psi_bottom), dtype=np.float64)


def pekeris_transmission_loss_db(
    waveguide: PekerisWaveguide,
    frequency_hz: float,
    source_depth_m: float,
    receiver_depths_m: NDArray[np.float64],
    ranges_m: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Compute coherent normal-mode Transmission Loss ``TL(z_r, r)`` in dB re 1 m.

    Uses the standard Hankel asymptotic modal sum (Jensen et al., 2011, Eq. 5.14)
    normalized to a unit point source at 1 m (``TL = -20 log10 |4 pi p(r, z)|``),
    preserving exact source-receiver reciprocity ``TL(z_s -> z_r) == TL(z_r -> z_s)``.

    Returns
    -------
    NDArray[np.float64]
        2D array of shape ``(len(receiver_depths_m), len(ranges_m))`` in dB re 1 m.
    """
    modes = solve_pekeris_modes(waveguide, frequency_hz)
    r = np.asarray(ranges_m, dtype=np.float64)
    z = np.asarray(receiver_depths_m, dtype=np.float64)
    if np.any(r <= 0.0):
        raise ValueError("ranges_m must be strictly positive")

    field = np.zeros((z.size, r.size), dtype=np.complex128)
    prefactor = (1j * np.exp(-1j * math.pi / 4.0)) / (
        waveguide.rho1_kg_m3 * np.sqrt(8.0 * math.pi * r)
    )

    for mode in modes:
        psi_s = float(evaluate_mode_shape(mode, source_depth_m, waveguide.water_depth_m))
        psi_r = evaluate_mode_shape(mode, z, waveguide.water_depth_m)
        kr = mode.horizontal_wavenumber_rad_m
        radial = np.exp((1j * kr - mode.modal_attenuation_np_m) * r) / math.sqrt(kr)
        field += np.outer(psi_r * psi_s, prefactor * radial)

    pressure_norm = np.abs(4.0 * math.pi * field)
    return np.asarray(-20.0 * np.log10(np.maximum(pressure_norm, 1e-12)), dtype=np.float64)
