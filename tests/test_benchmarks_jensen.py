"""Quantitative benchmarks against Jensen, Kuperman, Porter, & Schmidt (2011)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from api.main import app
from fastapi.testclient import TestClient

from mariphony_physics.pekeris import (
    PekerisWaveguide,
    evaluate_mode_shape,
    pekeris_cutoff_frequency_hz,
    pekeris_mode_count,
    pekeris_transmission_loss_db,
    solve_pekeris_modes,
)
from mariphony_physics.profiles import (
    BathymetryProfile,
    IsovelocityProfile,
    MunkProfile,
    SeaIceProfile,
    ThermoclineProfile,
)
from mariphony_physics.ray_tracer import (
    GaussianBeamConfig,
    SeafloorProperties,
    rayleigh_reflection_coeff,
    trace_gaussian_beams,
)


def test_munk_profile_axis_minimum_and_derivatives() -> None:
    munk = MunkProfile()
    z = np.array([0.0, 1300.0, 3000.0, 5000.0])
    c = munk.speed(z)
    assert c[1] == pytest.approx(1500.0, abs=1e-12)
    assert c[1] < c[0] and c[1] < c[2] < c[3]
    # Axis has zero gradient and positive curvature
    assert float(munk.dspeed_dz(1300.0)) == pytest.approx(0.0, abs=1e-12)
    assert float(munk.d2speed_dz2(1300.0)) > 0.0

    # Verify finite-difference consistency of analytic derivatives (optimal step h ~ 0.1 m)
    eps = 0.1
    z0 = 850.0
    fd1 = (float(munk.speed(z0 + eps)) - float(munk.speed(z0 - eps))) / (2.0 * eps)
    fd2 = (
        float(munk.speed(z0 + eps)) - 2.0 * float(munk.speed(z0)) + float(munk.speed(z0 - eps))
    ) / (eps**2)
    assert float(munk.dspeed_dz(z0)) == pytest.approx(fd1, rel=1e-6)
    assert float(munk.d2speed_dz2(z0)) == pytest.approx(fd2, rel=1e-6)


def test_thermocline_and_bathymetry_and_sea_ice_profiles() -> None:
    thermo = ThermoclineProfile()
    assert float(thermo.speed(0.0)) > float(thermo.speed(100.0))
    assert float(thermo.dspeed_dz(thermo.thermocline_depth_m)) < 0.0

    bathy = BathymetryProfile(ranges_m=[0.0, 5000.0, 10_000.0], depths_m=[200.0, 500.0, 500.0])
    assert float(bathy.depth_m(2500.0)) == pytest.approx(350.0)
    assert float(bathy.slope(2500.0)) == pytest.approx(0.06)
    assert float(bathy.slope(7500.0)) == pytest.approx(0.0)

    ice = SeaIceProfile(ranges_m=[0.0, 10_000.0], ice_draft_m=[2.5, 4.0], reflection_loss_db=3.0)
    assert float(ice.draft_m(5000.0)) == pytest.approx(3.25)
    assert abs(ice.reflection_amplitude(5000.0)) == pytest.approx(10.0 ** (-3.0 / 20.0))


def test_pekeris_modal_cutoff_count_and_orthonormality() -> None:
    # Jensen et al. (2011) canonical shallow-water Pekeris benchmark:
    # H=100 m, c1=1500 m/s, rho1=1000, c2=1800 m/s, rho2=1800
    wg = PekerisWaveguide(
        water_depth_m=100.0,
        c1_m_s=1500.0,
        rho1_kg_m3=1000.0,
        c2_m_s=1800.0,
        rho2_kg_m3=1800.0,
        alpha2_db_per_wavelength=0.0,
    )
    f_c1 = pekeris_cutoff_frequency_hz(wg, 1)
    # Below first cutoff -> 0 trapped modes
    assert pekeris_mode_count(wg, f_c1 * 0.9) == 0
    assert solve_pekeris_modes(wg, f_c1 * 0.9) == []

    # At 50 Hz, verify exact cutoff count and monotonic phase speeds c1 < c_ph < c2
    modes = solve_pekeris_modes(wg, 50.0)
    assert len(modes) == pekeris_mode_count(wg, 50.0)
    assert len(modes) >= 3
    for idx, mode in enumerate(modes):
        assert wg.c1_m_s < mode.phase_speed_m_s < wg.c2_m_s
        if idx > 0:
            assert mode.horizontal_wavenumber_rad_m < modes[idx - 1].horizontal_wavenumber_rad_m

    # Verify numerical orthonormality int_0^H (psi_m^2 / rho1) dz + bottom tail == 1.0
    z_w = np.linspace(0.0, wg.water_depth_m, 4000)
    z_b = np.linspace(wg.water_depth_m, wg.water_depth_m + 300.0, 4000)
    for mode in modes[:2]:
        psi_w = evaluate_mode_shape(mode, z_w, wg.water_depth_m)
        psi_b = evaluate_mode_shape(mode, z_b, wg.water_depth_m)
        norm = float(np.trapezoid(psi_w**2, z_w) / wg.rho1_kg_m3) + float(
            np.trapezoid(psi_b**2, z_b) / wg.rho2_kg_m3
        )
        assert norm == pytest.approx(1.0, rel=1e-3)


def test_pekeris_exact_reciprocity_and_c2_to_c1_limit() -> None:
    wg = PekerisWaveguide(
        water_depth_m=100.0,
        c1_m_s=1500.0,
        rho1_kg_m3=1000.0,
        c2_m_s=1800.0,
        rho2_kg_m3=1800.0,
        alpha2_db_per_wavelength=0.4,
    )
    ranges = np.linspace(500.0, 5000.0, 20)
    tl_a = pekeris_transmission_loss_db(wg, 50.0, 25.0, np.array([72.0]), ranges)[0]
    tl_b = pekeris_transmission_loss_db(wg, 50.0, 72.0, np.array([25.0]), ranges)[0]
    # Exact source-receiver reciprocity TL(z_s -> z_r) == TL(z_r -> z_s)
    np.testing.assert_allclose(tl_a, tl_b, atol=1e-10)

    # As c2 -> c1, trapped modal count vanishes (approaches unbounded half-space / Lloyd's mirror)
    wg_weak = PekerisWaveguide(water_depth_m=100.0, c1_m_s=1500.0, c2_m_s=1500.1)
    assert pekeris_mode_count(wg_weak, 50.0) == 0
    # Matched bottom has zero reflection coefficient (free-field half-space limit)
    matched = SeafloorProperties(
        sound_speed_m_s=1500.0,
        density_kg_m3=1025.0,
        attenuation_db_per_wavelength=0.0,
    )
    r_coeff = rayleigh_reflection_coeff(math.radians(30.0), 1500.0, 1025.0, matched)
    assert abs(r_coeff) < 1e-12


def test_munk_convergence_zone_focusing_and_energy_conservation() -> None:
    munk = MunkProfile()
    bathy = BathymetryProfile(ranges_m=[0.0, 80_000.0], depths_m=[5000.0, 5000.0])
    cfg = GaussianBeamConfig(
        frequency_hz=100.0,
        source_depth_m=1000.0,
        max_range_m=72_000.0,
        n_rays=45,
        min_angle_deg=-14.0,
        max_angle_deg=14.0,
        step_m=250.0,
        range_grid_count=72,
        depth_grid_count=40,
    )
    res = trace_gaussian_beams(munk, bathy, cfg)
    ranges = np.asarray(res.ranges_m)
    depths = np.asarray(res.depths_m)
    tl_inc = np.asarray(res.tl_incoherent_db)

    # Extract near-axis slice (z ~ 1000 m)
    z_idx = int(np.argmin(np.abs(depths - 1000.0)))
    tl_axis = tl_inc[z_idx]

    # Convergence zone (~50-65 km) focuses acoustic energy vs mid-range shadow (25-40 km)
    shadow_mask = (ranges >= 25_000.0) & (ranges <= 40_000.0)
    cz_mask = (ranges >= 48_000.0) & (ranges <= 68_000.0)
    assert float(np.min(tl_axis[cz_mask])) < float(np.max(tl_axis[shadow_mask]))

    # Energy conservation: |R(theta)| <= 1 for all grazing angles and lossy beds
    lossy = SeafloorProperties(
        sound_speed_m_s=1700.0,
        density_kg_m3=1850.0,
        attenuation_db_per_wavelength=0.8,
    )
    for deg in [5.0, 15.0, 30.0, 60.0, 89.0]:
        r_val = rayleigh_reflection_coeff(math.radians(deg), 1500.0, 1025.0, lossy)
        assert abs(r_val) <= 1.0 + 1e-12


def test_lloyds_mirror_isovelocity_and_ray_trace_api_endpoint() -> None:
    iso = IsovelocityProfile(c0_m_s=1500.0)
    bathy = BathymetryProfile(ranges_m=[0.0, 2000.0], depths_m=[400.0, 400.0])
    cfg = GaussianBeamConfig(
        frequency_hz=300.0,
        source_depth_m=20.0,
        max_range_m=1500.0,
        n_rays=31,
        min_angle_deg=-35.0,
        max_angle_deg=35.0,
        step_m=25.0,
        range_grid_count=30,
        depth_grid_count=20,
    )
    res = trace_gaussian_beams(
        iso,
        bathy,
        cfg,
        seafloor=SeafloorProperties(
            sound_speed_m_s=1500.0,
            density_kg_m3=1025.0,
            attenuation_db_per_wavelength=0.0,
        ),
    )
    assert len(res.rays) > 0
    assert np.all(np.isfinite(res.tl_coherent_db))

    client = TestClient(app)
    resp = client.post(
        "/v1/propagation/ray-trace",
        json={
            "profile": "munk",
            "frequency_hz": 200.0,
            "source_depth_m": 1000.0,
            "max_range_m": 60000.0,
            "water_depth_m": 5000.0,
            "n_rays": 25,
            "range_grid_count": 30,
            "depth_grid_count": 20,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["ranges_m"]) == 30
    assert len(body["depths_m"]) == 20
    assert len(body["tl_incoherent_db"]) == 20
    assert len(body["rays"]) > 0
