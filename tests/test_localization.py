"""Unit tests for vector-sensor 3D DOA, GCC-PHAT, and 3D TDOA localization."""

from __future__ import annotations

import math

import numpy as np
import pytest
from api.main import app
from fastapi.testclient import TestClient

from mariphony_physics.localization import (
    estimate_vector_doa,
    gcc_phat_delay,
    localize_tdoa_3d,
    triangulate_bearings_2d,
)


@pytest.mark.parametrize(
    ("az_deg", "el_deg"),
    [
        (35.0, 15.0),
        (140.0, -25.0),
        (225.0, 30.0),
        (315.0, -10.0),
    ],
)
def test_vector_doa_all_four_quadrants_and_elevations(az_deg: float, el_deg: float) -> None:
    """Vector-sensor active intensity recovers 3D DOA within <1.0 deg across all quadrants."""
    fs = 16_000.0
    t = np.arange(2048) / fs
    p = np.sin(2.0 * math.pi * 600.0 * t) + 0.5 * np.sin(2.0 * math.pi * 1250.0 * t)

    az_rad = math.radians(az_deg)
    el_rad = math.radians(el_deg)
    # Unit vector pointing from sensor toward source
    u_src = np.array(
        [
            math.cos(el_rad) * math.sin(az_rad),
            math.cos(el_rad) * math.cos(az_rad),
            math.sin(el_rad),
        ]
    )
    # Plane wave arriving from u_src propagates along -u_src -> v = -(p / rho*c) * u_src
    rho_c = 1025.0 * 1500.0
    v_xyz = -(p[None, :] / rho_c) * u_src[:, None]

    res = estimate_vector_doa(p, v_xyz, sample_rate_hz=fs, freq_band_hz=(300.0, 2000.0))
    az_err = abs(((res.azimuth_deg - az_deg + 180.0) % 360.0) - 180.0)
    el_err = abs(res.elevation_deg - el_deg)

    assert az_err < 1.0
    assert el_err < 1.0
    assert res.field_regime == "far_field"
    assert res.active_to_reactive_ratio > 10.0


def test_triangulate_bearings_2d_recovers_position() -> None:
    """Two-sensor bearing intersection recovers true 2D coordinates."""
    true_xy = np.array([320.0, 480.0])
    sensors = np.array([[0.0, 0.0], [600.0, 0.0], [100.0, 800.0]])
    azimuths = [
        math.degrees(math.atan2(true_xy[0] - s[0], true_xy[1] - s[1])) % 360.0 for s in sensors
    ]
    res = triangulate_bearings_2d(sensors, azimuths, bearing_sigma_deg=1.5)
    err = math.hypot(res.position_xy_m[0] - true_xy[0], res.position_xy_m[1] - true_xy[1])
    assert err < 1e-6
    assert res.sigma_major_m >= res.sigma_minor_m > 0.0


def test_gcc_phat_subsample_fractional_delay() -> None:
    """GCC-PHAT recovers fractional sub-sample delay accurately."""
    fs = 48_000.0
    n = 4096
    rng = np.random.default_rng(123)
    # Broadband whale-like bandlimited pulse
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    spec = np.zeros_like(freqs, dtype=np.complex128)
    band = (freqs >= 500.0) & (freqs <= 8000.0)
    spec[band] = np.exp(1j * rng.uniform(0.0, 2.0 * math.pi, size=int(np.sum(band))))
    sig_b = np.fft.irfft(spec, n=n)

    true_delay_s = 12.35 / fs  # 12.35 samples fractional shift
    sig_a = np.fft.irfft(spec * np.exp(-1j * 2.0 * math.pi * freqs * true_delay_s), n=n)

    res = gcc_phat_delay(sig_a, sig_b, sample_rate_hz=fs, max_tau_s=0.01)
    assert abs(res.delay_s - true_delay_s) < (0.15 / fs)
    assert res.peak_confidence > 0.7


def test_localize_tdoa_3d_exact_recovery_and_collinear_gdop() -> None:
    """3D TDOA recovers synthetic whale coordinates (<0.5 m) and flags collinear GDOP."""
    c = 1500.0
    whale_xyz = np.array([420.0, -280.0, -180.0])
    good_array = np.array(
        [
            [0.0, 0.0, -10.0],
            [500.0, 0.0, -25.0],
            [0.0, 500.0, -40.0],
            [500.0, 500.0, -120.0],
            [250.0, 250.0, -220.0],
        ]
    )
    dists = np.linalg.norm(good_array - whale_xyz[None, :], axis=1)
    delays = (dists[1:] - dists[0]) / c

    res = localize_tdoa_3d(good_array, delays, sound_speed_m_s=c, timing_sigma_s=1e-4)
    err_m = float(np.linalg.norm(np.array(res.position_xyz_m) - whale_xyz))
    assert res.converged
    assert err_m < 0.5
    assert res.gdop < 15.0

    # Collinear array degrades GDOP dramatically
    collinear = np.array(
        [
            [0.0, 0.0, -20.0],
            [100.0, 0.0, -20.0],
            [200.0, 0.0, -20.0],
            [300.0, 0.0, -20.0],
        ]
    )
    d_col = np.linalg.norm(collinear - whale_xyz[None, :], axis=1)
    res_col = localize_tdoa_3d(collinear, (d_col[1:] - d_col[0]) / c, sound_speed_m_s=c)
    assert res_col.gdop > res.gdop * 100.0


def test_localization_api_endpoints() -> None:
    """FastAPI /v1/localization/vector-doa and /v1/localization/tdoa-3d return 200."""
    client = TestClient(app)
    fs = 8000.0
    t = np.arange(512) / fs
    p = np.sin(2.0 * math.pi * 400.0 * t)
    u = np.array([math.sqrt(0.5), math.sqrt(0.5), 0.0])  # 45 deg NE
    v = -(p[None, :] / (1025.0 * 1500.0)) * u[:, None]

    r_doa = client.post(
        "/v1/localization/vector-doa",
        json={
            "pressure": p.tolist(),
            "velocity_xyz": v.tolist(),
            "sample_rate_hz": fs,
            "freq_band_hz": [200.0, 1000.0],
        },
    )
    assert r_doa.status_code == 200
    assert abs(r_doa.json()["azimuth_deg"] - 45.0) < 1.0

    sensors = [
        [0.0, 0.0, -10.0],
        [400.0, 0.0, -20.0],
        [0.0, 400.0, -35.0],
        [400.0, 400.0, -110.0],
    ]
    target = np.array([150.0, 220.0, -90.0])
    s_arr = np.array(sensors)
    d = np.linalg.norm(s_arr - target[None, :], axis=1)
    delays = ((d[1:] - d[0]) / 1500.0).tolist()

    r_tdoa = client.post(
        "/v1/localization/tdoa-3d",
        json={
            "sensor_positions_xyz_m": sensors,
            "delays_s": delays,
            "sound_speed_m_s": 1500.0,
        },
    )
    assert r_tdoa.status_code == 200
    pos = np.array(r_tdoa.json()["position_xyz_m"])
    assert float(np.linalg.norm(pos - target)) < 0.5
