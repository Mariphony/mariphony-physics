"""Physical-identity tests for particle motion and hydrophone gradients."""

import numpy as np
import pytest

from mariphony_physics.particle_motion import (
    differentiate_particle_velocity,
    plane_wave_particle_acceleration,
    plane_wave_particle_velocity,
    plane_wave_specific_impedance,
    pressure_gradient_acceleration,
    spherical_wave_particle_acceleration,
    spherical_wave_particle_velocity,
    spherical_wave_specific_impedance,
)


def test_plane_wave_pressure_velocity_impedance_identity() -> None:
    pressure_pa = 150.0
    density_kg_m3 = 1025.0
    sound_speed_m_s = 1500.0
    velocity = plane_wave_particle_velocity(
        pressure_pa,
        density_kg_m3,
        sound_speed_m_s,
        direction=(0.0, 1.0, 0.0),
    )

    assert velocity == pytest.approx([0.0, pressure_pa / (density_kg_m3 * sound_speed_m_s), 0.0])
    assert plane_wave_specific_impedance(density_kg_m3, sound_speed_m_s) == pytest.approx(
        density_kg_m3 * sound_speed_m_s
    )
    assert pressure_pa / np.linalg.norm(velocity) == pytest.approx(density_kg_m3 * sound_speed_m_s)


def test_plane_wave_preserves_pressure_time_series_shape() -> None:
    pressures = np.array([0.0, 10.0, -10.0], dtype=np.float64)
    velocities = plane_wave_particle_velocity(pressures, 1000.0, 1500.0)

    assert velocities.shape == (3, 3)
    assert velocities[0] == pytest.approx(pressures / 1_500_000.0)
    assert velocities[1:] == pytest.approx(np.zeros((2, 3)))


def test_harmonic_acceleration_is_omega_times_velocity_with_quadrature_phase() -> None:
    velocity = np.array([1.0 + 2.0j, -0.5j, 0.0j], dtype=np.complex128)

    acceleration = plane_wave_particle_acceleration(velocity, frequency_hz=100.0)

    assert acceleration == pytest.approx(1j * 2.0 * np.pi * 100.0 * velocity)


def test_outgoing_spherical_wave_has_near_field_velocity_boost() -> None:
    frequency_hz = 100.0
    sound_speed_m_s = 1500.0
    kr = 0.01
    radius_m = kr * sound_speed_m_s / (2.0 * np.pi * frequency_hz)
    pressure = 2.0 + 1.0j
    density_kg_m3 = 1025.0
    velocity = spherical_wave_particle_velocity(
        pressure,
        frequency_hz,
        radius_m,
        density_kg_m3,
        sound_speed_m_s,
    )

    normalized_speed = np.linalg.norm(velocity) / (
        abs(pressure) / (density_kg_m3 * sound_speed_m_s)
    )

    assert normalized_speed == pytest.approx(np.sqrt(1.0 + (1.0 / kr) ** 2))
    assert normalized_speed == pytest.approx(1.0 / kr, rel=1e-4)


def test_spherical_wave_impedance_approaches_plane_wave_far_field() -> None:
    density_kg_m3 = 1025.0
    sound_speed_m_s = 1500.0
    impedance = spherical_wave_specific_impedance(
        frequency_hz=1000.0,
        radius_m=10_000.0,
        density_kg_m3=density_kg_m3,
        sound_speed_m_s=sound_speed_m_s,
    )

    assert impedance == pytest.approx(density_kg_m3 * sound_speed_m_s, rel=1e-4)


def test_spherical_wave_acceleration_is_harmonic_velocity_derivative() -> None:
    frequency_hz = 100.0
    velocity = spherical_wave_particle_velocity(
        pressure_phasor_pa=2.0 + 1.0j,
        frequency_hz=frequency_hz,
        radius_m=2.0,
        density_kg_m3=1025.0,
        sound_speed_m_s=1500.0,
    )
    acceleration = spherical_wave_particle_acceleration(
        pressure_phasor_pa=2.0 + 1.0j,
        frequency_hz=frequency_hz,
        radius_m=2.0,
        density_kg_m3=1025.0,
        sound_speed_m_s=1500.0,
    )

    assert acceleration == pytest.approx(1j * 2.0 * np.pi * frequency_hz * velocity)


def test_velocity_time_differentiation_uses_second_order_edges() -> None:
    velocity = np.array([0.0, 1.0, 4.0, 9.0], dtype=np.float64)

    acceleration = differentiate_particle_velocity(velocity, sample_rate_hz=1.0)

    assert acceleration == pytest.approx([0.0, 2.0, 4.0, 6.0])


def test_pressure_gradient_recovers_euler_acceleration() -> None:
    positions = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.1, 0.0, 0.0],
            [0.0, 0.1, 0.0],
            [0.0, 0.0, 0.1],
            [0.1, 0.1, 0.1],
        ],
        dtype=np.float64,
    )
    pressure_gradient = np.array([-2.0, 4.0, 6.0], dtype=np.float64)
    pressures = 100.0 + positions @ pressure_gradient

    acceleration = pressure_gradient_acceleration(
        pressures,
        positions,
        density_kg_m3=1000.0,
        sound_speed_m_s=1500.0,
        frequency_hz=1000.0,
    )

    assert acceleration == pytest.approx([0.002, -0.004, -0.006])


def test_pressure_gradient_warns_for_aliasing_and_large_phase_spread() -> None:
    positions = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.1, 0.0, 0.0],
            [0.0, 0.1, 0.0],
            [0.0, 0.0, 0.1],
        ],
        dtype=np.float64,
    )

    with pytest.warns(RuntimeWarning) as warnings_seen:
        pressure_gradient_acceleration(
            np.array([0.0, 1.0, 2.0, 3.0], dtype=np.float64),
            positions,
            density_kg_m3=1000.0,
            sound_speed_m_s=1500.0,
            frequency_hz=20_000.0,
        )

    assert len(warnings_seen) == 2
    assert "spatially aliased" in str(warnings_seen[0].message)
    assert "phase mismatch" in str(warnings_seen[1].message)


def test_pressure_gradient_rejects_coplanar_array() -> None:
    positions = np.array(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 1.0, 0.0]],
        dtype=np.float64,
    )

    with pytest.raises(ValueError, match="span three dimensions"):
        pressure_gradient_acceleration(
            np.array([1.0, 2.0, 3.0, 4.0], dtype=np.float64),
            positions,
            density_kg_m3=1000.0,
            sound_speed_m_s=1500.0,
            frequency_hz=1000.0,
        )


def test_pressure_gradient_rejects_duplicate_sensor_positions() -> None:
    positions = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.1, 0.0, 0.0],
            [0.0, 0.1, 0.0],
            [0.0, 0.0, 0.1],
            [0.0, 0.0, 0.1],
        ],
        dtype=np.float64,
    )

    with pytest.raises(ValueError, match="duplicate sensor positions"):
        pressure_gradient_acceleration(
            np.ones(5, dtype=np.float64),
            positions,
            density_kg_m3=1000.0,
            sound_speed_m_s=1500.0,
            frequency_hz=1000.0,
        )
