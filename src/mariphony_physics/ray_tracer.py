"""2D Gaussian Beam Ray Tracer for range-dependent ocean acoustics.

Solves the coupled kinematic and dynamic ray equations (Jensen, Kuperman,
Porter, & Schmidt, 2011, Ch. 3; Porter & Bucker, 1987) with caustic-safe
Gaussian beam summation, Rayleigh fluid/elastic bottom reflection loss,
surface / sea-ice reflection, and pH-aware Francois-Garrison absorption.
"""

from __future__ import annotations

import math

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from mariphony_physics.profiles import (
    BathymetryProfile,
    SeaIceProfile,
    SoundSpeedProfile,
)
from mariphony_physics.seawater import sound_absorption_db_per_km


class SeafloorProperties(BaseModel):
    """Acoustic properties of the fluid/attenuating seafloor half-space.

    Attributes
    ----------
    sound_speed_m_s : float
        Compressional wave speed in the seabed (m/s).
    density_kg_m3 : float
        Bulk seabed density (kg/m^3).
    attenuation_db_per_wavelength : float
        Bottom compressional attenuation in dB per wavelength (>= 0).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    sound_speed_m_s: float = Field(default=1650.0, gt=0.0)
    density_kg_m3: float = Field(default=1800.0, gt=0.0)
    attenuation_db_per_wavelength: float = Field(default=0.5, ge=0.0)


class RayPath(BaseModel):
    """Sampled trajectory of a single traced acoustic eigenray / launch ray."""

    model_config = ConfigDict(extra="forbid")

    launch_angle_deg: float
    ranges_m: list[float]
    depths_m: list[float]
    surface_bounces: int
    bottom_bounces: int


class GaussianBeamConfig(BaseModel):
    """Configuration for a 2D Gaussian beam ray-tracing run.

    Attributes
    ----------
    frequency_hz : float
        Acoustic source frequency in hertz.
    source_depth_m : float
        Source depth below the mean ocean surface in metres.
    max_range_m : float
        Maximum horizontal propagation range in metres.
    n_rays : int
        Number of rays launched across ``[min_angle_deg, max_angle_deg]``.
    min_angle_deg : float
        Minimum launch angle in degrees (negative = upward toward surface).
    max_angle_deg : float
        Maximum launch angle in degrees (positive = downward toward seabed).
    step_m : float
        Arc-length integration step size in metres.
    range_grid_count : int
        Number of horizontal output grid points for ``TL(r, z)``.
    depth_grid_count : int
        Number of vertical output grid points for ``TL(r, z)``.
    water_density_kg_m3 : float
        Seawater density in kg/m^3.
    temperature_c : float
        Representative water temperature for Francois-Garrison absorption.
    salinity_psu : float
        Representative salinity for Francois-Garrison absorption.
    ph : float
        Seawater pH for Francois-Garrison boric-acid absorption.
    """

    model_config = ConfigDict(extra="forbid")

    frequency_hz: float = Field(default=250.0, gt=0.0, le=500_000.0)
    source_depth_m: float = Field(default=1000.0, gt=0.0)
    max_range_m: float = Field(default=70_000.0, gt=0.0)
    n_rays: int = Field(default=61, ge=3, le=501)
    min_angle_deg: float = Field(default=-16.0, ge=-85.0, le=85.0)
    max_angle_deg: float = Field(default=16.0, ge=-85.0, le=85.0)
    step_m: float = Field(default=100.0, gt=0.0)
    range_grid_count: int = Field(default=120, ge=8, le=500)
    depth_grid_count: int = Field(default=60, ge=8, le=300)
    water_density_kg_m3: float = Field(default=1025.0, gt=0.0)
    temperature_c: float = Field(default=10.0, ge=-2.0, le=30.0)
    salinity_psu: float = Field(default=35.0, ge=25.0, le=42.0)
    ph: float = Field(default=8.1, ge=6.0, le=9.0)


class RayTraceResult(BaseModel):
    """Output of the 2D Gaussian beam ray tracer."""

    model_config = ConfigDict(extra="forbid")

    frequency_hz: float
    source_depth_m: float
    absorption_db_per_km: float
    ranges_m: list[float]
    depths_m: list[float]
    tl_coherent_db: list[list[float]]
    tl_incoherent_db: list[list[float]]
    rays: list[RayPath]


def rayleigh_reflection_coeff(
    grazing_angle_rad: float,
    c1_m_s: float,
    rho1_kg_m3: float,
    seafloor: SeafloorProperties,
) -> complex:
    """Compute complex Rayleigh reflection coefficient for a fluid/lossy seabed.

    Follows Jensen et al. (2011), §1.6.1, incorporating seabed attenuation via
    a complex bottom sound speed.

    Parameters
    ----------
    grazing_angle_rad : float
        Grazing angle relative to the local seabed tangent (radians, ``0..pi/2``).
    c1_m_s : float
        Water sound speed immediately above the seabed (m/s).
    rho1_kg_m3 : float
        Water density (kg/m^3).
    seafloor : SeafloorProperties
        Seabed compressional speed, density, and attenuation.

    Returns
    -------
    complex
        Complex plane-wave reflection coefficient ``R`` with ``|R| <= 1``.
    """
    theta = max(0.0, min(0.5 * math.pi, abs(grazing_angle_rad)))
    sin_t = math.sin(theta)
    cos_t = math.cos(theta)
    # Complex bottom sound speed for attenuation in dB/wavelength
    eta = seafloor.attenuation_db_per_wavelength / (40.0 * math.pi * math.log10(math.e))
    c2_complex = seafloor.sound_speed_m_s / complex(1.0, eta)
    n_sq = (c1_m_s / c2_complex) ** 2
    radicand = n_sq - (cos_t * cos_t)
    root = np.sqrt(radicand)
    if root.imag < 0.0:
        root = -root
    z1 = seafloor.density_kg_m3 * sin_t
    z2 = rho1_kg_m3 * root
    denom = z1 + z2
    if abs(denom) < 1e-15:
        return complex(-1.0, 0.0)
    return complex((z1 - z2) / denom)


def _seawater_absorption_db_per_km(
    frequency_hz: float,
    temperature_c: float,
    salinity_psu: float,
    depth_m: float,
    ph: float,
) -> float:
    """Evaluate pH-aware Francois-Garrison absorption across 1 Hz to 500 kHz."""
    depth_clamped = min(max(depth_m, 0.0), 3500.0)
    temp_clamped = min(max(temperature_c, -2.0), 22.0)
    sal_clamped = min(max(salinity_psu, 30.0), 35.0)
    if frequency_hz >= 200.0:
        return sound_absorption_db_per_km(
            temperature_c=temp_clamped,
            salinity_psu=sal_clamped,
            depth_m=depth_clamped,
            frequency_hz=min(frequency_hz, 500_000.0),
            ph=ph,
        )
    # Smooth boric-acid relaxation continuation below 200 Hz
    alpha_200 = sound_absorption_db_per_km(
        temperature_c=temp_clamped,
        salinity_psu=sal_clamped,
        depth_m=depth_clamped,
        frequency_hz=200.0,
        ph=ph,
    )
    f_khz = frequency_hz / 1000.0
    f1_khz = 0.78 * math.sqrt(sal_clamped / 35.0) * math.exp(temp_clamped / 26.0)
    ratio = ((f_khz**2) / (f1_khz**2 + f_khz**2)) / ((0.2**2) / (f1_khz**2 + 0.2**2))
    return float(alpha_200 * ratio)


def trace_gaussian_beams(
    profile: SoundSpeedProfile,
    bathymetry: BathymetryProfile,
    config: GaussianBeamConfig,
    seafloor: SeafloorProperties | None = None,
    sea_ice: SeaIceProfile | None = None,
    max_returned_rays: int = 25,
) -> RayTraceResult:
    """Run 2D Gaussian beam ray tracing and compute coherent/incoherent TL(r, z).

    Integrates the ray ODEs ``(dr/ds, dz/ds, dxi/ds, dzeta/ds)`` and dynamic
    beam-spreading equations ``(dq/ds, dp/ds)`` with RK4, accumulating complex
    Gaussian beam contributions onto a regular ``(r, z)`` receiver grid.

    Parameters
    ----------
    profile : SoundSpeedProfile
        Differentiable sound-speed profile ``c(z)``.
    bathymetry : BathymetryProfile
        Range-dependent seafloor depth profile ``H(r)``.
    config : GaussianBeamConfig
        Frequency, source depth, angular fan, and grid configuration.
    seafloor : SeafloorProperties, optional
        Seabed acoustic parameters for Rayleigh reflection loss.
    sea_ice : SeaIceProfile, optional
        Surface sea-ice draft and reflection loss profile.
    max_returned_rays : int, optional
        Maximum number of decimated ray paths returned for plotting.

    Returns
    -------
    RayTraceResult
        Ray trajectories and 2D coherent / incoherent Transmission Loss grids.
    """
    bed = seafloor if seafloor is not None else SeafloorProperties()
    ice = sea_ice if sea_ice is not None else SeaIceProfile()

    max_depth = float(np.max(bathymetry.depths_m))
    r_grid = np.linspace(
        config.max_range_m / config.range_grid_count,
        config.max_range_m,
        config.range_grid_count,
        dtype=np.float64,
    )
    z_grid = np.linspace(
        max_depth / (config.depth_grid_count + 1),
        max_depth * (1.0 - 1.0 / (config.depth_grid_count + 1)),
        config.depth_grid_count,
        dtype=np.float64,
    )

    omega = 2.0 * math.pi * config.frequency_hz
    c_src = float(profile.speed(config.source_depth_m))
    alpha_db_km = _seawater_absorption_db_per_km(
        frequency_hz=config.frequency_hz,
        temperature_c=config.temperature_c,
        salinity_psu=config.salinity_psu,
        depth_m=config.source_depth_m,
        ph=config.ph,
    )
    alpha_np_m = alpha_db_km / (1000.0 * 20.0 * math.log10(math.e))

    angles_deg = np.linspace(config.min_angle_deg, config.max_angle_deg, config.n_rays)
    d_theta = math.radians(abs(config.max_angle_deg - config.min_angle_deg)) / max(
        config.n_rays - 1, 1
    )
    # Initial Gaussian beam scale parameter (Porter & Bucker, 1987)
    eps_beam = complex(0.0, -max(2.0 * c_src / config.frequency_hz, config.max_range_m * 0.04))

    p_coherent = np.zeros((config.depth_grid_count, config.range_grid_count), dtype=np.complex128)
    p_incoherent_sq = np.zeros((config.depth_grid_count, config.range_grid_count), dtype=np.float64)

    # Select evenly spaced ray indices to return for visualization
    n_return = min(max_returned_rays, config.n_rays)
    returned_indices = set(np.linspace(0, config.n_rays - 1, n_return, dtype=int).tolist())
    saved_rays: list[RayPath] = []

    ds = config.step_m
    max_steps = math.ceil(1.6 * config.max_range_m / ds) + 5

    for ray_idx, ang_deg in enumerate(angles_deg):
        theta0 = math.radians(float(ang_deg))
        r = 0.0
        z = config.source_depth_m
        xi = math.cos(theta0) / c_src
        zeta = math.sin(theta0) / c_src
        tau = 0.0
        s_total = 0.0
        q_c = eps_beam
        p_c = complex(1.0 / c_src, 0.0)
        refl = complex(1.0, 0.0)
        surf_bounces = 0
        bot_bounces = 0

        keep_ray = ray_idx in returned_indices
        ray_r: list[float] = [r]
        ray_z: list[float] = [z]
        next_r_idx = 0

        for _ in range(max_steps):
            if r >= config.max_range_m or abs(refl) < 1e-4:
                break

            # RK4 step for kinematic + dynamic ray variables
            def deriv(
                _z: float,
                _xi: float,
                _zeta: float,
                _q: complex,
                _p: complex,
            ) -> tuple[float, float, float, float, complex, complex]:
                c_val = float(profile.speed(_z))
                dc_dz = float(profile.dspeed_dz(_z))
                d2c_dz2 = float(profile.d2speed_dz2(_z))
                dr_ds = c_val * _xi
                dz_ds = c_val * _zeta
                dzeta_ds = -dc_dz / (c_val * c_val)
                cos_t = max(-1.0, min(1.0, c_val * _xi))
                c_nn = d2c_dz2 * (cos_t * cos_t)
                dq_ds = c_val * _p
                dp_ds = -(c_nn / (c_val * c_val)) * _q
                return dr_ds, dz_ds, dzeta_ds, 1.0 / c_val, dq_ds, dp_ds

            k1 = deriv(z, xi, zeta, q_c, p_c)
            k2 = deriv(
                z + 0.5 * ds * k1[1],
                xi,
                zeta + 0.5 * ds * k1[2],
                q_c + 0.5 * ds * k1[4],
                p_c + 0.5 * ds * k1[5],
            )
            k3 = deriv(
                z + 0.5 * ds * k2[1],
                xi,
                zeta + 0.5 * ds * k2[2],
                q_c + 0.5 * ds * k2[4],
                p_c + 0.5 * ds * k2[5],
            )
            k4 = deriv(
                z + ds * k3[1],
                xi,
                zeta + ds * k3[2],
                q_c + ds * k3[4],
                p_c + ds * k3[5],
            )

            r_prev, z_prev, tau_prev = r, z, tau
            q_prev, p_prev = q_c, p_c

            r += (ds / 6.0) * (k1[0] + 2.0 * k2[0] + 2.0 * k3[0] + k4[0])
            z += (ds / 6.0) * (k1[1] + 2.0 * k2[1] + 2.0 * k3[1] + k4[1])
            zeta += (ds / 6.0) * (k1[2] + 2.0 * k2[2] + 2.0 * k3[2] + k4[2])
            tau += (ds / 6.0) * (k1[3] + 2.0 * k2[3] + 2.0 * k3[3] + k4[3])
            q_c += (ds / 6.0) * (k1[4] + 2.0 * k2[4] + 2.0 * k3[4] + k4[4])
            p_c += (ds / 6.0) * (k1[5] + 2.0 * k2[5] + 2.0 * k3[5] + k4[5])
            s_total += ds

            # Surface / sea-ice reflection
            z_top = float(ice.draft_m(r))
            if z < z_top:
                z = 2.0 * z_top - z
                zeta = abs(zeta)
                refl *= ice.reflection_amplitude(r)
                surf_bounces += 1

            # Sloping seafloor reflection
            z_bot = float(bathymetry.depth_m(r))
            if z > z_bot:
                z = 2.0 * z_bot - z
                slope = float(bathymetry.slope(r))
                beta = math.atan(slope)
                # Local tangent t = (cos b, sin b), upward normal n = (sin b, -cos b)
                c_loc = float(profile.speed(z_bot))
                vx = c_loc * xi
                vz = c_loc * zeta
                nx = math.sin(beta)
                nz = -math.cos(beta)
                dot_n = vx * nx + vz * nz
                if dot_n < 0.0:
                    grazing = math.asin(min(1.0, abs(dot_n) / max(math.hypot(vx, vz), 1e-12)))
                    refl *= rayleigh_reflection_coeff(
                        grazing_angle_rad=grazing,
                        c1_m_s=c_loc,
                        rho1_kg_m3=config.water_density_kg_m3,
                        seafloor=bed,
                    )
                    vx_new = vx - 2.0 * dot_n * nx
                    vz_new = vz - 2.0 * dot_n * nz
                    xi = vx_new / c_loc
                    zeta = vz_new / c_loc
                    bot_bounces += 1

            # Re-normalize slowness magnitude to 1/c(z) to prevent numerical drift
            c_now = float(profile.speed(z))
            slow_norm = math.hypot(xi, zeta)
            if slow_norm > 0.0:
                scale = (1.0 / c_now) / slow_norm
                xi *= scale
                zeta *= scale

            if keep_ray and (len(ray_r) < 300) and (r - ray_r[-1] >= config.max_range_m / 240.0):
                ray_r.append(round(r, 2))
                ray_z.append(round(z, 2))

            # Accumulate Gaussian beam at any receiver range columns crossed in this step
            while next_r_idx < config.range_grid_count and r >= r_grid[next_r_idx]:
                if r <= r_prev:
                    break
                frac = (r_grid[next_r_idx] - r_prev) / (r - r_prev)
                z_hit = z_prev + frac * (z - z_prev)
                tau_hit = tau_prev + frac * (tau - tau_prev)
                q_hit = q_prev + frac * (q_c - q_prev)
                p_hit = p_prev + frac * (p_c - p_prev)
                c_hit = float(profile.speed(z_hit))
                cos_hit = max(0.1, abs(c_hit * xi))

                # Complex beam parameter: p/q = curvature + i * 2/(omega * W^2)
                pq = p_hit / q_hit
                imag_pq = max(pq.imag, 1e-12)
                # Beam half-width W(s)
                width_m = math.sqrt(2.0 / (omega * imag_pq))
                # Normal distance n from ray centerline to receiver depths
                n_dist = (z_grid - z_hit) * cos_hit
                mask = np.abs(n_dist) <= 3.5 * width_m
                if np.any(mask):
                    n_m = n_dist[mask]
                    # Gaussian amplitude + phase (Jensen et al. 2011, Eq. 3.63)
                    amp_base = (
                        d_theta
                        * math.sqrt(
                            max(abs(eps_beam) * c_hit * abs(math.cos(theta0)), 1e-12)
                            / max(r_grid[next_r_idx] * c_src * abs(q_hit), 1e-12)
                        )
                        * math.exp(-alpha_np_m * s_total)
                        * abs(refl)
                    )
                    # Phase including reflection phase, travel time, and wavefront curvature
                    refl_phase = np.angle(refl)
                    q_phase = -0.5 * np.angle(q_hit / eps_beam)
                    phase = omega * (tau_hit + 0.5 * pq.real * (n_m * n_m)) + refl_phase + q_phase
                    gauss = np.exp(-0.5 * omega * imag_pq * (n_m * n_m))
                    contrib = amp_base * gauss * np.exp(1j * phase)
                    p_coherent[mask, next_r_idx] += contrib
                    p_incoherent_sq[mask, next_r_idx] += np.abs(contrib) ** 2

                next_r_idx += 1

        if keep_ray:
            if ray_r[-1] < r:
                ray_r.append(round(r, 2))
                ray_z.append(round(z, 2))
            saved_rays.append(
                RayPath(
                    launch_angle_deg=round(float(ang_deg), 3),
                    ranges_m=ray_r,
                    depths_m=ray_z,
                    surface_bounces=surf_bounces,
                    bottom_bounces=bot_bounces,
                )
            )

    tl_coh = -20.0 * np.log10(np.maximum(np.abs(p_coherent), 1e-10))
    tl_inc = -10.0 * np.log10(np.maximum(p_incoherent_sq, 1e-20))
    tl_coh = np.clip(tl_coh, 0.0, 160.0)
    tl_inc = np.clip(tl_inc, 0.0, 160.0)

    return RayTraceResult(
        frequency_hz=config.frequency_hz,
        source_depth_m=config.source_depth_m,
        absorption_db_per_km=round(alpha_db_km, 6),
        ranges_m=[round(float(x), 2) for x in r_grid],
        depths_m=[round(float(x), 2) for x in z_grid],
        tl_coherent_db=[[round(float(v), 3) for v in row] for row in tl_coh],
        tl_incoherent_db=[[round(float(v), 3) for v in row] for row in tl_inc],
        rays=saved_rays,
    )
